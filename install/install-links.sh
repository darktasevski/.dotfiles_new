#!/bin/bash

# Pre-Stow leftovers: an old ~/.gitconfig overrides every identity in ~/.config/git, and the old plugin and gitconfig
# paths would be stowed into ~ as stray files
for leftover in "$HOME/.gitconfig" "$DOTFILES/zsh/plugins" "$DOTFILES/git/gitconfig"; do
	if [[ -e $leftover || -L $leftover ]]; then
		echo "Remove $leftover (from the old dotfiles layout), then rerun"
		return 1
	fi
done

# Distro skeleton files (Fedora's /etc/skel) sit where the shell package links; keep them as *.pre-dotfiles
for file in .bashrc .bash_profile .profile; do
	if [[ -f $HOME/$file && ! -L $HOME/$file ]]; then
		mv "$HOME/$file" "$HOME/$file.pre-dotfiles"
	fi
done

# ~/.ssh must be a real 0700 directory before stow links config and public keys into it
mkdir -p "$HOME/.ssh"
chmod 700 "$HOME/.ssh"

[[ $OSTYPE == darwin* ]] && os_git=git-macos || os_git=git-linux

# Options come from the repo's .stowrc (--no-folding, target ~); stow reads it from the current directory
cd "$DOTFILES" || return 1
stow --restow shell zsh git ghostty mise ssh espanso zed starship claude "$os_git" || return 1
