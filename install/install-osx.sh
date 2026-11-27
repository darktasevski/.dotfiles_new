#!/bin/bash

if ! command -v brew >/dev/null && [[ ! -x /opt/homebrew/bin/brew ]]; then
	/bin/bash -c "$(curl -fsSL https://raw.githubusercontent.com/Homebrew/install/HEAD/install.sh)"
fi
# The Homebrew installer doesn't touch this script's PATH; the later steps (and install.sh's mise, rbenv and gh) need it
eval "$(/opt/homebrew/bin/brew shellenv)"

# ssh/.ssh/config uses 1Password's Linux socket path on every OS; on macOS it points at the app's real socket
mkdir -p "$HOME/.1password"
ln -sfn "$HOME/Library/Group Containers/2BUA8C4S2C.com.1password/t/agent.sock" "$HOME/.1password/agent.sock"

brew update
brew upgrade

# Homebrew won't load formulae from third-party taps until they are trusted; listing a tap in the Brewfile is that decision
grep -E '^tap "' "$DOTFILES"/osx/Brewfile | cut -d'"' -f2 | xargs brew trust --tap

brew bundle install --verbose --file="$DOTFILES"/osx/Brewfile

# Remove outdated versions from the cellar.
brew cleanup

# Rust through rustup's own installer; --no-modify-path because shell/.config/shell/path.sh already puts ~/.cargo/bin on PATH
if [[ ! -x "$HOME/.cargo/bin/rustup" ]]; then
	curl --proto '=https' --tlsv1.2 -sSf https://sh.rustup.rs | sh -s -- -y --no-modify-path
fi

# Save screenshots to the Pictures/Screenshots
mkdir -p "$HOME"/Pictures/Screenshots
defaults write com.apple.screencapture location -string "${HOME}/Pictures/Screenshots"
# Save screenshots in PNG format (other options: BMP, GIF, JPG, PDF, TIFF)
defaults write com.apple.screencapture type -string "png"

# When performing a search, search the current folder by default
defaults write com.apple.finder FXDefaultSearchScope -string "SCcf"

### Safari

# Enable Safari’s debug menu
defaults write com.apple.Safari IncludeInternalDebugMenu -bool true
# Enable the Develop menu and the Web Inspector in Safari
defaults write com.apple.Safari IncludeDevelopMenu -bool true
defaults write com.apple.Safari WebKitDeveloperExtrasEnabledPreferenceKey -bool true
defaults write com.apple.Safari com.apple.Safari.ContentPageGroupIdentifier.WebKit2DeveloperExtrasEnabled -bool true
# Add a context menu item for showing the Web Inspector in web views
defaults write NSGlobalDomain WebKitDeveloperExtras -bool true

### Transmission

defaults write org.m0k.transmission UseIncompleteDownloadFolder -bool true
defaults write org.m0k.transmission IncompleteDownloadFolder -string "${HOME}/Downloads"

# Trash original torrent files
defaults write org.m0k.transmission DeleteOriginalTorrent -bool true
# Hide the legal disclaimer
defaults write org.m0k.transmission WarningLegal -bool false
