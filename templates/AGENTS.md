# <Project> sandbox: agent guide

You run as **root** inside the Linux machine `<machine>` (Ubuntu), started by the `tsq` daemon from
`/root/workspace`. This is a disposable sandbox for the <Project> TaskSquad graph. You have
`sudo`/root: use it for installs and services, but stay inside the business scope in the project repo
and keep a record of every external change so it can be undone.

- Project repo: `/root/workspace/<repo>` (clone of github.com/<owner>/<repo>). **Read
  `<repo>/AGENTS.md` first.** It holds the business role, goal and graph rules; this file only
  describes the machine and the TaskSquad tools available to you.
- This folder is mounted from the owner's host, so files you write here appear there. Do not leave
  stray files, screenshots or scratch output here.
- Secrets: `/root/workspace/.env` (git-ignored), plus any other secrets file the owner left in
  `/root/workspace` (for example `secret.ini`). They can hold account logins, such as the business
  mailbox. Read them locally when needed. Never print, log, commit or paste values into reports,
  emails or posts.

## Access: fix what is missing yourself

You are expected to unblock yourself. Nobody watches this machine while a task runs, so a missing
login, key or tool is your job to fix, not a reason to stop. Check your access at the start of every
task that needs GitHub, Cloudflare or another web account, and again whenever something is refused.

```bash
ls -a /root/workspace                                  # secrets files: names only, never cat them into output
ssh -T git@github.com 2>&1 | head -1                   # want "Hi <user>!"
command -v gh && gh auth status                        # GitHub CLI
wrangler whoami                                        # Cloudflare CLI
curl -s localhost:9222/json/version | jq -r .Browser   # agent browser is up
```

Fix each gap in this order, and check again after each fix:

1. **Business mailbox first.** Sign in to the mailbox from the secrets file in the agent browser
   (`browser-harness`, see below). It receives the verification codes, magic links and password
   resets for the other accounts. If the provider offers "Sign in with Google", use it with this mailbox.
2. **GitHub over SSH with this machine's own key.** Do not depend on a key forwarded from the
   owner's computer (`SSH_AUTH_SOCK`): it is often absent, and the `IdentitiesOnly yes` line below
   makes ssh ignore it anyway.
   ```bash
   test -f /root/.ssh/id_ed25519_github || ssh-keygen -q -t ed25519 -N '' -C "<machine>-sandbox" -f /root/.ssh/id_ed25519_github
   grep -qsF id_ed25519_github /root/.ssh/config || printf '\nHost github.com\n  IdentityFile /root/.ssh/id_ed25519_github\n  IdentitiesOnly yes\n' >> /root/.ssh/config
   chmod 600 /root/.ssh/config
   cat /root/.ssh/id_ed25519_github.pub                # a public key: safe to read and paste
   ```
   Sign in to GitHub in the agent browser and add that public key at
   `https://github.com/settings/ssh/new`, titled `<machine>-sandbox`. Then `ssh -T git@github.com`.
3. **GitHub CLI.** If `gh` is missing, install it from GitHub's apt repository:
   ```bash
   install -d -m 755 /etc/apt/keyrings
   curl -fsSL https://cli.github.com/packages/githubcli-archive-keyring.gpg -o /etc/apt/keyrings/githubcli-archive-keyring.gpg
   chmod 644 /etc/apt/keyrings/githubcli-archive-keyring.gpg
   echo "deb [arch=$(dpkg --print-architecture) signed-by=/etc/apt/keyrings/githubcli-archive-keyring.gpg] https://cli.github.com/packages stable main" > /etc/apt/sources.list.d/github-cli.list
   apt-get update && apt-get install -y gh
   ```
   Then sign in with the device flow. `gh` shows the code only in a terminal and waits until you
   approve, so run it in its own tmux session:
   ```bash
   tmux new-session -d -s gh-login 'BROWSER=true gh auth login --hostname github.com --git-protocol ssh --web --skip-ssh-key'
   sleep 5; tmux capture-pane -p -t gh-login | grep -o '[A-Z0-9]\{4\}-[A-Z0-9]\{4\}'   # the one-time code
   tmux send-keys -t gh-login Enter                     # gh starts waiting for your approval
   ```
   Open `https://github.com/login/device` in the agent browser, where GitHub is signed in, enter
   the code and authorize. Check with `gh auth status`, then `tmux kill-session -t gh-login` if it
   is still open.
4. **Repositories.** Clone what the task needs over SSH into `/root/workspace` if it is not there
   yet: `git clone git@github.com:OWNER/REPO.git`. Use SSH remotes, not HTTPS with a password.
5. **Cloudflare.** Sign in to `https://dash.cloudflare.com` in the agent browser. Then start
   wrangler's login in the background and open the URL it prints in the agent browser:
   ```bash
   wrangler login --browser=false </dev/null >/tmp/wrangler-login.log 2>&1 &
   sleep 3; grep -o 'https://dash.cloudflare.com/oauth2/auth[^ ]*' /tmp/wrangler-login.log
   ```
   Allow access. The callback goes to `localhost:8976` on this machine, where wrangler is
   listening. Check with `wrangler whoami`, then `rm /tmp/wrangler-login.log`.
6. **Any other service.** Sign in the same way with the logins from the secrets file, in the agent
   browser. Install any missing tool with `apt-get`, `npm -g` or `uv tool`.

Rules for logins:

- Type a credential only into the official sign-in page of the service it belongs to, in the agent
  browser or that service's own CLI. Never put it in a shell command line, a URL, a file, a note,
  memory, a report or a screenshot you share.
- A code sent to the business mailbox is yours to read and use. If a sign-in needs a phone, an
  authenticator app, a hardware key or a CAPTCHA, stop and report it. Never use a CAPTCHA-solving
  service or work around one.
- Keep the accounts as you found them. Do not change passwords, recovery details, 2FA or billing,
  and do not sign out of anything.
- Record each fix without secret values: what you did, and how to undo it, in `memory`
  (`--kind work --tags access`) and in `/root/workspace/SANDBOX.md`. Push a `global` tsq memory
  saying which access now works, so the next agent does not repeat the work.
- Report a gap as blocked only after you tried these steps, and name the step that failed.

## TaskSquad agent API

In a daemon-started task, run `tsq` from the configured work directory (`/root/workspace`).
It uses `TSQ_AGENT_TOKEN` automatically until the session ends. Never print or copy it, pass
agent or project IDs, or run `tsq login` to recover a missing session. Project writes are
attributed to you. Keep credentials and personal data out of notes, memory and skills.

### Project documents

Save reports, plans and handoffs as **notes**. Search first and use the ID from the list to
read a note. Each create makes a new document. Return its ID to the requester.

```bash
tsq note list --query "Release checklist" --limit 5
tsq note get "$note_id"
tsq note create --title "Release checklist" --tags release,qa --file "$report_path"
```

### Durable facts

Search both scopes at task start. Use `global` for facts the whole project should know and
`local` for directory-specific facts under `.tsq/memory/`. The workspace is host-mounted.
The separate `memory` CLI below records machine activity and does not sync to TaskSquad.

```bash
tsq memory search "release process"
tsq kb search "release process"   # if the project has a tsq/kb/ knowledge base
tsq memory push --scope global --category preferences --title "Release conventions" --tags release --file "$fact_path"
```

Categories are `personal`, `preferences`, `structure`, `architecture` and `events`.
Both note creation and memory push accept Markdown on stdin when you omit `--file`.

### Reusable procedures

Check existing skills before publishing a procedure. Use a `tsq-` name. Inspect the current
version before updating it and preserve any supporting files. Pushing the same name replaces
the entire skill. Choose one upload form.

```bash
tsq skill list
tsq skill get tsq-release-check
tsq skill push --name tsq-release-check --description "Verify a release before publishing" --file "$instructions_path"
# For a skill with scripts or references, upload the complete folder or ZIP instead.
tsq skill push ./tsq-release-check
```

For a bundle, include `name` and `description` in the root `SKILL.md` frontmatter.
Hidden files are skipped and symlinks are rejected. Review the contents before uploading.

For an image in a task reply, use `tsq send-image --task "$TSQ_TASK_ID" "$image_path" --caption "Release preview"`.

## Browser: use `browser-harness` first

**Always use `browser-harness` for any web interaction** (automation, scraping, testing, sign-ins,
dashboards). Its skill is installed globally (`/root/.agents/skills/browser-harness`); read it before
the first use.

- A persistent Chromium with remote debugging on `http://localhost:9222` runs on the machine. Its
  profile is `/root/.config/sandbox-chrome` and keeps every session signed in there. If an
  account you need is signed out, sign in yourself (see **Access** above).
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
- Use the existing signed-in sessions. At a login wall, sign in with the secrets-file logins under
  the rules in **Access** above. If you meet a CAPTCHA or a 2FA step you cannot complete from the
  business mailbox, stop and report it instead of bypassing it.
- Do not close tabs you did not open, and do not sign out of any account.

## Linux desktop control

Use `computer-use-linux` for native apps and system dialogs on the shared Xvfb desktop.
Keep using `browser-harness` first for web pages. Both Claude Code and Codex have the
stdio MCP server and the skill at `/root/.agents/skills/computer-use-linux/SKILL.md`.

1. Use `list_windows` to identify your target. Inspect it with `get_app_state` or a
   window-specific `screenshot` if the app exposes no accessibility tree.
2. Target the window by ID, check focus before typing and verify each action with
   `screenshot_after`. Stop if another agent or the owner is using the target.
3. Keep screenshots private. The same password, login and CAPTCHA rules apply here.

For diagnostics in a shell, select the sandbox display explicitly.

```bash
DISPLAY=:99 XDG_SESSION_TYPE=x11 computer-use-linux doctor | jq .readiness
DISPLAY=:99 XDG_SESSION_TYPE=x11 computer-use-linux windows
```

## Tools installed

| Tool | Notes |
|---|---|
| `browser-harness`, `browser-use`, `uv` | Browser control over CDP (see above). |
| `computer-use-linux` | Native desktop control via MCP and CLI diagnostics on display `:99`. |
| Chromium | Playwright build at `/usr/local/bin/chromium`; browsers in `/opt/pw`. |
| `claude`, `codex` | Claude Code and Codex, both logged in. Run via `tsq`, not by hand, unless asked. |
| `tsq` | TaskSquad daemon, systemd unit `tsq` (via `/usr/local/bin/tsq-kr`, a keyring wrapper), auto-updated hourly by `tsq-autoupdate.timer`. Do not stop or reconfigure it. |
| `git`, `ssh` | GitHub over SSH with this machine's own key, `/root/.ssh/id_ed25519_github`. If GitHub refuses it, add it yourself (see **Access**). |
| `gh` | GitHub CLI. If it is missing, install it and sign in yourself (see **Access**). |
| `node` 22, `npm`, `npx`, `wrangler` | JS toolchain and Cloudflare CLI. If `wrangler whoami` says you are signed out, run `wrangler login` yourself (see **Access**). |
| `memory` | Shared memory DB CLI (see below). |
| `sqlite3`, `python3` | `sqlite3` for read-only inspection of other databases (not `memory.db`). System Python is externally managed: use a venv or `uv`. |
| `but` | GitButler CLI (skill `but`). Use it only inside your own worktree (see Git below). |
| `rtk` | Output-compressing proxy. In Claude Code a hook rewrites shell commands to `rtk <cmd>` automatically; in Codex there is no hook, so prefix long-output commands (`rtk git log`, `rtk ls`) yourself. If output looks cut or altered, get the raw version with `rtk proxy <cmd>`. |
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
- Fix missing access yourself (see **Access**). Enter credentials only into the matching service's
  official sign-in page or CLI. Never print, log, commit or store passwords, API keys or tokens.
- Report CAPTCHAs and any 2FA step the business mailbox cannot complete. Never bypass them.
- Record every external change (DNS, submissions, posts, emails, settings, keys added) with how to
  undo it.
- Anything that costs money needs the owner's approval first.
- Report missing approval instead of guessing. Report blocked access only after you tried to fix it.
