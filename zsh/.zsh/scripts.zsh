#!/bin/zsh

##########
# System #
##########

promptspeed() {
	for i in {1..10}; do /usr/bin/time zsh -i -c exit; done
}

calcul() {
	bc -l <<<"$@"
}

############
# Archives #
############

# bsdtar (macOS's tar; `bsdtar` package on Linux) reads every archive format itself; single compressed files need their own tool
ex() {
	case ${1:l} in # match IMG.ZIP too; the commands still get the original name
	*.tar | *.tar.* | *.tgz | *.tbz2 | *.txz | *.zip | *.7z | *.rar | *.iso) bsdtar -xf "$1" ;;
	*.bz2) bunzip2 "$1" ;;
	*.gz) gunzip "$1" ;;
	*.xz) unxz "$1" ;;
	*.zst) unzstd "$1" ;;
	*.z) uncompress "$1" ;; # .Z, lower-cased by the case above
	*) echo "'$1' cannot be extracted" ;;
	esac
}

extract() {
	for file in "$@"; do
		if [ -f "$file" ]; then
			ex "$file"
		else
			echo "'$file' is not a valid file"
		fi
	done
}

#########
# Files #
#########

# make a directory and go into it
mkcd() { mkdir -p -- "$@" && cd -- "${@[-1]}"; }

back() {
	for file in "$@"; do
		cp "$file" "$file".bak
	done
}

#######
# Git #
#######

# delete local branches whose upstream is gone (branches checked out in a worktree are refused by git)
function bye-bye-branches() {
	git fetch -p || return
	git for-each-ref --format='%(refname:short) %(upstream:track)' refs/heads |
		awk '$2 == "[gone]" {print $1}' |
		while read -r branch; do git branch -D "$branch"; done
}

# Worktree for <branch> next to the main checkout (<repo>-<branch>), cd into it, then run an optional command there.
# Reuses the worktree if it exists. A local branch, or one on any remote, is checked out (git sets up tracking for a
# remote one); new names branch off HEAD. Returns the command's status. Eg. `wt fix-login claude`
wt() {
	local branch=$1 main dir
	[[ -n $branch ]] || { echo "usage: wt <branch> [command...]"; return 1; }
	shift
	main=$(git rev-parse --path-format=absolute --git-common-dir) || return
	main=${main:h} # named after the main checkout even when run from a linked worktree
	dir="${main:h}/${main:t}-${branch//\//-}"
	if ! git worktree list --porcelain | grep -qxF "worktree $dir"; then
		if [[ -n $(git for-each-ref --format=x "refs/heads/$branch" "refs/remotes/*/$branch") ]]; then
			git worktree add "$dir" "$branch" || return
		else
			git worktree add -b "$branch" "$dir" || return
		fi
	fi
	cd "$dir" || return
	(( ! $# )) || "$@"
}

######################
# Network & Internet #
######################

ports() {
	if [[ $OSTYPE == darwin* ]]; then
		sudo lsof -iTCP -sTCP:LISTEN -P -n | fzf
	else
		sudo ss -ltnp | fzf
	fi
}

# Localhost only by default; `serve 8000 0.0.0.0` shares the folder with the network
serve() {
	python3 -m http.server "${1:-8888}" --bind "${2:-127.0.0.1}"
}

# What listens on a port, or which ports a program listens on
# Eg. `snitch 8080` or `snitch node`
snitch() {
	if [[ $1 == <-> ]]; then
		lsof -nP -iTCP:"$1" -sTCP:LISTEN
	else
		lsof -nP -iTCP -sTCP:LISTEN -a -c "/$1/i"
	fi
}

# Stop whatever listens on a port: TERM first, KILL only if it is still running a second later.
# LISTEN only: without it, every client connected to the port (a browser tab on localhost:3000) would be killed too.
# Eg. `snatch 8080`
snatch() {
	local -a pids
	pids=(${(f)"$(lsof -ti "tcp:$1" -sTCP:LISTEN)"})
	if (( ! $#pids )); then
		echo "Nothing is listening on port $1"
		return 1
	fi
	kill $pids
	sleep 1
	local pid
	for pid in $pids; do
		kill -0 $pid 2>/dev/null && kill -9 $pid
	done
	return 0
}
