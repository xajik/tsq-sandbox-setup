# <Project> sandbox: agent guide

You run as **root** inside the Linux machine `<machine>` (Ubuntu), started by the `tsq` daemon from
`/root/workspace`. This is a disposable sandbox for the <Project> TaskSquad graph. You have
`sudo`/root: use it for installs and services, but stay inside the business scope in the project repo
and keep a record of every external change so it can be undone.

- Project repo: `/root/workspace/<repo>` (clone of github.com/<owner>/<repo>). **Read
  `<repo>/AGENTS.md` first.** It holds the business role, goal and graph rules; this file only
  describes the machine.
- This folder is mounted from the owner's host, so files you write here appear there. Do not leave
  stray files, screenshots or scratch output here.
- Secrets: `/root/workspace/.env` (git-ignored). Read it locally when needed. Never print, log,
  commit or paste values into reports, emails or posts.

## Browser: use `browser-harness` first

**Always use `browser-harness` for any web interaction** (automation, scraping, testing, sign-ins,
dashboards). Its skill is installed globally (`/root/.agents/skills/browser-harness`); read it before
the first use.

- A persistent Chromium with remote debugging on `http://localhost:9222` runs on the machine. Its
  profile is `/root/.config/sandbox-chrome` and is signed in to the accounts the owner set up.
- Run it like this:
  ```bash
  export PATH=/root/.local/bin:$PATH BU_CDP_URL=http://localhost:9222
  browser-harness <<'PY'
  new_tab("https://example.com")
  print(page_info())
  PY
  ```
- It starts at boot (systemd unit `sandbox-browser`). If Chromium is not running, start it with
  `sandbox-browser <url>` (Xvfb + openbox + noVNC), then retry. The owner can watch it at
  `http://<machine-host>:6080/vnc.html` with a password. Never print that password, and do not change
  the viewer's bind address.
- **Fallback:** `browser-use --cdp-url http://localhost:9222 open <url>` (skill `browser-use`).
- Use the existing signed-in sessions. **Never type passwords into sign-in pages.** If you meet a
  login wall, 2FA or CAPTCHA, stop and report it instead of bypassing it.
- Do not close tabs you did not open, and do not sign out of any account.

## Tools installed

| Tool | Notes |
|---|---|
| `browser-harness`, `browser-use`, `uv` | Browser control over CDP (see above). |
| Chromium | Playwright build at `/usr/local/bin/chromium`; browsers in `/opt/pw`. |
| `claude`, `codex` | Claude Code and Codex, both logged in. Run via `tsq`, not by hand, unless asked. |
| `tsq` | TaskSquad daemon, systemd unit `tsq` (via `/usr/local/bin/tsq-kr`, a keyring wrapper), auto-updated hourly by `tsq-autoupdate.timer`. Do not stop or reconfigure it. |
| `git`, `ssh` | GitHub over SSH with a deploy/user key in `/root/.ssh`. |
| `node` 22, `npm`, `npx`, `wrangler` | JS toolchain and Cloudflare CLI. |
| `memory` | Shared memory DB CLI (see below). |
| `sqlite3`, `python3` | `sqlite3` for read-only inspection of other databases (not `memory.db`). System Python is externally managed: use a venv or `uv`. |
| `but` | GitButler CLI (skill `but`). Use it only inside your own worktree (see Git below). |
| `rtk` | Output-compressing proxy; hooks rewrite shell commands to `rtk <cmd>` automatically. If output looks cut or altered, get the raw version with `rtk proxy <cmd>`. |
| `droidsim` | Lightweight Android device, if installed (see Android below). |
| `tmux`, `jq`, `curl`, `xvfb`, `x11vnc`, `noVNC`, `scrot`, `xdotool` | Helpers for the browser display. |
| `skills` CLI | `npx skills add <repo> --skill <name> -g` installs more global skills. |

Global skills live in `/root/.agents/skills` (shared by Claude and Codex; symlinked into
`/root/.claude/skills`).

## Android apps: use `droidsim` first

Only if `command -v droidsim` finds it; otherwise report that no Android device is available. It runs
APKs on the real Android framework without an emulator.

```bash
droidsim check app-debug.apk              # launch check: the app starts and stays up for 15 s
S=$(droidsim start 5590)                  # adb device; every agent picks its own free port
adb -s "$S" install -r app-debug.apk
adb -s "$S" install -r app-debug-androidTest.apk
adb -s "$S" shell am instrument -w <package>.test/androidx.test.runner.AndroidJUnitRunner
ANDROID_SERIAL=$S ./gradlew connectedDebugAndroidTest      # or through Gradle
droidsim run ctl dev5590 dump-views       # inspect the screen; the instance is dev<port>
droidsim stop 5590                        # always stop it when you are done
```

- Always pass `adb -s <serial>`. Stop devices with `droidsim stop`, never `pkill`: others may be in use.
- Good for launch checks, Compose UI tests, Room and logic tests.
- **Not supported:** Google Play Services (Maps, fused location, Firebase that needs it), permission
  dialogs, deep links, offline toggles, background lifecycle, WebView inside instrumented tests, camera.
  Report these as "needs an emulator or a phone"; do not call them app bugs or mark them as passed.
- The device shell knows only `pm`, `am`, `settings`, `getprop`, `wm`, `input`, `ls` and `echo`.
- Do not quote its timings as app performance. A release still needs a check on a real device.
- Full guide: https://gist.github.com/tajchert/ccc05e87d94c3ab19b3e986afd504d0a

## Cheap local intelligence (OMLX, optional)

If the owner runs an OpenAI-compatible OMLX server on the host, it is reachable at `$OMLX_URL`
(default `http://omlx:8000/v1`). It is free: use it for small, well-scoped jobs (rewrites,
classification, extraction to JSON) and validate its output. Do not trust it for multi-step reasoning,
facts, shipped code or anything outward-facing. List models with `curl -s $OMLX_URL/models`.

## Shared memory database (`memory` CLI)

All agents on this machine share one memory database, `/var/lib/agent-memory/memory.db`
(SQLite + sqlite-vec; embeddings from `embeddinggemma-2-bf16` via OMLX). **You must maintain it.**
Access it **only through the `memory` CLI**; never open the DB file directly. Never store secrets.

```bash
memory search "how do I deploy the worker" -k 5      # semantic; --kind K to filter; --text = substring
memory add "what you learned or did" --kind learning --tags deploy --agent <your-name>
echo "long note" | memory add - --kind work           # '-' reads stdin
memory list --limit 20 [--kind K] [--tag T] [--agent A]
memory get 12 ; memory update 12 --text "..." ; memory delete 12
memory reindex   # re-embed notes saved while OMLX was down;  memory info
```

Kinds: `note`, `thought`, `learning`, `decision`, `work`. Habit: `memory search` at the start of a
task; `memory add` after each meaningful step, decision or surprise (what, why, evidence: commit hash,
path or ID); update or delete entries that turn out wrong. Set `MEMORY_AGENT=<your-name>`.

## Git: every change in its own worktree

All git changes to the project repo (edits, commits, merges, rebases) happen in a **separate git
worktree**, never in the main checkout. Agents run in parallel, and a branch switch or a half-finished
edit in the shared checkout breaks everyone else's work.

- The main checkout `/root/workspace/<repo>` stays on `main` and clean. Do not edit files, commit,
  `git checkout`/`git switch` or stash there. Its only allowed changes are `git pull --ff-only` and
  `git worktree add/remove/prune`.
- Start each task in a new worktree on a new branch from `main`:
  ```bash
  cd /root/workspace/<repo> && git pull --ff-only
  git worktree add -b <type>/<short-name> /root/worktrees/<short-name> main
  cd /root/worktrees/<short-name>
  ```
  `<type>` is one of `docs`, `feat`, `fix`, `ops`, `draft`. One worktree per task; never share one.
- GitButler (`but`) is optional; plain `git` is always fine. Run `but` **only inside your worktree**,
  for example `but diff`, then `but commit -m "..." <id>` without `-b`. Never run a `but` command that
  changes anything in the main checkout: `but commit -b` there switches it off `main`. Where the `but`
  skill says otherwise (never use `git` writes, work in a shared checkout), this file wins.
- Worktrees live under `/root/worktrees/` (inside the machine, not the host mount). Git records
  worktree paths as absolute paths, so run git for this repo **inside the machine only**.
- Git-ignored files are not copied into a worktree. If a tool needs `.env`, symlink it:
  `ln -s /root/workspace/.env .env`. Run `npm ci` (or the repo's setup) before you build or test.
- Merge into `main` only when the approved plan or the owner says so. Merge in the worktree, then
  move `main` forward from the main checkout with `git merge --ff-only <branch>`.
- When the branch is merged or abandoned: `git worktree remove /root/worktrees/<short-name>`, then
  `git branch -d <branch>`. Record the branch name and commit hash in `memory`.
- Push over SSH. Before pushing, or after a rejected push, `git pull --rebase`. Small coherent commits,
  stage only your files, no force push, no history rewrites.

## Rules

- Stay lawful and honest. No fake reviews or deception.
- Report CAPTCHAs, 2FA and login walls. Never enter, print or store passwords, API keys or tokens.
- Record every external change (DNS, submissions, posts, emails, settings) with how to undo it.
- Anything that costs money needs the owner's approval first.
- Report blocked access or missing approval instead of guessing.
