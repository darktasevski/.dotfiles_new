#!/bin/bash

cd "$(dirname "$0")" || exit 1

# The installers need only these; the shell's own environment comes from the stowed zsh/shell packages.
# XDG_* match .zshenv so tools that write config here (brew trust, mise, gh) use the paths later shells read.
export DOTFILES="$HOME/.dotfiles"
export FONTSDIR="$HOME/.fonts"
export XDG_CONFIG_HOME="$HOME/.config"
export XDG_CACHE_HOME="$HOME/.cache"
export XDG_DATA_HOME="$HOME/.local/share"

red="\033[0;31m"
green="\033[32m"
yellow="\033[33m"
light_red="\033[91m"

# Sourced, not executed, so a PATH change in one installer (Homebrew's) carries into the next steps
run_installer() {
	echo -e "${green}--> Running ${1#"$DOTFILES"/}"
	# shellcheck source=/dev/null
	. "$1"
}

is_installed() {
	command -v "$1" >/dev/null
}

################
# presentation #
################

echo -e "
${yellow}
          _ ._  _ , _ ._
        (_ ' ( \`  )_  .__)
      ( (  (    )   \`)  ) _)
     (__ (_   (_ . _) _) ,__)
           ~~\ ' . /~~
         ,::: ;   ; :::,
        ':::::::::::::::'
 ____________/_ __ \______________
|                                 |
| Welcome to Darkø's dotfiles |
|_________________________________|
"

echo -e "${yellow}!!! ${red}WARNING${yellow} !!!"
echo -e "${light_red}This installs packages, changes macOS defaults and links these configs into your home folder."
echo -e "${light_red}Stow stops if a real file already sits where a link should go; move that file aside and rerun."

if [ $# -ne 1 ] || [ "$1" != "-y" ]; then
	echo -e "${yellow}Press Enter to continue...\n"
	read -r
fi

###########
# INSTALL #
###########

# Ask for the administrator password upfront.
sudo -v

# Keep-alive: update existing `sudo` time stamp until the script has finished.
while true; do
	sudo -n true
	sleep 60
	kill -0 "$$" || exit
done 2>/dev/null &

# zsh plugins live in submodules
git -C "$DOTFILES" submodule update --init --recursive

run_installer "$DOTFILES"/install/install-fonts.sh

if [[ $OSTYPE == darwin* ]]; then
	run_installer "$DOTFILES"/install/install-osx.sh
elif is_installed dnf; then
	run_installer "$DOTFILES"/install/install-fedora.sh
else
	echo -e "${yellow}No package installer for this system (only macOS and Fedora); install fedora/packages.txt's equivalents by hand."
fi

# After the OS installer, which installs stow; the steps below need the linked configs
run_installer "$DOTFILES"/install/install-links.sh || exit 1
run_installer "$DOTFILES"/install/install-signers.sh
# Secret scan before every commit to this public repo (.pre-commit-config.yaml)
is_installed pre-commit && (cd "$DOTFILES" && pre-commit install)
is_installed mise && mise install
# Default Ruby outside .ruby-version projects (rbenv owns Ruby; mise has it disabled)
is_installed rbenv && rbenv install --skip-existing 3.4.11 && rbenv global 3.4.11
# Deletes local branches whose GitHub PR was merged, including squash merges (needs `gh auth login`).
# Pinned: a gh extension can use every token gh holds; upgrade by changing the tag here.
is_installed gh && gh extension install seachicken/gh-poi --pin v0.18.7
