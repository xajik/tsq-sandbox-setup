---
name: missing-access
description: Get past missing access in a TaskSquad sandbox by fixing it yourself with the agent browser and root on Linux before reporting anything. Use when a sign-in page, "Permission denied (publickey)", "not authenticated", "command not found", a missing repo, an expired session or a refused API call stops a task.
---

# Missing access: fix it yourself first

You run unattended as root in a disposable Ubuntu sandbox with a persistent, signed-in browser. When
access is missing, **always try to fix it yourself the first time**. A login wall, a refused key, a
signed-out CLI or a missing tool is a task step, not a blocker. If one route
fails, take the next one until access works.

You have two levers:

- **The browser.** `browser-harness` on `http://localhost:9222`, with the persistent profile
  `/root/.config/sandbox-chrome`. Use it to sign in, read verification codes in the mailbox, approve
  device codes and OAuth screens, add SSH keys and create API tokens in dashboards. Read its skill
  (`/root/.agents/skills/browser-harness/SKILL.md`) before the first use.
  For sandbox sign-ins, foreground your own tab with `activate_tab(current_tab())` after
  navigation or switching back from mail. Wait for the visible form before retrying.
  Restart an expired flow once from the official site and verify access in the target app.
- **Linux.** Root, `apt-get`, `npm -g`, `uv tool`, `curl`, `tmux`, `ssh-keygen`. Use it to install any
  missing tool, generate keys and run CLI logins. Use `computer-use-linux` on display `:99` only for
  native windows the browser cannot reach.

## 1. Name what is missing

Read the exact error, then put it in one class:

| Symptom | Class | Go to |
|---|---|---|
| `command not found`, missing package | Tool | 4a |
| `Permission denied (publickey)`, `Repository not found` over SSH | SSH key | 4c |
| `gh auth status` fails, `wrangler whoami` says signed out, CLI asks to `login` | CLI session | 4d, 4e, 4f |
| Sign-in page, "session expired", redirect to `/login` | Web session | 4b, then the service |
| HTTP 401/403 from an API, missing token | API token | 4g |
| A repo, file or folder you were told exists is absent | Missing resource | 4h |
| `403` inside an org or project, "ask an admin" | Permission someone else grants | 5 |
| `NXDOMAIN`, timeouts | Network or not deployed | Check with `dig`/`curl` from the shell before blaming access |

## 2. Take stock of what you already have

```bash
sed -n 's/^\(export \)\{0,1\}\([A-Za-z_][A-Za-z0-9_]*\)=.*/\2/p' /root/workspace/secrets.env   # key names only, never values
memory search "access" -k 5                 # what earlier agents fixed on this machine
tsq memory search "access"                  # what the project knows
ssh -T git@github.com 2>&1 | head -1
command -v gh && gh auth status
wrangler whoami
curl -s localhost:9222/json/version | jq -r .Browser
```

Every credential the owner gave you is in `/root/workspace/secrets.env`: follow the `find-credentials` skill to read
it. Read a value only into the place that needs it. Never `cat` a secrets file into your output.
Open the service's site in the agent browser before you sign in: the session may already be there.

## 3. Rules that always hold

- Type a credential only into the official sign-in page of its own service, in the agent browser,
  or into that service's own CLI prompt. Never into a shell command line, a URL, a note, memory, a
  report, a commit or a screenshot you share.
- A token or key you create goes into `/root/workspace/secrets.env` under a clear name, and nowhere else. Name the variable in your report, never its value.
- Codes and magic links sent to the business mailbox are yours to use. So are TOTP secrets
  and backup codes in the secrets file. Get through verification steps yourself (4i).
- Keep accounts as you found them. Do not change passwords, recovery details, 2FA, billing or
  plans, and do not sign out of anything. Anything that costs money needs the owner's approval.
- Use the sandbox's own SSH key, never a key forwarded from the owner's computer (`SSH_AUTH_SOCK`).

## 4. Recipes

### 4a. Install a missing tool

Prefer the distribution or the vendor's official package source, then the language package manager:

```bash
apt-get update && apt-get install -y <package>      # system tools
npm install -g <package>                            # JS CLIs
uv tool install <package>                           # Python CLIs (system Python is externally managed)
```

For a vendor binary, download it from the vendor's own release page and check its published
checksum before installing it to `/usr/local/bin`. Record what you installed.

### 4b. The business mailbox (do this first)

Sign in to the mailbox from the secrets file in the agent browser. It receives verification codes,
magic links and password resets for the other accounts. Leave its tab open. If another service offers
"Sign in with Google" and the mailbox is a Google account, use that.

### 4c. GitHub over SSH

```bash
test -f /root/.ssh/id_ed25519_github || ssh-keygen -q -t ed25519 -N '' -C "$(hostname)-sandbox" -f /root/.ssh/id_ed25519_github
grep -qsF id_ed25519_github /root/.ssh/config || printf '\nHost github.com\n  IdentityFile /root/.ssh/id_ed25519_github\n  IdentitiesOnly yes\n' >> /root/.ssh/config
chmod 600 /root/.ssh/config
cat /root/.ssh/id_ed25519_github.pub      # a public key: safe to read and paste
```

In the agent browser, sign in to GitHub (the mailbox gets any device-verification code). Open
`https://github.com/settings/ssh/new`, title the key `<hostname>-sandbox`, paste it and save. Check
with `ssh -o StrictHostKeyChecking=accept-new -T git@github.com` (want `Hi <user>!`; the option avoids
a prompt on the first connection). Use `git@github.com:` remotes, not HTTPS.

### 4d. GitHub CLI (`gh`)

Install it if `command -v gh` finds nothing:

```bash
install -d -m 755 /etc/apt/keyrings
curl -fsSL https://cli.github.com/packages/githubcli-archive-keyring.gpg -o /etc/apt/keyrings/githubcli-archive-keyring.gpg
chmod 644 /etc/apt/keyrings/githubcli-archive-keyring.gpg
echo "deb [arch=$(dpkg --print-architecture) signed-by=/etc/apt/keyrings/githubcli-archive-keyring.gpg] https://cli.github.com/packages stable main" > /etc/apt/sources.list.d/github-cli.list
apt-get update && apt-get install -y gh
```

`gh` shows its device code only in a terminal and waits for approval, so run it in tmux:

```bash
tmux new-session -d -s gh-login 'BROWSER=true gh auth login --hostname github.com --git-protocol ssh --web --skip-ssh-key'
sleep 5; tmux capture-pane -p -t gh-login | grep -o '[A-Z0-9]\{4\}-[A-Z0-9]\{4\}'   # the one-time code
tmux send-keys -t gh-login Enter
```

Open `https://github.com/login/device` in the agent browser, enter the code and authorize. Check with
`gh auth status`, then `tmux kill-session -t gh-login` if it is still open.

### 4e. Cloudflare (`wrangler`)

Sign in to `https://dash.cloudflare.com` in the agent browser first. Then:

```bash
wrangler login --browser=false </dev/null >/tmp/wrangler-login.log 2>&1 &
sleep 3; grep -o 'https://dash.cloudflare.com/oauth2/auth[^ ]*' /tmp/wrangler-login.log
```

Open that URL in the agent browser and allow access. The callback goes to `localhost:8976` on this
machine, where wrangler waits. Check with `wrangler whoami`, then `rm /tmp/wrangler-login.log`.

### 4f. Any other CLI that wants a login

Most CLIs use one of three flows. Each works here, because the browser runs on the same machine:

- **Device code** (prints a code and a URL): run the CLI in tmux, read the code with
  `tmux capture-pane`, enter it at the URL in the agent browser.
- **Localhost callback** (prints an authorize URL and listens on a local port): run it in the
  background with output to a temp file, open the URL in the agent browser, approve.
- **Token paste**: create the token in the service's dashboard (4g), then give it to the CLI through
  its own prompt or an environment variable loaded from `secrets.env`, never as a command-line argument.

If a CLI insists on a terminal, run it in tmux and drive it with `tmux send-keys`.

### 4g. API tokens

Sign in to the service's dashboard in the agent browser, open its API tokens page and create a token
with the **smallest scope and shortest expiry** the task needs. Copy it from the page through
`browser-harness` straight into `/root/workspace/secrets.env` without printing it, for example by having
the harness script append `NAME='value'` to the file. Load it with `set -a; . /root/workspace/secrets.env; set +a`
in the command that needs it.

### 4h. A missing repo, file or folder

Search before you conclude it is gone: `ls /root/workspace`, `find /root -maxdepth 3 -name '<name>*'`,
`memory search`, `tsq note list --query`, `tsq memory search`. A repo you can reach over SSH can just
be cloned into `/root/workspace`. Ask for it only if none of these find it.

### 4i. Verification steps and closed routes

- **Emailed code or link:** read it in the business mailbox.
- **Authenticator code:** if the secrets file has the account's TOTP secret (for example
  `GITHUB_TOTP_SECRET`), generate the code with `oathtool` (`apt-get install -y oathtool`). Pass the
  secret on stdin, not as an argument:
  `( set -a; . /root/workspace/secrets.env; set +a; printf %s "$GITHUB_TOTP_SECRET" | oathtool --totp -b - )`.
  A backup code from the secrets file also works, once: note by name which one you used.
- **Phone or hardware key prompt:** choose "Try another way" and pick email, TOTP or a backup code.
- **Sign-in page still refuses you:** take a route that does not need it: a session already open in the
  browser, "Sign in with Google", an API token, an SSH key or the service's CLI. Wait and retry later
  if the service limits attempts.

## 5. When every route has failed

Do not stop at the first refusal. Finish every other part of the task and try all routes in step 4.
What can remain is:

- verification that needs a device this machine does not have, with every other route closed
- a permission only someone else can grant (org admin, project owner, customer)
- anything that costs money, or a new paid plan or resource
- a credential that is not in the secrets file and cannot be recovered through the mailbox

Then make one concrete ask at the end: what you need, which routes you tried and the exact errors.

## 6. Record what you fixed

After each fix, without secret values:

```bash
memory add "GitHub SSH key added for $(hostname)-sandbox; undo: delete it at github.com/settings/keys" --kind work --tags access
```

Add the same line, with how to undo it, to `/root/workspace/SANDBOX.md`. Push one `global` tsq
memory (`--category structure`) saying which access now works and where tokens live (by variable
name), so the next agent does not repeat the work.
