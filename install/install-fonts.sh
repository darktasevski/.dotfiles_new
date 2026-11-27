#!/bin/bash

# Personal fonts kept in ~/.fonts (not in this repo). Linux's fontconfig reads ~/.fonts itself; macOS needs a copy.
if [[ -d "$FONTSDIR" ]]; then
	if [[ $OSTYPE == darwin* ]]; then
		cp -R "$FONTSDIR"/* "$HOME"/Library/Fonts/
	else
		fc-cache -f
	fi
fi
