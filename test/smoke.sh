#!/bin/bash
# Quick checks before committing dotfiles changes: syntax, shellcheck, the shell functions' known failure cases,
# and a stow dry run. Uses a throwaway folder; touches nothing in ~ apart from reading the linked configs.
# Run: test/smoke.sh

cd "$(dirname "$0")/.." || exit 1
repo=$PWD
tmp=$(mktemp -d)
trap 'rm -rf "$tmp"' EXIT
failures=0
skipped=()

check() { # check <label> <command...>
	if "${@:2}" >"$tmp/out" 2>&1; then
		echo "ok   $1"
	else
		echo "FAIL $1"
		sed 's/^/     /' "$tmp/out"
		failures=$((failures + 1))
	fi
}

need() { # need <tool> <label>: true if <tool> is on PATH, otherwise reports <label> as skipped
	command -v "$1" >/dev/null && return
	echo "skip $2 ($1 not found)"
	skipped+=("$2")
	return 1
}

zsh_files=(zsh/.zshenv zsh/.zsh/.zshenv zsh/.zsh/.zprofile zsh/.zsh/.zshrc zsh/.zsh/*.zsh)
sh_files=(install.sh install/*.sh shell/.profile shell/.bashrc shell/.config/shell/path.sh)

check "zsh syntax" zsh -n "${zsh_files[@]}"
check "sh syntax" bash -n "${sh_files[@]}"
if need shellcheck "shellcheck"; then
	check "shellcheck" shellcheck -s bash -e SC1090,SC1091 "${sh_files[@]}"
fi

# Function probes run in zsh -f with the repo's function files and a stubbed fzf. One check per line: errexit
# ignores a failure anywhere in an && list but its last command.
need compress ".Z extract" && have_compress=1 || have_compress=0
cat >"$tmp/probe.zsh" <<'EOF'
set -e
repo=$1 tmp=$2 have_compress=$3
source $repo/zsh/.zsh/scripts.zsh
source $repo/zsh/.zsh/scripts_fzf.zsh
root="$tmp/with space" # paths with spaces must survive every helper
git -c init.defaultBranch=main init -q $root/main
git -C $root/main -c commit.gpgsign=false commit -q --allow-empty -m init
cd $root/main

# wt: new branch, named after the main checkout even from a linked worktree, returns the command's status
wt one true >/dev/null 2>&1
[[ ${PWD:t} == main-one ]]
wt two true >/dev/null 2>&1
[[ ${PWD:t} == main-two ]]
if wt three false >/dev/null 2>&1; then exit 1; fi
cd $root/main
wt one true >/dev/null 2>&1   # reruns reuse the worktree
[[ ${PWD:t} == main-one ]]

# fwr: removing the worktree you stand in must still remove the rest
fzf() { awk -F'\t' '$1 ~ /main-(one|two)$/' }
fwr >/dev/null 2>&1
[[ ${PWD:t} == main ]]
[[ ! -e $root/main-one && ! -e $root/main-two ]]

# extract: upper-case names, tar compression, and .Z (upper case in the pattern list never matches)
mkdir -p $tmp/ex
cd $tmp/ex
print hi >a.txt
zip -q A.ZIP a.txt
tar czf b.tar.gz a.txt
rm a.txt
extract A.ZIP >/dev/null
[[ -f a.txt ]]
rm a.txt
extract b.tar.gz >/dev/null
[[ -f a.txt ]]
if (( have_compress )); then
	compress -f a.txt # -f: compress skips files that would grow, and a.txt does
	extract a.txt.Z >/dev/null
	[[ -f a.txt ]]
fi

# _cached_init: a failing tool leaves no cache, and works once the tool does
XDG_CACHE_HOME=$tmp/cache
eval "$(sed -n '/^_cached_init() {/,/^}/p' $repo/zsh/.zsh/.zshrc)"
mkdir -p $tmp/bin
print '#!/bin/sh\nexit 1' >$tmp/bin/flaky
chmod +x $tmp/bin/flaky
path=($tmp/bin $path)
if _cached_init flaky flaky init; then exit 1; fi
[[ ! -e $tmp/cache/zsh/init-flaky.zsh ]]
print '#!/bin/sh\necho flaky_ok=1' >$tmp/bin/flaky
_cached_init flaky flaky init
(( flaky_ok ))
EOF
check "functions (wt, fwr, extract, _cached_init)" zsh -f "$tmp/probe.zsh" "$repo" "$tmp" "$have_compress"

# path.sh: no empty entry (it means the current directory), even from an empty PATH or one holding only a folder it
# moves; sourcing twice changes nothing
# shellcheck disable=SC2329 # called through check
path_probe() {
	local start out again
	for start in "" /opt/homebrew/sbin "$HOME/.local/bin:/usr/bin:/bin:$HOME/.local/bin"; do
		out=$(PATH=$start /bin/sh -c '. "$1"; printf %s "$PATH"' sh "$repo/shell/.config/shell/path.sh")
		again=$(PATH=$out /bin/sh -c '. "$1"; printf %s "$PATH"' sh "$repo/shell/.config/shell/path.sh")
		echo "from [$start]: $out"
		case ":$out:" in *::*) return 1 ;; esac
		[[ $again == "$out" ]] || return 1
		[[ $(tr : '\n' <<<"$out" | sort | uniq -d) == "" ]] || return 1
	done
}
check "path.sh" path_probe

# install-signers: inline keys and .pub paths are listed; a private-key path lists its .pub, never the key itself;
# a missing key file is skipped
# shellcheck disable=SC2329,SC2088 # called through check; the literal ~ is the input under test
signers_probe() {
	local home=$tmp/signers-home
	mkdir -p "$home/.config/git" "$home/.ssh"
	printf 'PRIVATE KEY BODY\n' >"$home/.ssh/work"
	printf 'ssh-ed25519 WORKPUB work\n' >"$home/.ssh/work.pub"
	git config -f "$home/.config/git/personal.gitconfig" user.email me@example.test
	git config -f "$home/.config/git/personal.gitconfig" user.signingkey 'key::ssh-ed25519 INLINEPUB'
	git config -f "$home/.config/git/work.gitconfig" user.email work@example.test
	git config -f "$home/.config/git/work.gitconfig" user.signingkey '~/.ssh/work'
	git config -f "$home/.config/git/typo.gitconfig" user.signingkey '~/.ssh/typo.pub'
	HOME=$home bash "$repo/install/install-signers.sh" || return
	local out=$home/.ssh/allowed_signers
	cat "$out"
	grep -qx 'me@example.test namespaces="git" ssh-ed25519 INLINEPUB' "$out" &&
		grep -qx 'work@example.test namespaces="git" ssh-ed25519 WORKPUB work' "$out" &&
		! grep -q -e PRIVATE -e typo "$out" &&
		[[ $(wc -l <"$out") -eq 2 ]]
}
check "install-signers" signers_probe

if need stow "stow dry run"; then
	[[ $OSTYPE == darwin* ]] && os_git=git-macos || os_git=git-linux
	check "stow dry run" stow -n --restow shell zsh git ghostty mise ssh espanso zed starship claude "$os_git"
fi

echo
if ((failures)); then summary="$failures check(s) failed"; else summary="All checks passed"; fi
if ((${#skipped[@]})); then
	printf -v names '%s, ' "${skipped[@]}"
	summary+=", ${#skipped[@]} skipped (${names%, })"
fi
echo "$summary"
exit $((failures > 0))
