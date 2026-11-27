# Zsh

- `.zshenv` - environment variables and PATH (through `~/.config/shell/path.sh`); read at the start of every zsh, scripts included. A zsh started from another one reads `~/.zsh/.zshenv` instead (`ZDOTDIR` is exported), which sources this file. It ends by sourcing `~/.zsh/zshenv.local` if present: put work or machine-specific values there (it is not tracked).
- `.zsh/.zprofile` - login shells only: reapplies `path.sh` after macOS's `path_helper` reorders PATH.
- `.zsh/.zshrc` - interactive shell: options, plugins, key bindings, prompt.
- `.zsh/aliases.zsh` - aliases.
- `.zsh/completion.zsh` - completion setup.
- `.zsh/scripts.zsh` - shell functions (below).
- `.zsh/scripts_fzf.zsh` - fzf-powered functions (below).
- `.zsh/dircolors` - `ls` colours on Linux (macOS has no `dircolors`).

For when to use what, see the repo's [CHEATSHEET.md](../CHEATSHEET.md).

Arguments are shown as `<arg>`; `<arg=default>` means the argument is optional.

## Key bindings

| Key | Action |
|:----|:-------|
| `Ctrl-R` | Fuzzy-search shell history (fzf) |
| `Ctrl-T` | Insert a file path (fzf, with a bat preview) |
| `Alt-C` | `cd` into a subdirectory (fzf, with an eza tree preview) |
| `Ctrl-L` | Clear the screen |
| `Ctrl-G` then `Ctrl-B` / `Ctrl-H` / `Ctrl-S` / `Ctrl-W` / `Ctrl-F` | Pick a git branch / commit / stash / worktree / file (fzf-git.sh); `Ctrl-G ?` lists all |
| `Up` / `Down` | Search history for what you've typed so far |
| `Right` / `End` | Accept the grey autosuggestion |
| `Ctrl-X Ctrl-E` | Edit the current command line in `$EDITOR` |
| `Ctrl-A` | Expand the alias under the cursor |

For directories, use zoxide: `z <part of path>` jumps, `zi` picks interactively.

## Plugins

Git submodules in the repo's top-level `zsh-plugins/`, used in place with no plugin manager: `.zshrc` sources zsh-autosuggestions, zsh-syntax-highlighting and zsh-history-substring-search, and (when fzf is installed) loads fzf-git.sh on the first `Ctrl-G`; `completion.zsh` adds zsh-completions to `fpath`. Update them with:

```bash
git -C ~/.dotfiles submodule update --remote --merge
```

starship, direnv and zoxide come from Homebrew or dnf and are hooked in only when installed. The fzf key bindings, fzf-git.sh and the fzf functions (`fwr`, `fdnf`) need fzf.

## Typing and completion

- **Tab** inserts the first match right away (`MENU_COMPLETE`); keep pressing it to cycle, `Shift-Tab` goes back.
- **A bare directory name** `cd`s into it (`AUTO_CD`).
- **Typos** in a command name prompt "correct 'x' to 'y'?" (`CORRECT`); answer `n` to run it as typed.
- **`Ctrl-S` / `Ctrl-Q`** don't freeze the terminal (flow control is off), so fzf-git's `Ctrl-G Ctrl-S` works.

## Functions

### Files and archives

- `mkcd <dir>` - create a directory (with parents) and `cd` into it.
- `back <files...>` - copy each file to `<file>.bak`.
- `extract <archives...>` - extract archives with bsdtar (tar of any compression, zip, 7z, rar, iso) and single gz, bz2, xz or zst files with their own tools.

### Git

- `bye-bye-branches` - fetch with prune, then delete local branches whose remote branch is gone. Branches checked out in a worktree are left alone.
- `wt <branch> [command...]` - create (or reuse) a worktree for the branch next to the main checkout, `cd` into it and run the command (e.g. `claude`) there; returns the command's status. A branch on any remote is checked out with tracking.

### Network

- `ports` - list listening TCP ports in fzf.
- `snitch <port|name>` - show what listens on a port, or which ports a program listens on (name match is case-insensitive).
- `snatch <port>` - stop the program listening on a port: TERM first, KILL after a second if it's still running. Clients connected to the port are not touched.
- `serve <port=8888> <bind=127.0.0.1>` - serve the current directory over HTTP with Python; only this machine can reach it unless you pass `0.0.0.0`.

### Shell

- `calc <expression>` - calculator, e.g. `calc 2^10/3`; quote expressions with parentheses (`calc '(1+2)*3'`).
- `promptspeed` - time ten shell startups.

## fzf functions

Branch, commit, stash and worktree pickers come from [fzf-git.sh](https://github.com/junegunn/fzf-git.sh), a submodule in `zsh-plugins/` (key bindings above).

- `fwr` - pick worktrees (`Tab` picks several) and remove them, then prune stale entries. Works from inside a picked worktree (you end up in the main checkout). Worktrees with uncommitted changes are kept; the message shows the `--force` command.
- `fdnf` - search dnf packages and install the selected ones (Fedora).
