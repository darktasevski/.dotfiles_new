#!/bin/bash

# ~/.ssh/allowed_signers lets `git log --show-signature` verify your own signed commits. It's built from the identity
# files (untracked, so present only on a set-up machine); an identity without user.email uses personal.gitconfig's.
identities="$HOME/.config/git"
signers="$HOME/.ssh/allowed_signers"
default_email=$(git config -f "$identities/personal.gitconfig" user.email 2>/dev/null)
entries=$(mktemp)

for file in "$identities"/*.gitconfig; do
	[[ -f $file && $file != */os.gitconfig && $file != */local.gitconfig ]] || continue
	key=$(git config -f "$file" user.signingkey) || continue
	email=$(git config -f "$file" user.email || printf '%s' "$default_email")
	[[ -n $email ]] || continue
	# signingkey is the public key itself (optionally prefixed "key::") or a key file's path. Git also accepts the
	# private key's path, so a path always reads the .pub beside it; this file is world-readable
	key=${key#key::}
	if [[ $key != ssh-* && $key != ecdsa-* && $key != sk-* ]]; then
		pub=${key/#\~/$HOME}
		[[ $pub == *.pub ]] || pub=$pub.pub
		if [[ ! -f $pub ]]; then
			echo "Skipped ${file##*/}: no public key at $pub" >&2
			continue
		fi
		read -r key <"$pub"
	fi
	printf '%s namespaces="git" %s\n' "$email" "$key" >>"$entries"
done

# No identities yet (fresh clone): keep whatever is there
if [[ -s $entries ]]; then
	sort -u "$entries" >"$signers"
	chmod 644 "$signers"
fi
rm -f "$entries"
