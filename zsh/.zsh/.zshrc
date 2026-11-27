#!/bin/zsh

# Source a tool's generated init script from a cache instead of running the tool at every start.
# The first line records the tool's resolved binary, so an upgrade (new Cellar path) regenerates it.
_cached_init() {
	local name=$1; shift
	local bin=${${commands[$1]:-$1}:A} cache=${XDG_CACHE_HOME:-$HOME/.cache}/zsh/init-$name.zsh first
	[[ -x $bin ]] || return
	[[ -s $cache ]] && read -r first < $cache
	if [[ $first != "# $bin" ]]; then
		mkdir -p ${cache:h}
		# Written aside and moved in only on success: a failed or interrupted run must not leave a matching
		# header over empty output, and shells starting together must never read a half-written file
		local tmp=$cache.$$
		if { print -r -- "# $bin"; "$@" } >| $tmp; then
			mv -f $tmp $cache
		else
			rm -f $tmp
			return 1
		fi
	fi
	source $cache
}

# +------------+
# | NAVIGATION |
# +------------+

setopt AUTO_CD 					# Go to folder path without using cd.
setopt AUTO_PUSHD        		# Push the old directory onto the stack on cd.
setopt PUSHD_IGNORE_DUPS 		# Do not store duplicates in the stack.
setopt PUSHD_SILENT      		# Do not print the directory stack after pushd or popd.

setopt CORRECT       			# Spelling correction
setopt CDABLE_VARS   			# Change directory to a path stored in a variable.
setopt EXTENDED_GLOB 			# Use extended globbing syntax.
setopt NO_FLOW_CONTROL 			# Free Ctrl-S/Ctrl-Q, which fzf-git's Ctrl-G Ctrl-S needs

# +---------+
# | HISTORY |
# +---------+

setopt EXTENDED_HISTORY       	# Write the history file in the ':start:elapsed;command' format.
setopt SHARE_HISTORY          	# Share history between all sessions.
setopt HIST_IGNORE_ALL_DUPS   	# Delete an old recorded event if a new event is a duplicate.
setopt HIST_FIND_NO_DUPS      	# Do not display a previously found event.
setopt HIST_IGNORE_SPACE      	# Do not record an event starting with a space.
setopt HIST_VERIFY            	# Do not execute immediately upon history expansion.

# +--------+
# | COLORS |
# +--------+

# No dircolors on OSX
# @see https://unix.stackexchange.com/a/91978
if whence dircolors >/dev/null; then
  eval "$(dircolors -b $ZDOTDIR/dircolors)"
  zstyle ':completion:*:default' list-colors ${(s.:.)LS_COLORS}
  alias ls='ls --color'
else
  export CLICOLOR=1
  zstyle ':completion:*:default' list-colors ''
fi

# +---------+
# | ALIASES |
# +---------+

# AI agents driving a real terminal (Cursor, editor agents) can't answer prompts or quit a pager.
# Claude Code sets AI_AGENT/CLAUDECODE, Cursor CURSOR_AGENT, Codex CODEX_SANDBOX; add others here.
[[ -n $AI_AGENT$CLAUDECODE$CURSOR_AGENT$CODEX_SANDBOX ]] && typeset -g AGENT_SHELL=1
if (( AGENT_SHELL )); then
	unsetopt CORRECT
	export PAGER=cat GIT_PAGER=cat
fi

source $ZDOTDIR/aliases.zsh

# +---------+
# | SCRIPTS |
# +---------+

source $ZDOTDIR/scripts.zsh

# +--------------+
# | KEY BINDINGS |
# +--------------+

# zsh picks vi mode on its own when $EDITOR contains "vi"
bindkey -e

# Ctrl-X Ctrl-E: edit the current command line in $EDITOR
autoload -Uz edit-command-line
zle -N edit-command-line
bindkey '^X^E' edit-command-line

bindkey '^[[H' beginning-of-line  # Home
bindkey '^[[F' end-of-line        # End
bindkey '^[[3~' delete-char       # Delete
bindkey '^[[Z' reverse-menu-complete # Shift-Tab

# +------------+
# | COMPLETION |
# +------------+

# OrbStack's CLI and completions; before completion.zsh so its fpath entry is in the completion dump
[[ -r ~/.orbstack/shell/init.zsh ]] && source ~/.orbstack/shell/init.zsh

source $ZDOTDIR/completion.zsh

# +-----+
# | FZF |
# +-----+

if (( $+commands[fzf] )); then
	_cached_init fzf fzf --zsh # Ctrl-R history, Ctrl-T files, Alt-C cd
	# fzf-git.sh (Ctrl-G then Ctrl-B/H/S/W/...; Ctrl-G ? lists them) loads on the first Ctrl-G, which saves ~7 ms
	# per shell start: the stub drops itself, sources the plugin (which binds the Ctrl-G prefixes), then replays the Ctrl-G
	_fzf_git_lazy() {
		bindkey -r '^G'
		source $DOTFILES/zsh-plugins/fzf-git.sh/fzf-git.sh
		zle -U $'\C-g'
	}
	zle -N _fzf_git_lazy
	bindkey '^G' _fzf_git_lazy
	source $ZDOTDIR/scripts_fzf.zsh
fi

# +--------+
# | PROMPT |
# +--------+

_cached_init starship starship init zsh
PROMPT2='%F{8}∙%f '  # Static; starship's own continuation prompt runs `starship prompt --continuation` at every start

_cached_init direnv direnv hook zsh

# bun completions
[ -s "$HOME/.bun/_bun" ] && source "$HOME/.bun/_bun"

# +---------+
# | PLUGINS |
# +---------+

# Submodules rather than packages: Fedora doesn't package history-substring-search or zsh-completions
ZSH_AUTOSUGGEST_STRATEGY=(history completion)
ZSH_AUTOSUGGEST_BUFFER_MAX_SIZE=20  # Skip suggestions for long pasted commands
source $DOTFILES/zsh-plugins/zsh-autosuggestions/zsh-autosuggestions.zsh
# syntax-highlighting wraps every widget defined before it, and history-substring-search must load after it
source $DOTFILES/zsh-plugins/zsh-syntax-highlighting/zsh-syntax-highlighting.zsh
source $DOTFILES/zsh-plugins/zsh-history-substring-search/zsh-history-substring-search.zsh

bindkey '^[[A' history-substring-search-up   # Up
bindkey '^[[B' history-substring-search-down # Down
