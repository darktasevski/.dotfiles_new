# Cheatsheet

Everything this setup gives you, grouped by what you're trying to do. Each entry says when to reach for it and why it beats the obvious alternative.

## Habits worth building first

These already exist and save real time, but shell history shows them rarely or never used. Pick two a week.

1. **`Ctrl-R`** instead of scrolling with `Up`. Type any fragment of a command you ran months ago.
2. **`zi`** when `z` guesses wrong. It shows every matching directory in fzf.
3. **`fwr`** instead of `git worktree remove <path>`. Pick several stale worktrees with `Tab` and remove them in one go.
4. **`git files` / `git stat`** before opening a PR. They show what this branch changed since it left main, without the noise of `git diff main`.
5. **`git fixup <commit>`** instead of `git commit --amend` when the fix belongs to an older commit.
6. **`lt`** instead of `ls` then `cd` then `ls`. It shows two levels of the tree with git status.
7. **`Ctrl-X Ctrl-E`** when a command grows past one line. It opens the command line in nvim.
8. **`Ctrl-G` then `Ctrl-B`** (or `Ctrl-H`, `Ctrl-S`) to pick a branch, commit or stash into whatever git command you're typing, instead of copying names and hashes by hand.

## Move around

| Command | When | Why / how |
|:--|:--|:--|
| `z <part>` | Jump to a directory you've visited before | Ranks by frequency and recency, so `z dot` lands in `~/.dotfiles` from anywhere. |
| `zi <part>` | `z` picks the wrong match, or you don't remember the name | Interactive fzf list of every match. |
| `Alt-C` (left Option) | `cd` into a subdirectory below the current one | fzf over all subdirectories (hidden too, `.git` skipped) with a tree preview. |
| `cd` then `Ctrl-G Ctrl-W` | Switch to another worktree of the current repo | Picks a worktree path into the command line. |
| `mkcd <dir>` | Creating a directory you're about to work in | `mkdir -p` and `cd` in one step. |
| `cd -` | Go back to where you just were | Built into zsh; `AUTO_PUSHD` also keeps a stack you can see with `dirs -v`. |

## Look at files

| Command | When | Why / how |
|:--|:--|:--|
| `l` / `ll` | Normal listing | `eza -lh`, directories first, with icons. |
| `la` | Include hidden files | Same as `l` plus dotfiles. |
| `lt` / `lta` | Get a feel for an unfamiliar folder | Two-level tree with sizes and git status per file; `lta` includes hidden. |
| `cat <file>` | Read a file | Aliased to `bat`: syntax highlighting, line numbers, git change markers. Use `command cat` for raw output. |
| `Ctrl-T` | Insert a file path into the command you're typing | fzf over all files with a bat preview. Works mid-command: `nvim` then `Ctrl-T`. |
| `extract <archives...>` | Unpack anything | bsdtar for every archive (tar of any compression, zip, 7z, rar, iso); gunzip, bunzip2, unxz, unzstd or uncompress for single compressed files. Upper-case extensions (`IMG.ZIP`) work too. |
| `back <files...>` | Before editing something risky by hand | Copies each file to `<file>.bak`. |

## Find things

| Command | When | Why / how |
|:--|:--|:--|
| `Ctrl-R` | Re-run or tweak a past command | Fuzzy search over 100,000 history entries. |
| `Up` / `Down` | You remember how the command starts or a word in it | Type part of it first, then `Up` cycles only through matches. |
| `rg <pattern>` | Search file contents | Fast, respects `.gitignore`. `rg -l` lists files only, `rg -t ts` limits to a file type. |
| `fd <name>` | Find files by name | Respects `.gitignore`; `fd -e md` by extension, `fd -H` includes hidden. |
| `git fcommit <text>` | "When did this line of code appear or disappear?" | Searches every commit's diff for the text (`git log -S`). |
| `git findbranch <sha>` | "Which branches contain this commit?" | Lists local and remote branches. |

## Edit the command line

| Key | When | Why / how |
|:--|:--|:--|
| `Right` or `End` | The grey suggestion is what you want | Accepts the autosuggestion from history. |
| `Ctrl-X Ctrl-E` | A command gets long or multi-line | Opens it in nvim; save and quit to run it. |
| `Ctrl-A` | You want to see or tweak what an alias expands to | Expands the alias under the cursor. (Use `Home` for start of line.) |
| `Ctrl-L` | Clear the screen | |
| `reload` | After changing zsh config | Replaces the shell with a fresh login zsh. |

## Git: everyday

`g` is `git`, so `g cb <branch>` works for every alias below.

| Command | When | Why / how |
|:--|:--|:--|
| `git cb <branch>` | Start or switch to a branch | Switches if it exists, creates it if not. |
| `git cn` / `git cm` / `git cdo` / `git cdv` | Back to main / master / develop / dev | Shorter than `git switch main`. |
| `git st` | Check what's changed | `git status`, already short with branch and ahead/behind (`status.short`, `status.branch`). |
| `git aa` | Stage everything in the current directory | `git add .` |
| `git com "<msg>"` | Commit | `commit --message`. A plain `git commit` opens the editor with the diff below the message (`commit.verbose`). |
| `git fix` | Add staged changes to the last commit, same message | `commit --amend --no-edit`. Only before pushing, or follow with a force-push. |
| `git uncommit` | Undo the last commit but keep its changes | `reset --soft HEAD~1`. |
| `git unstage <file>` | Take a file out of the staging area | |
| `git p` / `git l` | Push / pull | Pull rebases (`pull.rebase`), and a new branch's first push sets its upstream. |
| `git synced` | Bring your branch up to date with main | Rebases onto `origin/<main branch>`. |
| `git fap` | See everything on every remote | Fetch all, prune deleted branches. Plain `git fetch` prunes too (`fetch.prune`). |
| `standup` | "What did I do yesterday?" | Your commits from the last 24 hours in this repo. |

## Git: reviewing and cleaning up history

| Command | When | Why / how |
|:--|:--|:--|
| `git files` / `git stat` | Before a PR or review | Files (or diffstat) changed since the branch left main. Set `GIT_REVIEW_BASE` to compare against another branch. These, `synced` and `squash` find main through `origin/HEAD`; if they fail, run `git remote set-head origin -a` once. |
| `git difw` | Prose or long lines changed | Word-level diff instead of whole lines. |
| `git lg` | See branch structure | Compact graph of the log. |
| `Ctrl-G Ctrl-H` | Browse commits and insert a hash | fzf over the log with each commit previewed; works mid-command, e.g. `git show` then `Ctrl-G Ctrl-H`. |
| `git fixup <commit>` | A fix belongs to an earlier commit on your branch | Commits the staged changes as a fixup and autosquashes them into `<commit>`. Needs a clean working tree apart from what's staged. It opens the rebase todo list; save and quit to apply. |
| `git squash` | Tidy all branch commits before merging | Interactive rebase of just this branch's commits; the branch stays on the same base. |
| `git m <branch>` | Merge and keep the branch visible in history | `merge --no-ff`. |
| `git mergetool` | Resolve merge conflicts | Opens VS Code's three-way merge editor. In a terminal-only session: `git mergetool --tool=nvimdiff`. |
| `bye-bye-branches` | Local branches piling up after merged PRs | Deletes local branches whose remote branch is gone. Worktree branches are left alone. |
| `gh poi` | Clean up branches whose GitHub PR was merged, squash merges included | Run `gh poi --dry-run` first. Uses the active `gh` account, so repos it can't see fail; `gh auth switch` first. GitHub only; use `bye-bye-branches` for Bitbucket. |
| `git switch` then `Ctrl-G Ctrl-B` | Check out a branch you can't remember the name of | fzf over local and remote branches with a log preview. |

Reading diffs: the pager is delta. Press `n` / `N` to jump between files. Moved code shows in its own colour; conflicts show the original text too (`zdiff3`). For a one-off side-by-side view: `git -c delta.side-by-side=true diff`.

## Git: stashes and worktrees

| Command | When | Why / how |
|:--|:--|:--|
| `git sta` | Park uncommitted work | `git stash`. |
| `Ctrl-G Ctrl-S` | Find a stash | fzf list with each stash's diff previewed; inserts its name, e.g. after `git stash pop `. |
| `git worktree add ../<dir> -b <branch>` | Work on two branches at once | A second checkout of the same repo; no stashing needed. |
| `Ctrl-G Ctrl-W` | Jump between worktrees | Inserts the picked worktree's path (`cd` first to jump). |
| `fwr` | Clean up worktrees (agent runs leave many) | `Tab` picks several; dirty ones are kept and the message shows the `--force` command. Prunes stale entries afterwards. |

## Ghostty

| Key / setting | When | Why / how |
|:--|:--|:--|
| `` Ctrl+` `` | A quick command from any app | Drop-down terminal from the top of the screen; hides when you click away. Needs Accessibility permission for Ghostty. |
| `Cmd+Z` after closing a tab or split | You closed the wrong one | Ghostty reopens it if you undo within 5 seconds. |
| `Cmd+Shift+P` | Find a Ghostty action without remembering its shortcut | Command palette. |
| Select text | Copy from the terminal | Selecting copies straight to the clipboard; no `Cmd+C` needed. |
| `Cmd+Shift+,` | After editing `config.ghostty` | Reloads the config. |
| Long-running commands | Start a build, switch tabs | A command of 10 s or longer that finishes in a tab you're not looking at sends a macOS notification. |

## Help

| Command | When | Why / how |
|:--|:--|:--|
| `tldr <command>` | You need the common usage, not the whole manual | Short, example-first pages (tealdeer). `tldr --update` refreshes them. |
| `Ctrl-G ?` | Forgot an fzf-git key | Lists every `Ctrl-G` binding. |

## Ports and network

| Command | When | Why / how |
|:--|:--|:--|
| `snitch <port\|name>` | "What's listening on port 3000?" or "which ports does node listen on?" | Exact port match; names match case-insensitively. |
| `snatch <port>` | A dev server is stuck holding a port | Stops only the process listening on it (clients such as browser tabs are left alone); `kill -9` only if it ignores a normal stop for a second. |
| `ports` | See every listening port | fzf list (asks for sudo). |
| `serve [port] [bind]` | Preview a folder over HTTP | Python static server on 127.0.0.1:8888 by default; `serve 8000 0.0.0.0` shares it with the network. |
| `myip` | Your local network IP | |

## Tool versions and project environments

| Command | When | Why / how |
|:--|:--|:--|
| `mise use node@22` | Pin a tool for the current project | Writes to the project's existing mise config, or creates `mise.toml` here. mise also reads `.nvmrc`, `.node-version` and `.tool-versions`. |
| `mise use -g <tool>@<version>` | Change a global default | Edits `mise/.config/mise/config.toml` in this repo. |
| `mise ls` / `mise outdated` / `mise up` | See, check or upgrade installed tools | Missing versions install on first use anyway. |
| `rbenv local <version>` | Pin Ruby for a project | Writes `.ruby-version`; build it with `rbenv install <version>`. |
| `direnv allow` | After creating or editing an `.envrc` | Loads per-project environment variables on `cd`, unloads them on leave. |
| `uv tool install <pkg>` / `uv tool upgrade --all` | Install a Python CLI globally | Isolated environment per tool (replaces pipx). |
| `nrn <script>` | Run a package.json script | `npm run`. |

## Homebrew and these dotfiles

| Command | When | Why / how |
|:--|:--|:--|
| `brewup` | Weekly maintenance | Updates and upgrades everything, then lists anything installed that isn't in the Brewfile. |
| `brew bundle -g check` / `-g install` | After editing `osx/Brewfile` | Checks or installs against the repo's Brewfile from any directory. |
| `brew bundle -g cleanup --force` | Remove what's no longer in the Brewfile | Run without `--force` first to see the list. |
| `cd ~/.dotfiles && stow --restow shell zsh git ssh ghostty mise espanso zed starship claude git-macos` (`git-linux` on Linux) | After adding or removing a file in a package | Recreates the links into `~`. |
| `test/smoke.sh` | Before committing dotfiles changes | Syntax, shellcheck, the shell functions' known failure cases and a stow dry run. |
| `pre-commit run --all-files` | Scan the whole repo for secrets | The commit hook only scans staged changes. |
| `bash install/install-signers.sh` | After adding or changing a git identity | Rebuilds `~/.ssh/allowed_signers` so `git log --show-signature` can verify it. |
| `git config core.fsmonitor true` | A repo with tens of thousands of files feels slow | Turns on git's file watcher for that repo only. |
| `git -C ~/.dotfiles submodule update --remote --merge` | Update zsh plugins | Plugins are pinned submodules. |
| `promptspeed` | The shell feels slow to start | Times ten startups; currently around 55 ms each. |
| `rm ~/.zsh/.zcompdump` | Tab completion is missing for a tool you just installed | Completion setup only rescans once a day; this forces it on the next shell. |

## System

| Command | When | Why / how |
|:--|:--|:--|
| `btop` | What's eating CPU, memory or disk | Interactive monitor; `q` quits. |
| `df` | Free disk space | Human-readable sizes. |
| `calc <expr>` | Quick maths | `calc 2^10/3`; `*` and `^` need no quoting, parentheses do (`calc '(1+2)*3'`). |
| `rmf <path>` | Delete a directory tree without prompts | `rm -rf`. Plain `rm`, `cp` and `mv` ask before overwriting or deleting. |
| `sudo <alias>` | Run an alias as root | The `sudo` alias makes aliases work after it. |

On Fedora: `dnfi`, `dnfs`, `dnfu`, `dnfr`, `dnfls` (install, search, upgrade, remove, list user-installed), `fdnf` (fzf search and install), `wifi`. On Arch / Omarchy: `paci`, `pacs`, `pacu`, `pacr`, `pacls`, `yayi`, `yayu`.

## AI tools and work launchers

| Command | When | Why / how |
|:--|:--|:--|
| `wt <branch> [command]` | Start a parallel task, e.g. `wt fix-login claude` | Creates (or reuses) a worktree next to the main checkout (`<repo>-<branch>`), `cd`s into it and runs the command there, returning its status. Local or remote branches are checked out with tracking; new names branch off HEAD. |
| `fwr` | Agents left worktrees behind | Pick several with `Tab` and remove them. |
| Work launchers in `~/.zsh/aliases.local.zsh` | Claude Code, Claude desktop or Cursor with a work profile | That local file (not in the repo) holds them; `aliases.zsh` loads it. Launchers that use `open` give the app a fresh environment instead of this shell's, so relaunch the app after PATH or `zshenv.local` changes. |
| `gh auth switch` | Before `gh` or `gh poi` in repos of another GitHub account | `gh` uses one active account at a time. |

Claude Code runs its commands in bash 5 (`CLAUDE_CODE_SHELL`), so bash habits like `for f in $FILES` and `${PIPESTATUS[0]}` work there; Codex still uses zsh. Agents get a plain shell: with `AI_AGENT`, `CLAUDECODE`, `CURSOR_AGENT` or `CODEX_SANDBOX` set, `ls`, `cat`, `cp`, `mv` and `rm` are the real commands, pagers are off and spelling correction doesn't prompt.
