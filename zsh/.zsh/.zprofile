#!/bin/zsh
# Login shells only. macOS's /etc/zprofile runs path_helper after .zshenv and moves the system and Homebrew
# folders back in front of the shims; reapply them so `zsh -lc` (agents, Codex) gets the project's node and ruby.
. "$HOME/.config/shell/path.sh"
