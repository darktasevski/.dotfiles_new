#!/bin/bash

## Default dirs
mkdir -p "$HOME/Games" "$HOME/Code" "$HOME/Media"
mkdir -p "$HOME/Media/Screenshots" "$HOME/Media/Wallpapers" "$HOME/Media/Pictures" "$HOME/Media/Videos" "$HOME/Media/Screencasts"

sudo dnf -y upgrade --refresh
sudo dnf -y group upgrade core

sudo dnf -y remove firefox
# --skip-unavailable: one renamed or retired package must not abort the whole install
grep -v '^#' "$DOTFILES"/fedora/packages.txt | xargs sudo dnf -y install --skip-unavailable

sudo dnf -y copr enable atim/starship
sudo dnf -y install starship

sudo dnf -y copr enable scottames/ghostty
sudo dnf -y install ghostty

sudo dnf -y copr enable jdxcode/mise
sudo dnf -y install mise

# 1Password: SSH agent (~/.1password/agent.sock) and op-ssh-sign for commit signing; repo as in 1Password's Linux install guide
sudo rpm --import https://downloads.1password.com/linux/keys/1password.asc
sudo tee /etc/yum.repos.d/1password.repo >/dev/null <<'REPO'
[1password]
name=1Password Stable Channel
baseurl=https://downloads.1password.com/linux/rpm/stable/$basearch
enabled=1
gpgcheck=1
repo_gpgcheck=1
gpgkey=https://downloads.1password.com/linux/keys/1password.asc
REPO
sudo dnf -y install 1password 1password-cli

# Set default shell to zsh
sudo usermod -s "$(command -v zsh)" "$USER"

sudo dnf -y copr enable t0xic0der/nvidia-auto-installer-for-fedora
sudo dnf -y install nvautoinstall

flatpak remote-add --user --if-not-exists flathub https://dl.flathub.org/repo/flathub.flatpakrepo
flatpak install --user -y flathub com.slack.Slack com.spotify.Client com.valvesoftware.Steam org.telegram.desktop com.dropbox.Client

# espanso isn't packaged for Fedora; these only run once it has been installed by hand
if command -v espanso >/dev/null; then
	espanso service register # Register espanso as a systemd service (required only once)
	espanso start
fi

pip3 install --user td-watson caffeinate PyQt6 fuzzywuzzy algoliasearch simpleeval pint
