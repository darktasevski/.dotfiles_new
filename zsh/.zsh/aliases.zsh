#!/bin/zsh

alias sudo="sudo "            # makes sudo recognize aliases.
alias reload='exec zsh -l' # Fresh login shell; zsh even if $SHELL still names the old login shell
alias df='df -h'              # human-readable sizes
alias calc="noglob calcul"

# Human-only: eza's flags differ from ls (`ls -lt` fails), bat pages, and -i prompts stall an agent
if (( ! AGENT_SHELL )); then

# +----+
# | ls |
# +----+

if command -v eza >/dev/null; then
	alias ls='eza --icons=auto'
	alias l='eza -lh --group-directories-first --icons=auto'
	alias ll='l'
	alias la='l -a'
	alias lt='eza --tree --level=2 --long --icons=auto --git'
	alias lta='lt -a'
else
	alias l='ls -lh'
	alias ll='ls -lh'
	alias la='ls -lAh'
fi

if command -v bat >/dev/null; then
	alias cat='bat'
fi

# +----------+
# | cp/mv/rm |
# +----------+

alias cp='cp -iv' # confirm before overwriting something
alias mv='mv -iv'
alias rm='rm -i'
fi

alias rmf='rm -rf'

alias grep="grep --color=auto"

# +--------+
# | System |
# +--------+

if [[ $OSTYPE == darwin* ]]; then
	alias brewup='brew update && brew upgrade && brew bundle -g cleanup' # last step only lists drift from the Brewfile
	alias myip='ipconfig getifaddr en0 || ipconfig getifaddr en1' # local ip
elif [[ $OSTYPE == linux* ]]; then
	alias sysshutdown='sudo shutdown now'
	alias sysrestart='sudo reboot'
	alias syssuspend='systemctl suspend'
	alias myip="ip -4 route get 1.1.1.1 | awk '{print \$7; exit}'" # local ip

	if command -v dnf >/dev/null; then # Fedora
		alias dnfi='sudo dnf install'
		alias dnfs='dnf search'
		alias dnfu='sudo dnf upgrade --refresh'
		alias dnfr='sudo dnf remove'
		alias dnfls='dnf repoquery --userinstalled' # explicitly installed packages
		alias wifi='nmtui'
	elif command -v pacman >/dev/null; then # Arch / Omarchy
		alias paci='sudo pacman -S'
		alias pacs='pacman -Ss'
		alias pacu='sudo pacman -Syu'
		alias pacr='sudo pacman -Rns' # remove with unused dependencies and config
		alias pacls='pacman -Qe'      # explicitly installed packages
		alias yayi='yay -S'
		alias yayu='yay -Syu'
	fi
fi

# +--------+
# | Editor |
# +--------+

alias vim='nvim'
alias vi='nvim'

# +-----+
# | Git |
# +-----+

alias g="git"
alias standup='git log --since "1 day ago" --oneline --author "$(git config user.email)"'

# +----+
# | JS |
# +----+

alias nrn='npm run'

# Work and machine-specific aliases (local file, kept out of this public repo)
if [[ -r $ZDOTDIR/aliases.local.zsh ]]; then
	source $ZDOTDIR/aliases.local.zsh
fi
