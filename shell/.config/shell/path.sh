# Homebrew, tool shims and user bins; sourced by ~/.zshenv, ~/.zsh/.zprofile, ~/.profile and ~/.bashrc. POSIX sh only.
# shellcheck shell=sh

# Moves a folder to the front of PATH, removing any earlier copy. Re-sourcing (nested bash, .zprofile after
# path_helper) then reorders instead of piling up duplicates; bash has no zsh-style `typeset -U` to do it.
_path_front() {
	PATH=":$PATH:"
	while case $PATH in *":$1:"*) true ;; *) false ;; esac; do
		PATH="${PATH%%:"$1":*}:${PATH#*:"$1":}"
	done
	PATH="${PATH#:}"
	PATH="${PATH%:}"
	# No trailing ":" when nothing else is left: an empty PATH entry means the current directory
	PATH="$1${PATH:+:$PATH}"
}

# Homebrew added statically: apps launched from the Dock start with only /usr/bin:/bin:/usr/sbin:/sbin
if [ -d /opt/homebrew/bin ]; then
	_path_front /opt/homebrew/sbin
	_path_front /opt/homebrew/bin
fi
# Rust: rustup's ~/.cargo/env only adds this when missing, so it would stay behind the system folders after path_helper
[ -d "$HOME/.cargo/bin" ] && _path_front "$HOME/.cargo/bin"
# mise picks each project's tool versions; rbenv owns Ruby (mise has it disabled)
_path_front "${XDG_DATA_HOME:-$HOME/.local/share}/mise/shims"
_path_front "$HOME/.rbenv/shims"
_path_front "$HOME/.local/bin"
_path_front "$HOME/.bun/bin"
unset -f _path_front
export PATH
