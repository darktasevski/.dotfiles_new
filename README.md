# .dotfiles

My shell, git and machine setup for macOS, plus a Fedora installer. On other Linux distributions (Arch, Omarchy) the installer skips packages and only links the configs. Originally based on [Phantas0s's dotfiles](https://github.com/Phantas0s/.dotfiles); tailored to my own setup, so read before you run anything.

## What's in here

`shell/`, `zsh/`, `git/`, `git-macos/` or `git-linux/`, `ssh/`, `ghostty/`, `mise/`, `espanso/`, `zed/`, `starship/` and `claude/` are [GNU Stow](https://www.gnu.org/software/stow/) packages: each mirrors `~`, and stow links every file in it to the same place under `~`.

| Package | What it is | Linked to |
|:--------|:-----------|:----------|
| `shell/` | `~/.profile` (login bash and sh) and `~/.bashrc` (other bash, including Claude Code's Bash tool), and `path.sh`, the PATH setup (Homebrew, mise and rbenv shims, `~/.local/bin`, cargo, bun) that the zsh files source too | `~/.profile`, `~/.bashrc`, `~/.config/shell/path.sh` |
| `zsh/` | `.zshenv` (env, PATH) and `~/.zsh/`: `.zshenv` (forwards nested shells to `~/.zshenv`), `.zprofile` (login shells), `.zshrc`, aliases, completion, functions. See [zsh/README.md](zsh/README.md) | `~/.zshenv`, `~/.zsh/*` |
| `git/` | Git config and the global ignore file. The identity files (`*.gitconfig`: name, email, signing key) live in the same folder but are not tracked | `~/.config/git/*` |
| `git-macos/`, `git-linux/` | Per-OS git settings (1Password's `op-ssh-sign` path); `install-links.sh` stows the one for this OS | `~/.config/git/os.gitconfig` |
| `ssh/` | `config` and the public keys it names (the private halves live in 1Password, reached through `~/.1password/agent.sock` on every OS) | `~/.ssh/config`, `~/.ssh/*.pub` |
| `ghostty/` | Ghostty terminal config, shared by macOS and Linux | `~/.config/ghostty/config.ghostty` |
| `mise/` | Global mise tools (Node, yarn, pnpm, Terraform, npm CLIs) and settings | `~/.config/mise/config.toml` |
| `espanso/` | espanso text-expansion config and snippets (`match/*.yml`), shared by macOS and Linux (Fedora doesn't package espanso; install it by hand). Private snippets go in the git-ignored `match/local.yml`, which espanso loads like any other match file | `~/.config/espanso/*` |
| `zed/` | Zed settings; MCP server keys come from 1Password via `op run`, and the MCP servers are pinned to exact versions | `~/.config/zed/settings.json` |
| `starship/` | Prompt config | `~/.config/starship.toml` |
| `claude/` | Claude Code hooks: `guard-git-discard.py` denies git commands that would discard uncommitted edits and asks before a force-push, remote branch delete, force-deleting a branch with unmerged commits or dropping a stash; `guard-run-hazards.py` (Claude Code and Codex) denies a foreground `git commit`, a name-matched kill of build or test runs, and a verification run piped into `tail`/`head`/`grep` without `pipefail`; plus `guard-gh-issue-writes.py`, `decision-checklist.py`, `prose-option-shadow.py` (a Stop hook that only logs whether a turn offered options in prose) and their tests (`python3 ~/.claude/hooks/tests/<test>.py`). The hooks are wired in each profile's `settings.json` (`~/.claude` and any other profile's), which is not tracked | `~/.claude/hooks/*` |

Everything else is used in place:

| Path | What it is |
|:-----|:-----------|
| `zsh-plugins/` | zsh plugin submodules, used in place by `.zshrc` (zsh-completions through `fpath`; fzf-git.sh on the first `Ctrl-G`, when fzf is installed) |
| `osx/Brewfile` | Homebrew formulae, casks and fonts; `brew bundle -g check` / `-g cleanup` use it |
| `fedora/` | Fedora package list and desktop extras |
| `install/` | Installers run by `install.sh` |
| `.pre-commit-config.yaml` | gitleaks secret scan on every commit (`pre-commit install` once per clone; `install.sh` does it) |
| `test/smoke.sh` | Pre-commit checks: syntax, shellcheck, probes of `wt`, `fwr`, `extract` and the init cache, and a stow dry run |

Day-to-day commands, aliases and key bindings, with when to use each: [CHEATSHEET.md](CHEATSHEET.md).

Main tools: Ghostty; zsh with starship, zoxide, fzf, direnv, eza and bat; mise for Node, Terraform and other tool versions, rbenv for `.ruby-version` projects; 1Password for SSH keys and commit signing.

## Install

```bash
git clone --recurse-submodules <repo-url> ~/.dotfiles
~/.dotfiles/install.sh
```

`install.sh` asks for sudo once, initializes the zsh plugin submodules, makes personal fonts from `~/.fonts` available, runs the macOS (`install/install-osx.sh`: Homebrew, Brewfile, rustup, the 1Password agent link, system defaults) or Fedora (`install/install-fedora.sh`: dnf packages, 1Password, COPRs, Flatpaks) installer, links the packages with stow (`install/install-links.sh`), builds `~/.ssh/allowed_signers` from your git identities (`install/install-signers.sh`), installs the pre-commit secret scan, installs mise's tools, builds and sets the default Ruby with rbenv, and adds the `gh poi` extension (pinned). Before linking it renames a distribution's default `~/.bashrc`, `~/.bash_profile` and `~/.profile` to `*.pre-dotfiles`, and stops if it finds leftovers of the old layout (`~/.gitconfig`, `zsh/plugins`, `git/gitconfig`). It never overwrites other files: stow stops on a conflict, and `install.sh` stops with it. Pass `-y` to skip the confirmation prompt.

After adding or removing a file in a package, relink from the repo (`.stowrc` supplies the target and options):

```bash
cd ~/.dotfiles && stow --restow shell zsh git ssh ghostty mise espanso zed starship claude git-macos  # git-linux on Linux
```

### Claude Code hooks

Stow links the `claude/` hooks into `~/.claude/hooks`, but Claude Code runs only the hooks a profile's `settings.json` lists, and those files aren't tracked. On a new machine, merge this into the top level of `~/.claude/settings.json`, and of every other profile's:

```json
"hooks": {
  "PreToolUse": [
    {
      "matcher": "Bash",
      "hooks": [
        {"type": "command", "command": "python3 \"$HOME/.claude/hooks/guard-git-discard.py\"", "timeout": 15, "statusMessage": "Checking for discarded work..."},
        {"type": "command", "command": "python3 \"$HOME/.claude/hooks/guard-gh-issue-writes.py\"", "timeout": 10, "statusMessage": "Checking for issue writes outside gh-issues..."},
        {"type": "command", "command": "python3 \"$HOME/.claude/hooks/guard-run-hazards.py\"", "timeout": 10, "statusMessage": "Checking for run hazards..."}
      ]
    },
    {
      "matcher": "AskUserQuestion|mcp__ccd_turn__wrap_up|mcp__ccd_session__start_session|mcp__ccd_session__hand_off_to_session",
      "hooks": [
        {"type": "command", "command": "python3 \"$HOME/.claude/hooks/decision-checklist.py\" --mode deny", "timeout": 10, "statusMessage": "Running the decision checklist..."}
      ]
    }
  ],
  "PreSkillShellCommand": [
    {
      "matcher": "Bash|PowerShell",
      "hooks": [
        {"type": "command", "command": "python3 \"$HOME/.claude/hooks/guard-git-discard.py\"", "timeout": 15, "statusMessage": "Checking for discarded work..."},
        {"type": "command", "command": "python3 \"$HOME/.claude/hooks/guard-gh-issue-writes.py\"", "timeout": 10, "statusMessage": "Checking for issue writes outside gh-issues..."},
        {"type": "command", "command": "python3 \"$HOME/.claude/hooks/guard-run-hazards.py\"", "timeout": 10, "statusMessage": "Checking for run hazards..."}
      ]
    }
  ],
  "Stop": [
    {
      "hooks": [
        {"type": "command", "command": "python3 \"$HOME/.claude/hooks/prose-option-shadow.py\"", "async": true}
      ]
    }
  ]
}
```

PreToolUse doesn't see the inline shell a skill or slash command runs as it loads (`` !`cmd` ``), so the same Bash guards are registered again on `PreSkillShellCommand`. It needs Claude Code 2.1.332 or later: an earlier version ignores the entry and opens each interactive terminal session with an `Unknown hook event` warning, so update first. Both events give the guards the same `tool_input.command` and take the same JSON answer, so the scripts serve both unchanged. On this event:

- an `ask` from `guard-git-discard.py` blocks the command, as a `deny` does;
- every inline `git commit` is blocked, since an inline command can't run in the background and is killed at the Bash tool's timeout; commit through a Bash tool call instead.

Check they fire: in a session, `git -C <a repo with uncommitted edits> checkout -f <its branch>` should come back blocked. For skill loads, a skill whose body is `` !`git -C <that repo> checkout -f <its branch>` `` should show `Not run in /<skill>` with the guard's reason.

`prose-option-shadow.py` runs in shadow mode: after a turn that made no decision call, it asks Haiku (through `claude -p`, sending only the turn's final message) whether that message offered the user a choice of approaches in prose, and appends the verdict to `~/.claude/logs/prose-option-shadow.jsonl`. It prints nothing, so the agent never sees a verdict. It is `async` so it doesn't delay the end of a turn, and it skips `claude -p` runs. It costs about $0.0002 per judged turn. Check it fires: end a turn in an interactive session with a message that offers two approaches, then run `tail -1 ~/.claude/logs/prose-option-shadow.jsonl`.

Codex runs `guard-run-hazards.py` too, from the same stowed file, with `--runtime codex`: Codex keeps a long command running instead of killing it and passes no background flag, so there the commit rule blocks only a shell `timeout` around `git commit`. `~/.codex/hooks.json` isn't tracked; add this entry to its `^Bash$` matcher's `hooks` list (with `hooks = true` under `[features]` in `~/.codex/config.toml`):

```json
{"type": "command", "command": "/usr/bin/python3 \"$HOME/.claude/hooks/guard-run-hazards.py\" --runtime codex", "timeout": 10, "statusMessage": "Checking for run hazards"}
```

Codex runs a new hook only once it's trusted: approve it at the "Hooks need review" prompt on the next start, or in `/hooks`.

## Day to day

- **Editing config:** files under `~` such as `~/.zsh/.zshrc` are links into this repo, so editing either path changes the same file.
- **Adding a config file:** put it in a package at the path it should have under `~` (for example `ghostty/.config/ghostty/config.ghostty`), then run the relink command above.
- **Adding a package:** add its name to the `stow` line in `install/install-links.sh`, to the relink command above and to the relink row in [CHEATSHEET.md](CHEATSHEET.md).
- **Stow conflicts:** stow refuses to replace a real file or a link it didn't make. If an app already created a default config at the target, move it aside and relink.
- **Homebrew:** use `brew bundle -g install`, `-g check` and `-g cleanup`. `brewup` upgrades everything, then lists anything installed that isn't in the Brewfile.
- **New third-party tap:** adding it to the Brewfile is the decision to trust it. `install/install-osx.sh` runs `brew trust` for every tap the Brewfile lists, and `brew` refuses formulae from untrusted taps.
- **Tool versions:** mise handles Node, yarn, pnpm, Terraform and global npm CLIs. It reads `.tool-versions`, `mise.toml`, `.nvmrc`, `.node-version` and `package.json` `packageManager`, and installs a missing version the first time it's used. Global npm tools are pinned to exact versions (they can run install scripts): check with `mise outdated`, upgrade with `mise use -g npm:<pkg>@<version>`. The same goes for the Zed MCP servers (version in `settings.json`) and `gh poi` (tag in `install.sh`). rbenv handles Ruby: `.ruby-version` per project, `rbenv global` (3.4.11, set by `install.sh`) everywhere else. Build a Ruby with `rbenv install <version>`.
- **Before committing:** run `test/smoke.sh`. The gitleaks hook then scans the staged changes; if it flags a real secret, remove it (and rotate it) rather than bypassing the hook.
- **Updating zsh plugins:** see [zsh/README.md](zsh/README.md#plugins).

## Deliberate choices

- **One PATH file for every shell:** `shell/.config/shell/path.sh` adds Homebrew, the mise and rbenv shims, `~/.local/bin`, cargo and bun, without running any program. `.zshenv`, `.zprofile`, `~/.profile` and `~/.bashrc` all source it, so `zsh -c`, `zsh -lc`, `bash -lc` and `sh -lc` find the same tools even when started by an app launched from the Dock, which begins with only `/usr/bin:/bin:/usr/sbin:/sbin`. `.zprofile` has to reapply it because macOS's `/etc/zprofile` runs `path_helper` after `.zshenv` and puts the system folders back in front of the shims, along with Homebrew when `/etc/paths.d` lists it. Each folder is moved to the front rather than added again, so re-sourcing (nested bash, `.zprofile`) never piles up duplicates. Add new PATH entries in `path.sh`, nowhere else.
- **Desktop AI apps read the shell environment when they start:** Claude Desktop and VS Code-based editors (Cursor, Antigravity) capture your login shell's environment at launch, so restart them after changing PATH or `zshenv.local`. Commands they run later start new shells, which pick up `path.sh` either way.
- **Claude Code's Bash tool runs bash 5, not zsh:** `.zshenv` sets `CLAUDE_CODE_SHELL` to Homebrew's bash (macOS's `/bin/bash` is 3.2). Agents write bash, and in zsh an unquoted `$VAR` doesn't split into words, so a list of files silently arrives as one argument. Codex still runs `/bin/zsh -lc`, which has no equivalent switch. Restart Claude Desktop after changing it, since it reads the environment at launch.
- **Agent shells drop the interactive extras:** when `AI_AGENT`, `CLAUDECODE`, `CURSOR_AGENT` or `CODEX_SANDBOX` is set, `.zshrc` sets `AGENT_SHELL`, turns off spelling correction and sets `PAGER`/`GIT_PAGER` to `cat`, and `aliases.zsh` skips the `ls`/`cat`/`cp`/`mv`/`rm` aliases, so an agent driving a terminal never waits on a prompt or pager. Add another tool's variable to that line in `.zshrc`.
- **App launchers use `open`:** launcher aliases (kept in the local `~/.zsh/aliases.local.zsh`) start the app from launchd instead of the current shell, so it doesn't keep that shell's environment (a stale PATH, old `op://` references) for as long as it runs.
- **Stow uses `--no-folding`:** stow links individual files, so `~/.zsh`, `~/.config/*` and `~/.ssh` stay real directories. Files that apps write next to a linked config never land in the repo, and `~/.ssh` keeps its 0700 permissions.
- **mise runs through shims only, with no `mise activate`:** activation made every shell start noticeably slower. As a result, `[env]` sections in a `mise.toml` don't load; use `.envrc` with direnv for per-project variables.
- **Tool init scripts are cached:** `.zshrc` (starship, fzf, direnv) and `completion.zsh` (zoxide) source each tool's setup code from `~/.cache/zsh/init-*.zsh` instead of running the tool at every start. Each cache records the tool's resolved binary and regenerates after an upgrade; a run that fails leaves no cache, so the next shell tries again. Delete the folder to force a rebuild.
- **Completion setup does its full check once a day:** in between, `compinit -C` trusts the existing dump, compiled to `.zcompdump.zwc`. If a newly installed tool's completions don't appear, `rm ~/.zsh/.zcompdump` and open a new shell.
- **Ghostty's left Option key is Alt:** that makes `Alt-C` and other Alt shortcuts work on macOS. The right Option key still types special characters (ø, ç).
- **fsmonitor only in big repos:** git's file-system watcher starts a background daemon per repo and made small repos slower, so it isn't on globally. Large repos opt in: `git config core.fsmonitor true`.
- **No `brew shellenv` in `.zshrc`:** `path.sh` already puts Homebrew behind the shims, and `completion.zsh` adds Homebrew's completions folder. Running `brew shellenv` there would push Homebrew back in front, and its own `node` would win over the project's version.
- **Nested zsh reads `~/.zsh/.zshenv`:** `ZDOTDIR` is exported, so a zsh started from another one (or by an editor's shell integration) reads `$ZDOTDIR/.zshenv`, which only sources `~/.zshenv`.
- **Ruby belongs to rbenv, not mise:** some projects (sentry-cocoa's hooks and `make init`) call `rbenv` directly. Ruby is disabled in mise (`disable_tools`); a mise `ruby` shim would loop with rbenv's `system` fallback.
- **mise ignores Volta pins:** it doesn't read the `"volta"` field in `package.json`. Projects pinned only there need a `.tool-versions` or `.nvmrc`.
- **mise blocks low-download npm packages:** the npm backend refuses packages with fewer than 1,000 weekly downloads. That is a supply-chain check; override it only for a package you trust.
- **Git config lives in `~/.config/git/`; there is no `~/.gitconfig`:** git reads this location natively. If `~/.gitconfig` exists, git reads it as well and it overrides these settings, so don't create one. `git config --global` writes into the linked file, which is this repo.
- **Ghostty config is the XDG file only:** on macOS, a `~/Library/Application Support/com.mitchellh.ghostty/config.ghostty` would load after it and override it, so keep that file absent.
- **espanso uses `~/.config/espanso` on macOS too:** its macOS default is under `~/Library`, but it also reads `~/.config/espanso`, which matches Linux, so one package serves both. If a reinstall recreates a `~/Library` config folder, stop espanso and delete that folder, or espanso may read it instead.
- **Zed's MCP servers start through `op run`:** `settings.json` is public, so API keys never go in it. Each server's `env` holds `op://` references that `op run` resolves at launch. A new keyed server follows the same pattern. Zed's settings UI writes keys inline, so check `git diff` after changing MCP settings there. If `~/.config/zed/settings.json` ever stops being a link (`ls -l` shows a plain file), Zed replaced it on save: copy the changes into the repo and relink.
- **SSH uses public keys and 1Password:** `ssh/.ssh/config` points `IdentityFile` at public keys, and 1Password's agent signs with the private half. `IdentityAgent` is `~/.1password/agent.sock`, 1Password's socket on Linux; on macOS `install-osx.sh` links that path to the app's socket. `Host *` sets `IdentitiesOnly yes`, so a server is offered only the key its `Host` block names, not every key in the agent (which would let it link personal and work accounts, and can hit its limit on auth attempts). A host with no `IdentityFile` gets only ssh's default `~/.ssh/id_*` keys, and none exist, so every host you log in to with a key needs a `Host` block naming it (work ones in `~/.ssh/config.d/`, see Git identities). A new key means adding its `.pub` to `ssh/.ssh/`, naming it in a `Host` block, and relinking. Never add a private key.
- **The login shell is macOS's `/bin/zsh`:** Homebrew's zsh is only a patch release newer, and a login shell that depends on Homebrew breaks when Homebrew does.
- **Some apps are deliberately not in the Brewfile:** Spark (App Store), Cursor (needs App Management permission to adopt), and Parallels, Teams, Outlook, OpenVPN Connect and Logi Options+ (vendor installers). They update themselves. `brew bundle cleanup` ignores them because Homebrew didn't install them.

## Git identities

Identities are not in the repo: each `*.gitconfig` in `git/.config/git/` holds a `[user]` name, email and `signingkey` (apart from `identities.gitconfig`, which picks between them), is ignored by git, and is linked into `~/.config/git/` with the rest of the package. On a new machine, copy them in (keeping a copy in 1Password is the easy way) before running `install.sh`; without them git still works, with no identity set.

`~/.config/git/config` uses `personal.gitconfig` as the default identity. Which identity a repo gets lives in the untracked `identities.gitconfig` in the same folder, so the public repo names no employers: `includeIf "gitdir:..."` blocks there switch name, email and signing key for repos under specific folders (`~/Code/<work>/`), and `includeIf "hasconfig:remote.*.url:..."` blocks do the same by remote URL, so a clone outside `~/Code` still gets the right identity. Remote patterns match the URL as written in the repo, before `insteadOf` rewrites it, and `**` only spans folders next to a `/` (write `host:*/**`, not `host:**`). Commits and tags are signed with SSH keys through 1Password. Machine-only overrides go in the untracked `~/.config/git/local.gitconfig`; it's read before `identities.gitconfig`, so a `user.*` setting there loses to its rules. Work SSH hosts and their public keys likewise live in `~/.ssh/config.d/` and `~/.ssh`, which `ssh/.ssh/config` includes, and work aliases in `~/.zsh/aliases.local.zsh`. Keep copies of all of these in 1Password, and on a new machine copy the SSH ones in before the first work clone: until then work hosts are offered no key.

`git log --show-signature` verifies signatures against `~/.ssh/allowed_signers`. `install/install-signers.sh` builds it from the identity files (an identity without an email uses the personal one); rerun it after adding or changing an identity.

## Secrets

Nothing secret is committed, and the gitleaks pre-commit hook enforces it. Your git identities (names, emails, signing keys) and private espanso snippets (`espanso/.config/espanso/match/local.yml`) are local files too. Work and machine-specific values, including `op://` references (resolved only when a command runs under `op run`), live in the untracked `~/.zsh/zshenv.local`, which `zshenv` sources last. Private SSH keys live in 1Password; `~/.ssh` is a real directory, so anything else there (keys, `known_hosts`, `allowed_signers`) never enters the repo. `.gitignore` also lists the machine-local files (`.zhistory`, `zshenv.local`, `local.gitconfig`, completion caches) that would land inside a package if stow ever folded a folder into a link.
