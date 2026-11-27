#!/bin/zsh

# Branch, commit, stash and worktree pickers come from fzf-git.sh (Ctrl-G then Ctrl-B/H/S/W; Ctrl-G ? lists all)

# "path<TAB>branch" per worktree, from porcelain output so paths with spaces survive; --linked skips the main one
_git_worktrees() {
	git worktree list --porcelain | awk -v linked="$1" '
		/^worktree / { path = substr($0, 10) }
		/^branch /   { branch = substr($0, 19) }
		/^detached/  { branch = "(detached)" }
		/^$/         { if (!(linked == "--linked" && n == 0)) print path "\t" branch; n++; branch = "" }'
}

# remove the picked worktrees (Tab picks several), then prune stale entries
fwr() {
	git rev-parse --git-dir >/dev/null || return
	local line
	local -a picked
	picked=("${(@f)$(_git_worktrees --linked |
		fzf --multi --delimiter='\t' --header='Tab picks several; Enter removes' \
			--preview 'git -C {1} log --oneline --color=always -10; echo; git -C {1} status --short')}")
	[[ -n ${picked[1]} ]] || return
	# From the main checkout: removing the worktree you are standing in must not break the rest of the loop
	# Quoted: zsh splits an unquoted $(...) nested in ${...}, so :h would cut a path with spaces into pieces
	local main=${"$(git rev-parse --path-format=absolute --git-common-dir)":h}
	for line in $picked; do
		git -C "$main" worktree remove "${line%%$'\t'*}" ||
			echo "Kept ${line%%$'\t'*}; if its changes can go: git worktree remove --force ${(q)line%%$'\t'*}"
	done
	git -C "$main" worktree prune
	[[ -d $PWD ]] || cd "$main"
}

fdnf() {
	dnf repoquery --available --qf '%{name}\n' 2>/dev/null | grep . | sort -u |
		fzf --multi --preview 'dnf info {1}' | xargs -ro sudo dnf install -y
}
