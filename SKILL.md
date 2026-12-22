---
name: tsq-sandbox-setup
description: Set up a disposable Linux sandbox that runs the TaskSquad (tsq) daemon with Claude Code and Codex agents. Covers machine creation, all dependencies, the persistent agent browser, the shared memory DB, the tsq systemd daemon, its hourly auto-update, and the common AGENTS.md. Use when building, rebuilding, repairing or auditing a tsq sandbox machine.
---

# TaskSquad sandbox setup

Builds an Ubuntu machine where the `tsq` daemon runs Claude Code and Codex agents unattended as root,
in a workspace folder shared with the owner's host. Works with Claude Code and Codex: both read this
file as a skill; every step is plain shell.

Files in this skill (paths relative to the folder that holds this `SKILL.md`, called `$SKILL_DIR`):

| File | Installed to | Purpose |
|---|---|---|
| `scripts/create-machine` | runs on the **host** | Creates the machine on the platform the owner picks: OrbStack, Lima or an existing one |
| `templates/lima.yaml` | used by `create-machine` | Lima machine definition |
| `scripts/tsq-kr` | `/usr/local/bin/tsq-kr` | Runs tsq inside a private D-Bus session with an unlocked gnome-keyring (tsq stores credentials in the keyring) |
| `scripts/tsq-autoupdate` | `/usr/local/bin/tsq-autoupdate` | Hourly updater: latest GitHub release, sha256 check, waits for idle agents, restarts, rolls back on failure |
| `scripts/sandbox-browser` | `/usr/local/bin/sandbox-browser` | Persistent Chromium on CDP `:9222`, viewable over noVNC `:6080` |
| `scripts/memory` | `/usr/local/bin/memory` | Shared agent memory CLI (SQLite + sqlite-vec, OMLX embeddings) |
| `scripts/droidsim` | `/usr/local/bin/droidsim` | Optional: lightweight Android device for agents (x86_64 only) |
| `systemd/sandbox-browser.service` | `/etc/systemd/system/` | Starts the browser at boot |
| `systemd/tsq.service` | `/etc/systemd/system/` | The daemon |
| `systemd/tsq-autoupdate.{service,timer}` | `/etc/systemd/system/` | Auto-update |
| `templates/config.toml.example` | `/root/.tasksquad/config.toml` | Daemon agents (ids + tokens) |
| `templates/AGENTS.md` | `/root/workspace/AGENTS.md` | Common machine guide for every agent |
| `skills/find-credentials/SKILL.md` | `/root/.agents/skills/find-credentials` | Where agents find every login and token: `/root/workspace/secrets.env` |
| `skills/missing-access/SKILL.md` | `/root/.agents/skills/missing-access` | How agents fix missing logins, keys, CLIs and tokens themselves with the browser and Linux |

Placeholders: `<machine>` machine name, `<host-folder>` owner's folder mounted as `/root/workspace`,
`<owner>/<repo>` project repo. Run every step as root inside the machine unless marked **host** or
**owner**.

## Rules while setting up

- Never print, commit or paste tokens, passwords or `.env` values. Files holding them are mode 600.
- Steps marked **owner** need a human (provider logins for Claude/Codex, 2FA on a phone, CAPTCHAs):
  stop and ask. GitHub, Cloudflare and other web accounts are not owner steps: once the owner puts
  the account logins in the secrets file (step 5), the agents sign in and add their own keys, as
  `AGENTS.md` **Access** describes.
- Keep a change record (what, where, how to undo) in `/root/workspace/SANDBOX.md`, and in `memory`
  once step 8 is done.
- Idempotent: re-running a step is safe. Scripts and units are overwritten; files you filled in
  (`config.toml`, `AGENTS.md`, SSH key) are kept.

## 1. Create the machine (**host**)

**Owner:** choose where the sandbox runs. Agents: ask, do not pick for the owner.

| Platform | When | Root shell | Viewer (step 6) |
|---|---|---|---|
| `orbstack` (default) | macOS | `orb -m <machine> -u root bash` | `http://<machine>.orb.local:6080/vnc.html` |
| `lima` | macOS or Linux, open source | `limactl shell --workdir / <machine> sudo -i` | `http://localhost:6080/vnc.html` |
| `existing` | any Ubuntu 24.04+ with systemd (VM, LXC, cloud) | your own, e.g. `ssh root@<host>` | SSH tunnel, see step 6 |

```bash
"$SKILL_DIR/scripts/create-machine" <machine> <host-folder>             # shows a menu
"$SKILL_DIR/scripts/create-machine" orbstack <machine> <host-folder>    # no menu (agents, scripts)
```

On OrbStack and Lima only `<host-folder>` is shared with the machine, as `/root/workspace`. The Lima
machine gets 8 GiB of memory (change it in `templates/lima.yaml`). Lima does not start
machines at login unless you run `limactl autostart enable <machine>`. To replace a Lima sandbox with an
OrbStack one, follow "Move from Lima to OrbStack" at the end.

For Android app work, decide the CPU type now: droidsim (step 3) needs x86_64, and machines on Apple
Silicon are ARM by default. `SANDBOX_ARCH=amd64` in front of `create-machine orbstack ...` creates an
x86_64 machine, which is emulated and therefore slower.

## 2. System packages

```bash
export DEBIAN_FRONTEND=noninteractive
apt-get update
apt-get install -y git openssh-client curl jq unzip tmux sudo build-essential \
  sqlite3 python3 python3-venv python3-pip nodejs npm \
  dbus-user-session gnome-keyring libsecret-tools \
  xvfb openbox x11vnc novnc websockify xterm x11-utils wmctrl at-spi2-core xdotool xclip scrot \
  fonts-liberation fonts-noto-color-emoji fonts-ipafont-gothic fonts-wqy-zenhei fonts-freefont-ttf
node --version   # must be v22+; if older, install Node 22 from NodeSource instead of the distro package
```

## 3. Agent CLIs and the browser runtime

```bash
npm install -g @anthropic-ai/claude-code @openai/codex playwright skills wrangler @avifen/computer-use-linux
# Chromium for agents (Playwright build) in a shared path
PLAYWRIGHT_BROWSERS_PATH=/opt/pw npx playwright install --with-deps chromium
ln -sf "$(ls -d /opt/pw/chromium-*/chrome-linux*/chrome | head -1)" /usr/local/bin/chromium

# uv + browser tools (installed into /root/.local/bin)
curl -LsSf https://astral.sh/uv/install.sh | sh
export PATH=/root/.local/bin:$PATH
uv tool install browser-harness
uv tool install browser-use
ln -sf /root/.local/bin/{uv,browser-harness,browser-use} /usr/local/bin/

# GitButler CLI (`but`) and rtk (token-saving output proxy); both install into /root/.local/bin
export GITBUTLER_NONINTERACTIVE=1      # no prompts, even when run from a terminal
curl -fsSL https://gitbutler.com/install.sh | sh
curl -fsSL https://raw.githubusercontent.com/rtk-ai/rtk/refs/heads/master/install.sh | sh
ln -sf /root/.local/bin/{but,rtk} /usr/local/bin/
but --version && rtk --version
but config metrics disable             # GitButler usage metrics; rtk telemetry is off by default
```

Both installers verify their download (GitButler: signature, rtk: sha256) and install the latest
release; re-run them to update. To pin a version, set `GITBUTLER_VERSION=X.Y.Z` or `RTK_VERSION=vX.Y.Z`
for the `sh` side of the pipe. The rtk hooks are added in step 4.

### Android: droidsim (optional)

droidsim is the `apksim` tool of Google's Android CLI. It runs an APK as a normal process on the real
Android framework, with no emulator, VM or KVM. The
[droidsim guide](https://gist.github.com/tajchert/ccc05e87d94c3ab19b3e986afd504d0a) reports about 0.5 GB
of memory and about 1 s to start, against 4 GB and 10 s for an emulator. Install it only for Android
projects, and only on **x86_64**: apksim does not support Linux on ARM.

```bash
if [ "$(uname -m)" = x86_64 ]; then
  apt-get install -y adb
  curl -fsSL https://dl.google.com/android/cli/latest/linux_x86_64/install.sh | bash
  ln -sf /root/.local/bin/android /usr/local/bin/android
  ANDROID_CLI_APKSIM=1 android --no-metrics update      # apksim pack: ~280 MB download, ~600 MB on disk
  install -m 755 "$SKILL_DIR/scripts/droidsim" /usr/local/bin/droidsim
  droidsim run version
else
  echo "droidsim skipped: needs x86_64, this is $(uname -m)"
fi
```

Then test it with any debug APK: `droidsim check app.apk`. The guide's author measured it on a Mac, not
on Linux, and it has no official documentation, so treat it as experimental. APKs with native code need
x86_64 libraries. Building apps also needs the project's own JDK and Android SDK.

### Global skills (shared by Claude and Codex)

```bash
npx skills add browser-use/browser-harness -g -y
npx skills add agent-sh/computer-use-linux --skill computer-use-linux -g -y
npx skills add xajik/tsq-sandbox-setup --full-depth --skill find-credentials --skill missing-access -g -y   # credentials and access
npx skills add cloudflare/skills -g -y          # only if the project uses Cloudflare
but skill install --global --path '~/.agents/skills/but'   # without it, every `but` call nags agents to install it
# skills land in /root/.agents/skills; make them visible to Claude Code too:
mkdir -p /root/.claude/skills
for d in /root/.agents/skills/*/; do ln -sfn "../../.agents/skills/$(basename "$d")" /root/.claude/skills/; done
```

Re-run the symlink loop after adding skills. The tsq daemon syncs its own team skills on start.

## 4. Log in and configure Claude Code and Codex (**owner**)

```bash
claude          # complete the login, then /exit
codex login     # complete the login
```

Non-interactive settings for unattended runs:

```bash
# Claude: skip the bypass-permissions warning (merged, so existing settings survive a re-run)
mkdir -p /root/.claude /root/.codex
f=/root/.claude/settings.json; [ -s "$f" ] || echo '{}' > "$f"
jq '.skipDangerousModePermissionPrompt = true' "$f" > "$f.tmp" && mv "$f.tmp" "$f"
# Codex: trust the workspace (once: a duplicate table makes config.toml invalid)
grep -qsF '[projects."/root/workspace"]' /root/.codex/config.toml ||
  printf '\n[projects."/root/workspace"]\ntrust_level = "trusted"\n' >> /root/.codex/config.toml
# rtk: PreToolUse hook + RTK.md for Claude Code only
rtk init -g --agent claude --auto-patch
# Codex gets no rtk hook: it asks a person to trust every new hook before its first prompt, which
# stalls an unattended task. Remove one left by an older version of this skill.
if grep -qs 'rtk hook codex' /root/.codex/hooks.json; then rtk init -g --codex --uninstall; fi
```

Codex runs `rtk <cmd>` itself when it wants compressed output; `AGENTS.md` tells it how. Do not
answer a hook-trust prompt with `--dangerously-bypass-hook-trust`: that would also run any hook a
task writes into the workspace.

## 5. GitHub access and the workspace

```bash
[ -e /root/.ssh/id_ed25519_github ] || ssh-keygen -t ed25519 -N '' -C "<machine>-sandbox" -f /root/.ssh/id_ed25519_github
grep -qsF id_ed25519_github /root/.ssh/config || cat >> /root/.ssh/config <<'EOF'
Host github.com
  IdentityFile /root/.ssh/id_ed25519_github
  IdentitiesOnly yes
EOF
chmod 600 /root/.ssh/config
ssh -T git@github.com                  # "Hi <user>!" once the key is on GitHub
mkdir -p /root/worktrees               # git worktrees for agents (see AGENTS.md)
```

The machine uses its own key and never the host's forwarded SSH agent: `IdentitiesOnly yes` keeps ssh
from offering forwarded keys. You do not have to register the key or clone the repo here. On its
first task an agent signs in to GitHub, adds `id_ed25519_github.pub` at
`https://github.com/settings/ssh/new`, installs `gh` if needed and clones `<owner>/<repo>` into
`/root/workspace/<repo>` (`AGENTS.md` **Access**). If you would rather do it now, or use a repo
deploy key with write access, add the key yourself and run
`cd /root/workspace && git clone git@github.com:<owner>/<repo>.git`.

Secrets: the owner puts every credential the agents may use in `/root/workspace/secrets.env`: one `KEY='value'`
per line, mode 600, and git-ignored through `/secrets.env` in the workspace's `.gitignore`. The
TaskSquad app writes both when you enter secrets while creating a sandbox, or later under
**Secrets → Edit…**. By hand:

```bash
cd /root/workspace
(umask 077; touch secrets.env) && chmod 600 secrets.env
grep -qsxF /secrets.env .gitignore || printf '# TaskSquad sandbox secrets\n/secrets.env\n' >> .gitignore
```

Besides API keys, add the logins the agents may use, at least the business mailbox: it receives the verification codes
for every other account. Use plain names such as `MAIL_ADDRESS`/`MAIL_PASSWORD` and
`GITHUB_USERNAME`/`GITHUB_PASSWORD`. Prefer accounts whose 2FA codes go to that mailbox: agents
cannot complete phone, authenticator-app or hardware-key 2FA, nor CAPTCHAs. A project whose tooling
reads a `.env` gets its own git-ignored `<repo>/.env` with only the values that tooling needs.

Common agent guide:

```bash
[ -e /root/workspace/AGENTS.md ] || cp "$SKILL_DIR/templates/AGENTS.md" /root/workspace/AGENTS.md
# Reapply after browser skill updates, including on existing sandbox machines.
python3 "$SKILL_DIR/scripts/install-browser-guidance.py"
ln -sfn AGENTS.md /root/workspace/CLAUDE.md     # Claude reads CLAUDE.md, Codex reads AGENTS.md
```

An existing `AGENTS.md` is kept; `diff` it against the template to pick up template changes.
Merge the **TaskSquad agent API** section into existing guides outside any
`<!-- BEGIN TASKSQUAD … -->` and `<!-- END TASKSQUAD -->` markers. The daemon maintains
the text between those markers in the agent's work directory.

Then replace every `<...>` placeholder in it and add project-specific sections (accounts, approved
infrastructure, email rules). Keep the business role and goal in `<repo>/AGENTS.md`, not here.

## 6. Persistent agent browser

```bash
install -m 755 "$SKILL_DIR/scripts/sandbox-browser" /usr/local/bin/sandbox-browser
install -m 644 "$SKILL_DIR/systemd/sandbox-browser.service" /etc/systemd/system/
# OrbStack only: let the host open the viewer at <machine>.orb.local. Never do this on cloud or LAN machines.
uname -r | grep -qi orbstack && echo 'SANDBOX_VNC_BIND=0.0.0.0' > /etc/default/sandbox-browser
systemctl daemon-reload
systemctl enable sandbox-browser
pkill x11vnc; pkill websockify; sleep 2   # drop viewers started by an older, passwordless version
systemctl restart sandbox-browser
```

The viewer controls signed-in accounts, so it asks for a password and listens on localhost by default.
The password is generated on first start in `/root/.config/sandbox-vnc.pass` (mode 600). VNC passwords
are at most 8 characters and the connection is not encrypted: never expose port 6080 to the internet.

**Owner:** read the password yourself with `cat /root/.config/sandbox-vnc.pass`, then open
`http://<machine>.orb.local:6080/vnc.html` (OrbStack) or `http://localhost:6080/vnc.html` (Lima forwards
the port to the host's localhost by itself). On other machines, tunnel first with
`ssh -L 6080:localhost:6080 root@<host>` and open `http://localhost:6080/vnc.html`. Signing in
here is optional: agents sign in themselves with the secrets-file logins. Do it here for an account
that needs a phone, an authenticator app or a CAPTCHA. The profile `/root/.config/sandbox-chrome`
keeps the sessions. Agents attach with `BU_CDP_URL=http://localhost:9222 browser-harness`. They type
credentials only into the matching service's own sign-in page and report CAPTCHAs and 2FA they
cannot complete.

For sandbox sign-ins, agents must activate their own tab with `activate_tab(current_tab())`
and wait for a visible field. Background Chromium tabs can pause mid-transition. The installer
above applies the sign-in section of `templates/AGENTS.md` to installed browser skills and the
existing workspace guide without replacing project instructions.

Check: `curl -s localhost:9222/json/version | jq -r .Browser`.

### Linux desktop control (default)

Register [computer-use-linux](https://github.com/agent-sh/computer-use-linux) for both agents
inside the machine. Each client launches its own stdio server on the existing Openbox display.
No extra listener or desktop is needed. Keep existing registrations on re-runs.

```bash
claude mcp get computer-use-linux >/dev/null 2>&1 ||
  claude mcp add --scope user computer-use-linux -- env DISPLAY=:99 XDG_SESSION_TYPE=x11 computer-use-linux mcp
codex mcp get computer-use-linux >/dev/null 2>&1 ||
  codex mcp add computer-use-linux -- env DISPLAY=:99 XDG_SESSION_TYPE=x11 computer-use-linux mcp
```

If the window list is empty, check `systemctl status sandbox-browser` and
`DISPLAY=:99 wmctrl -l`. Accessibility trees depend on the app and session bus. Verify
window targeting and screenshots separately if AT-SPI is unavailable.

## 7. Cheap local LLM via OMLX (optional)

If the owner runs an OpenAI-compatible OMLX server on the host (port 8000), give the machine a stable
name for it:

```bash
# host address: host.orb.internal on OrbStack, host.lima.internal on Lima
ip=$(for h in host.orb.internal host.lima.internal; do getent ahosts $h; done | awk 'NR==1{print $1}')
[ -n "$ip" ] || echo "host address not found: set ip=<address of the OMLX server> by hand"
[ -z "$ip" ] || grep -q ' omlx$' /etc/hosts || echo "$ip omlx" >> /etc/hosts
grep -q '^OMLX_URL=' /etc/environment || echo 'OMLX_URL=http://omlx:8000/v1' >> /etc/environment
curl -s http://omlx:8000/v1/models | jq -r '.data[].id'
```

The memory DB (step 8) needs the embedding model `embeddinggemma-2-bf16` from this server. Without OMLX,
`memory` still stores notes; run `memory reindex` once embeddings are available.

## 8. Shared memory database

```bash
groupadd -f agentmem
python3 -m venv /opt/agent-memory/venv
/opt/agent-memory/venv/bin/pip install -q sqlite-vec
install -m 755 "$SKILL_DIR/scripts/memory" /usr/local/bin/memory
install -d -m 2775 -g agentmem /var/lib/agent-memory
memory info
memory add "sandbox <machine> set up with tsq-sandbox-setup" --kind work --tags setup
```

The DB is `/var/lib/agent-memory/memory.db`, group-writable so every agent (and any non-root user
added to `agentmem`) can use it. Agents touch it only through the `memory` CLI.

## 9. tsq daemon

Install the binary from the latest release (checksum-verified):

```bash
REPO=xajik/tasksquad
case "$(uname -m)" in aarch64|arm64) A=arm64 ;; x86_64) A=x86_64 ;; esac
TAG=$(curl -fsS https://api.github.com/repos/$REPO/releases/latest | jq -r .tag_name)
tmp=$(mktemp -d) && cd "$tmp"
curl -fsSLO "https://github.com/$REPO/releases/download/$TAG/tsq_Linux_$A.tar.gz"
curl -fsSLO "https://github.com/$REPO/releases/download/$TAG/checksums.txt"
grep " tsq_Linux_$A.tar.gz\$" checksums.txt | sha256sum -c -
tar -xzf "tsq_Linux_$A.tar.gz" tsq && install -m 755 tsq /usr/local/bin/tsq
cd / && rm -rf "$tmp" && tsq --version
install -m 755 "$SKILL_DIR/scripts/tsq-kr" /usr/local/bin/tsq-kr
```

`tsq-kr` gives tsq an unlocked gnome-keyring inside a private D-Bus session; the keyring password in
it is a fixed sandbox-only value, not a secret.

Agents and config (**owner** creates the agents in the TaskSquad dashboard and supplies id + token):

```bash
mkdir -p /root/.tasksquad && chmod 700 /root/.tasksquad
[ -e /root/.tasksquad/config.toml ] || cp "$SKILL_DIR/templates/config.toml.example" /root/.tasksquad/config.toml
chmod 600 /root/.tasksquad/config.toml
# fill in <...-agent-id> and <...-agent-token>; never print the file afterwards
/usr/local/bin/tsq-kr /usr/local/bin/tsq login     # owner: account login, if the daemon asks for it
```

Service:

```bash
install -m 644 "$SKILL_DIR/systemd/tsq.service" /etc/systemd/system/tsq.service
loginctl enable-linger root            # keeps /run/user/0 at boot and after root logs out
systemctl daemon-reload
systemctl enable --now tsq
systemctl is-active tsq && journalctl -u tsq -n 30 --no-pager
```

The unit runs as root in `/root/workspace` with `IS_SANDBOX=1` (lets Claude run with
`--dangerously-skip-permissions` as root) and restarts on failure. Each task runs in a tmux session
named `tsq-<id>`; watch one with `tmux attach -t tsq-<id>`.

### Verify the TaskSquad agent API

After the daemon is running, check the [agent commands](https://github.com/xajik/tasksquad/blob/main/packages/portal/src/docs/api/daemon-cli.md#agent-commands-inside-a-task-session)
from a daemon-started task in `/root/workspace`. These checks create no project data.

```bash
tsq note list --limit 1
tsq memory search "sandbox setup"
tsq skill list
```

The daemon supplies `TSQ_AGENT_TOKEN` for the task. Never copy it into the shell, service
configuration or logs. If the CLI reports a missing session, check how the task was launched.
Use the examples in `templates/AGENTS.md` for project documents (`tsq note create`), durable
facts (`tsq memory push` with local or global scope) and reusable procedures (`tsq skill push`).
Keep the machine's SQLite `memory` CLI and global provider skills configured separately.

## 10. Daemon auto-update

```bash
install -m 755 "$SKILL_DIR/scripts/tsq-autoupdate" /usr/local/bin/tsq-autoupdate
install -m 644 "$SKILL_DIR/systemd/tsq-autoupdate.service" "$SKILL_DIR/systemd/tsq-autoupdate.timer" /etc/systemd/system/
systemctl daemon-reload
systemctl enable --now tsq-autoupdate.timer
systemctl start tsq-autoupdate.service && tail -3 /var/log/tsq-autoupdate.log
```

Behaviour: 2 min after boot, then hourly, it compares `tsq --version` with the latest GitHub release.
On a newer version it downloads the Linux asset, verifies its sha256 against `checksums.txt` and the
reported version, waits up to 20 min (`IDLE_WAIT`) for no `tsq-*` tmux session so running tasks are not
killed, swaps the binary (keeping `tsq.prev`), restarts `tsq`, and rolls back if the service does not
come up. Log: `/var/log/tsq-autoupdate.log`. Override the release repo with `TSQ_REPO`.

## 11. Verify

```bash
tsq --version; systemctl is-active tsq; systemctl list-timers tsq-autoupdate.timer --no-pager
claude --version; codex --version; node --version; wrangler --version
but --version; rtk --version; but config metrics; ls /root/.claude/skills/but/SKILL.md
grep -l 'rtk hook' /root/.claude/settings.json                 # expect the file
! grep -qs 'rtk hook' /root/.codex/hooks.json                  # expect no Codex hook (trust stalls tasks)
curl -s localhost:9222/json/version | jq -r .Browser
claude mcp get computer-use-linux && codex mcp get computer-use-linux
DISPLAY=:99 XDG_SESSION_TYPE=x11 computer-use-linux doctor | jq .readiness
DISPLAY=:99 XDG_SESSION_TYPE=x11 computer-use-linux windows   # expect Chromium
command -v droidsim && droidsim run version       # only if droidsim was installed
systemctl is-enabled sandbox-browser; stat -c '%a %n' /root/.config/sandbox-vnc.pass     # enabled, 600
ss -ltn | grep -E ':(5900|6080|9222) '  # 5900 and 9222 on localhost only; 6080 too, except on OrbStack
loginctl show-user root -p Linger; ls -d /run/user/0      # Linger=yes
memory info
ssh -T git@github.com 2>&1 | head -1   # "Permission denied" is fine before the first task: the agent adds its key
ls -l /root/workspace/AGENTS.md /root/workspace/CLAUDE.md; stat -c '%a %n' /root/workspace/secrets.env /root/.tasksquad/config.toml
```

Reboot the machine once and repeat these checks: the browser and the daemon must come back by themselves.
Then ask each agent in TaskSquad to use the computer-use-linux MCP tool `list_windows` and
confirm it finds Chromium without changing focus.

## 12. Undo

- Agents: delete them in the TaskSquad dashboard; `systemctl disable --now tsq tsq-autoupdate.timer sandbox-browser`;
  `loginctl disable-linger root`.
- Files: `/usr/local/bin/{tsq,tsq.prev,tsq-kr,tsq-autoupdate,sandbox-browser,memory}`,
  `/etc/systemd/system/{tsq*,sandbox-browser.service}`, `/etc/default/sandbox-browser`,
  `/root/.config/sandbox-vnc.pass`, `/opt/agent-memory`, `/var/lib/agent-memory`, `/root/.tasksquad`.
- rtk: `rtk init -g --uninstall; rtk init -g --codex --uninstall`, then delete `rtk` from
  `/root/.local/bin` and `/usr/local/bin`.
- droidsim: delete `/usr/local/bin/{droidsim,android}`, `/root/.local/bin/android`, `/root/.android/cli`
  and `/root/.apksim`.
- Desktop control: run `claude mcp remove --scope user computer-use-linux`,
  `codex mcp remove computer-use-linux` and `npm uninstall -g @avifen/computer-use-linux`.
  Remove the `computer-use-linux` skill from `/root/.claude/skills` and `/root/.agents/skills`.
- GitButler: delete `but` from the same two folders, `/root/.agents/skills/but` and `/root/.claude/skills/but`.
- GitHub: remove the machine's SSH/deploy key and revoke the `gh` OAuth app. Cloudflare: revoke wrangler's OAuth access. Browser: sign out of the profile's accounts from the owner's side. Rotate any password that was in the secrets file.
- Whole machine (**host**): `orb delete <machine>` or `limactl delete --force <machine>`.

## Move from Lima to OrbStack

`<old>` is the Lima machine, `<new>` the OrbStack one. Both use the same `<host-folder>`, so the project
repo, `secrets.env` and `AGENTS.md` need no copying. Everything else under `/root` lives inside the old machine.

1. In `<old>`, push or merge the work in `/root/worktrees`: worktrees are **not** moved. Check each one
   with `git status` and `git log --branches --not --remotes`.
2. In `<old>`, once agents are idle: `systemctl disable --now tsq tsq-autoupdate.timer`. Two daemons must
   never run with the same agent tokens.
3. **Host:** `"$SKILL_DIR/scripts/create-machine" orbstack <new> <host-folder>`.
4. **Host:** copy the memory DB, agent config and GitHub key through a pipe, so no secrets land on the
   host's disk:

   ```bash
   set -o pipefail
   limactl shell --workdir / <old> sudo tar -C / -czf - var/lib/agent-memory \
     root/.tasksquad/config.toml root/.ssh/id_ed25519_github root/.ssh/id_ed25519_github.pub |
     orb -m <new> -u root tar -C / -xzpf -
   ```
5. In `<new>`, run steps 2 to 11; they keep the copied files. After step 8, run
   `chgrp -R agentmem /var/lib/agent-memory`. In the repo, run `git worktree prune`.
6. **Owner:** log in again to Claude, Codex, tsq and the browser accounts. Logins are not copied.
7. When step 11 passes on `<new>`, and only with the owner's approval, delete the old machine:
   `limactl delete --force <old>` (**host**). Until then, rolling back is stopping `tsq` in `<new>` and
   running `systemctl enable --now tsq tsq-autoupdate.timer` in `<old>`.
