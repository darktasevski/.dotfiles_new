#!/bin/zsh

# .zprofile applies path.sh again after macOS's path_helper, so keep PATH free of duplicates
typeset -U path PATH

################################
# EXPORT ENVIRONMENT VARIABLES #
################################

export LANG=en_US.UTF-8 # Prefer US English and use UTF-8.
export LANGUAGE=en_US.UTF-8

export MANPAGER='less -X' # Don't clear the screen after quitting a manual page.

export DOTFILES="$HOME/.dotfiles"
export HOMEBREW_BUNDLE_FILE_GLOBAL="$DOTFILES/osx/Brewfile" # brew bundle -g
export XDG_CONFIG_HOME=$HOME/.config
export XDG_CACHE_HOME=$HOME/.cache
export XDG_DATA_HOME=$HOME/.local/share
export XDG_DOCUMENTS_DIR=$HOME/Documents

# editor
export EDITOR="nvim"
export VISUAL="nvim"

# zsh
export ZDOTDIR="$HOME/.zsh"
export HISTFILE="$ZDOTDIR/.zhistory" # History filepath
export HISTSIZE=100000               # Maximum events for internal history
export SAVEHIST=100000               # Maximum events in history file

# fzf
export FZF_DEFAULT_COMMAND="rg --files --hidden --glob '!.git'"
export FZF_CTRL_T_COMMAND="$FZF_DEFAULT_COMMAND"
export FZF_DEFAULT_OPTS="--height=40% --layout=reverse --border --info=inline"
export FZF_CTRL_T_OPTS="--preview 'bat --color=always --style=numbers --line-range=:200 {}'"
export FZF_ALT_C_COMMAND="fd --type d --hidden --exclude .git"
export FZF_ALT_C_OPTS="--preview 'eza --tree --level=2 --color=always --icons=auto {}'"

# Homebrew, shims (mise, rbenv), cargo, ~/.local/bin and bun; bash and sh load the same file through ~/.profile and ~/.bashrc.
# Shims rather than `mise activate`, which would add ~100 ms to startup for env/hooks direnv already covers.
. "$HOME/.config/shell/path.sh"

export DISABLE_TELEMETRY=1
[[ $OSTYPE == darwin* ]] && export ANDROID_HOME="$HOME/Library/Android/sdk"

# Claude Code's Bash tool runs bash 5 instead of zsh: agents write bash (word splitting, PIPESTATUS), and macOS's /bin/bash is 3.2
if [[ -x /opt/homebrew/bin/bash ]]; then
	export CLAUDE_CODE_SHELL=/opt/homebrew/bin/bash
elif [[ -x /usr/bin/bash ]]; then
	export CLAUDE_CODE_SHELL=/usr/bin/bash
fi

# Work and machine-specific values (op:// references, emails, paths); kept out of this public repo
[ -f "$ZDOTDIR/zshenv.local" ] && . "$ZDOTDIR/zshenv.local"
