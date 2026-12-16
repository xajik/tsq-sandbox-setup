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
| `scripts/tsq-kr` | `/usr/local/bin/tsq-kr` | Runs tsq inside a private D-Bus session with an unlocked gnome-keyring (tsq stores credentials in the keyring) |
| `scripts/tsq-autoupdate` | `/usr/local/bin/tsq-autoupdate` | Hourly updater: latest GitHub release, sha256 check, waits for idle agents, restarts, rolls back on failure |
| `scripts/sandbox-browser` | `/usr/local/bin/sandbox-browser` | Persistent Chromium on CDP `:9222`, viewable over noVNC `:6080` |
| `scripts/memory` | `/usr/local/bin/memory` | Shared agent memory CLI (SQLite + sqlite-vec, OMLX embeddings) |
| `systemd/sandbox-browser.service` | `/etc/systemd/system/` | Starts the browser at boot |
| `systemd/tsq.service` | `/etc/systemd/system/` | The daemon |
| `systemd/tsq-autoupdate.{service,timer}` | `/etc/systemd/system/` | Auto-update |
| `templates/config.toml.example` | `/root/.tasksquad/config.toml` | Daemon agents (ids + tokens) |
| `templates/AGENTS.md` | `/root/workspace/AGENTS.md` | Common machine guide for every agent |

Placeholders: `<machine>` machine name, `<host-folder>` owner's folder mounted as `/root/workspace`,
`<owner>/<repo>` project repo. Run every step as root inside the machine unless marked **host** or
**owner**.

## Rules while setting up

- Never print, commit or paste tokens, passwords or `.env` values. Files holding them are mode 600.
- Steps marked **owner** need a human (interactive logins, 2FA, CAPTCHAs): stop and ask.
- Keep a change record (what, where, how to undo) in `/root/workspace/SANDBOX.md`, and in `memory`
  once step 8 is done.
- Idempotent: re-running a step is safe. Scripts and units are overwritten; files you filled in
  (`config.toml`, `AGENTS.md`, SSH key) are kept.

## 1. Create the machine (**host**)

Any Ubuntu 24.04+ machine with systemd works (VM, LXC, cloud). With OrbStack on macOS:

```bash
orb create --isolated --mount <host-folder>:/root/workspace ubuntu <machine>
orb -m <machine> -u root bash        # shell inside it
```

`--isolated` keeps the machine away from the rest of the host; only `<host-folder>` is shared.

## 2. System packages

```bash
export DEBIAN_FRONTEND=noninteractive
apt-get update
apt-get install -y git openssh-client curl jq unzip tmux sudo build-essential \
  sqlite3 python3 python3-venv python3-pip nodejs npm \
  dbus-user-session gnome-keyring libsecret-tools \
  xvfb openbox x11vnc novnc websockify xterm x11-utils xdotool xclip scrot \
  fonts-liberation fonts-noto-color-emoji fonts-ipafont-gothic fonts-wqy-zenhei fonts-freefont-ttf
node --version   # must be v22+; if older, install Node 22 from NodeSource instead of the distro package
```

## 3. Agent CLIs and the browser runtime

```bash
npm install -g @anthropic-ai/claude-code @openai/codex playwright skills wrangler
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

### Global skills (shared by Claude and Codex)

```bash
npx skills add browser-use/browser-harness -g -y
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
# rtk: PreToolUse hooks + RTK.md for both agents
rtk init -g --agent claude --auto-patch
rtk init -g --codex
```

**Owner:** start `codex` once more and approve the rtk hook if it asks (or through `/hooks`). Codex can
skip hooks that were never trusted, and unattended runs cannot answer the prompt.

## 5. GitHub access and the workspace

```bash
[ -e /root/.ssh/id_ed25519_github ] || ssh-keygen -t ed25519 -N '' -C "<machine>-sandbox" -f /root/.ssh/id_ed25519_github
grep -qsF id_ed25519_github /root/.ssh/config || cat >> /root/.ssh/config <<'EOF'
Host github.com
  IdentityFile /root/.ssh/id_ed25519_github
  IdentitiesOnly yes
EOF
chmod 600 /root/.ssh/config
cat /root/.ssh/id_ed25519_github.pub   # owner: add as a GitHub SSH key (or a repo deploy key with write)
ssh -T git@github.com                  # expect "Hi <user>!"

cd /root/workspace
[ -d <repo> ] || git clone git@github.com:<owner>/<repo>.git
mkdir -p /root/worktrees               # git worktrees for agents (see AGENTS.md)
```

Secrets: the owner puts them in `/root/workspace/.env` (`chmod 600`). Copy to the repo only if its
tooling needs it (`cp .env <repo>/.env`, must be git-ignored).

Common agent guide:

```bash
[ -e /root/workspace/AGENTS.md ] || cp "$SKILL_DIR/templates/AGENTS.md" /root/workspace/AGENTS.md
ln -sfn AGENTS.md /root/workspace/CLAUDE.md     # Claude reads CLAUDE.md, Codex reads AGENTS.md
```

An existing `AGENTS.md` is kept; `diff` it against the template to pick up template changes.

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
`http://<machine>.orb.local:6080/vnc.html`. On other machines, tunnel first with
`ssh -L 6080:localhost:6080 root@<host>` and open `http://localhost:6080/vnc.html`. Sign
in to the accounts the agents may use. The profile `/root/.config/sandbox-chrome` keeps the sessions.
Agents attach with `BU_CDP_URL=http://localhost:9222 browser-harness`. Agents must never type
passwords; they report login walls instead.

Check: `curl -s localhost:9222/json/version | jq -r .Browser`.

## 7. Cheap local LLM via OMLX (optional)

If the owner runs an OpenAI-compatible OMLX server on the host (port 8000), give the machine a stable
name for it:

```bash
ip=$(getent ahosts host.orb.internal | awk 'NR==1{print $1}')   # OrbStack host address
grep -q ' omlx$' /etc/hosts || echo "$ip omlx" >> /etc/hosts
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
grep -l 'rtk hook' /root/.claude/settings.json /root/.codex/hooks.json     # expect both files
curl -s localhost:9222/json/version | jq -r .Browser
systemctl is-enabled sandbox-browser; stat -c '%a %n' /root/.config/sandbox-vnc.pass     # enabled, 600
ss -ltn | grep -E ':(5900|6080|9222) '  # 5900 and 9222 on localhost only; 6080 too, except on OrbStack
loginctl show-user root -p Linger; ls -d /run/user/0      # Linger=yes
memory info
ssh -T git@github.com 2>&1 | head -1
ls -l /root/workspace/AGENTS.md /root/workspace/CLAUDE.md; stat -c '%a %n' /root/workspace/.env /root/.tasksquad/config.toml
```

Reboot the machine once and repeat these checks: the browser and the daemon must come back by themselves.
Then assign a trivial task to each agent in the TaskSquad dashboard and confirm it completes.

## 12. Undo

- Agents: delete them in the TaskSquad dashboard; `systemctl disable --now tsq tsq-autoupdate.timer sandbox-browser`;
  `loginctl disable-linger root`.
- Files: `/usr/local/bin/{tsq,tsq.prev,tsq-kr,tsq-autoupdate,sandbox-browser,memory}`,
  `/etc/systemd/system/{tsq*,sandbox-browser.service}`, `/etc/default/sandbox-browser`,
  `/root/.config/sandbox-vnc.pass`, `/opt/agent-memory`, `/var/lib/agent-memory`, `/root/.tasksquad`.
- rtk: `rtk init -g --uninstall; rtk init -g --codex --uninstall`, then delete `rtk` from
  `/root/.local/bin` and `/usr/local/bin`.
- GitButler: delete `but` from the same two folders, `/root/.agents/skills/but` and `/root/.claude/skills/but`.
- GitHub: remove the machine's SSH/deploy key. Browser: sign out of the profile's accounts from the owner's side.
- Whole machine: `orb delete <machine>` (**host**).
