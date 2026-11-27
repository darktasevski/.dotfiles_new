#!/bin/zsh
# zstyle pattern: :completion:<function>:<completer>:<command>:<argument>:<tag>

# Homebrew-installed completions (gh, rg, git, ...); (N) drops the folder where Homebrew is absent
fpath=(/opt/homebrew/share/zsh/site-functions(N) $DOTFILES/zsh-plugins/zsh-completions/src $fpath)

# Must load before compinit
zmodload zsh/complist

bindkey -M menuselect '^xg' clear-screen
bindkey -M menuselect '^xi' vi-insert                     # Insert
bindkey -M menuselect '^xh' accept-and-hold               # Hold
bindkey -M menuselect '^xn' accept-and-infer-next-history # Next
bindkey -M menuselect '^xu' undo                          # Undo

autoload -U compinit

# Full check at most once a day; otherwise trust the dump (-C). A full compinit leaves an unchanged dump untouched,
# so touch it to restart the 24 h window, and compile it (.zwc) for faster loading. New completions now: rm ~/.zsh/.zcompdump
if [[ -n $ZDOTDIR/.zcompdump(#qN.mh-24) ]]; then
	compinit -C
else
	compinit && touch $ZDOTDIR/.zcompdump && zcompile $ZDOTDIR/.zcompdump
fi

_comp_options+=(globdots) # Complete hidden files too

_cached_init zoxide zoxide init zsh

# +---------+
# | Options |
# +---------+

setopt MENU_COMPLETE    # Insert the first match on the first Tab
setopt AUTO_LIST        # List choices on ambiguous completion
setopt COMPLETE_IN_WORD # Complete from both ends of a word

# +---------+
# | zstyles |
# +---------+

zstyle ':completion:*' completer _extensions _complete _approximate

zstyle ':completion:*' use-cache on
zstyle ':completion:*' cache-path "$ZDOTDIR/.zcompcache"
zstyle ':completion:*' complete true

# Ctrl-A expands the alias under the cursor
zle -C alias-expension complete-word _generic
bindkey '^A' alias-expension
zstyle ':completion:alias-expension:*' completer _expand_alias

zstyle ':completion:*' menu select

# Complete options for cd instead of the directory stack
zstyle ':completion:*' complete-options true

zstyle ':completion:*' file-sort modification

zstyle ':completion:*:*:*:*:corrections' format '%F{yellow}!- %d (errors: %e) -!%f'
zstyle ':completion:*:*:*:*:descriptions' format '%F{blue}-- %D %d --%f'
zstyle ':completion:*:*:*:*:messages' format ' %F{purple} -- %d --%f'
zstyle ':completion:*:*:*:*:warnings' format ' %F{red}-- no matches found --%f'
zstyle ':completion:*:*:*:*:default' list-colors ${(s.:.)LS_COLORS}

zstyle ':completion:*:*:cd:*' tag-order local-directories directory-stack path-directories

# Group matches under their tag names
zstyle ':completion:*' group-name ''
zstyle ':completion:*:*:-command-:*:*' group-order aliases builtins functions commands

# Case-insensitive, then partial-word (foo-bar from f-b), then substring matching
zstyle ':completion:*' matcher-list '' 'm:{a-zA-Z}={A-Za-z}' 'r:|[._-]=* r:|=*' 'l:|=* r:|=*'

zstyle ':completion:*' keep-prefix true
