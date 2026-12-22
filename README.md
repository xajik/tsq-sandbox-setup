# tsq-sandbox-setup

Agent skill (Claude Code and Codex) that builds a disposable Linux sandbox where
[TaskSquad](https://tasksquad.ai) agents work unattended. The `tsq` daemon runs in the sandbox as a
service, and starts Claude Code or Codex for each task you assign in the TaskSquad dashboard.

## Installation

You need a TaskSquad account, Claude and/or Codex logins, a GitHub repo, and somewhere to run the
sandbox: [OrbStack](https://orbstack.dev) (default), [Lima](https://lima-vm.io), or an Ubuntu 24.04+
machine you already have.

1. Install the skill globally for both agents:

   ```bash
   npx skills add xajik/tsq-sandbox-setup -g
   ```
2. Ask Claude Code or Codex to "set up a tsq sandbox", or follow [SKILL.md](SKILL.md) by hand.
3. The agent stops when it needs you: to choose the platform, log in to Claude and Codex, supply the
   agent ids and tokens, and put the account logins (at least the business mailbox) in
   `/root/workspace/secrets.env` (the TaskSquad app writes it and git-ignores it). Sandbox agents use those logins to sign in to GitHub, Cloudflare and other
   accounts themselves, add the machine's SSH key and install missing CLIs (see `AGENTS.md` **Access**
   and the [`missing-access`](skills/missing-access/SKILL.md) skill).
4. Assign a trivial task to each agent in the dashboard and check that it completes.

## How it works with tsq agents

```
TaskSquad dashboard          sandbox machine (Ubuntu, root)
  you assign a task  ──────▶  tsq daemon (systemd)
                                └─ tmux session tsq-<id>
                                     └─ claude or codex, in /root/workspace
                                          ├─ AGENTS.md      rules for this machine
                                          ├─ <repo>         project code, one git worktree per task
                                          ├─ browser        signed-in Chromium
                                          └─ memory         notes shared by all agents
```

1. You create each agent in the TaskSquad dashboard and put its id and token in
   `/root/.tasksquad/config.toml` in the sandbox. The template defines two agents:

   | Agent | Command | Works in |
   |---|---|---|
   | `cc-sandbox` | `claude --dangerously-skip-permissions` | `/root/workspace` |
   | `cdx-sandbox` | `codex --yolo` | `/root/workspace` |

   Add an `[[agents]]` block for each further agent.
2. You assign a task to an agent in the dashboard. The daemon runs it in its own tmux session.
3. The agent reads `/root/workspace/AGENTS.md` (how to use the machine), then `<repo>/AGENTS.md` (your
   project's role, goal and rules). It searches the shared memory, works in its own git worktree, and
   records what it learned.
4. The daemon updates itself hourly, but only while no agent is running a task.

Agents run as root **without permission prompts**. That is why they get a separate machine. They can
still use everything you give it: the shared folder, the GitHub key, `secrets.env` and the browser's signed-in
accounts. Share only what the agents need, and prefer a repo deploy key and dedicated accounts.

## What agents get

| Tool | Use |
|---|---|
| `claude`, `codex` | The agents themselves, logged in by you |
| [computer-use-linux](https://github.com/agent-sh/computer-use-linux) | Desktop control on Xvfb for Claude Code and Codex, with CLI, MCP server and skill installed by default |
| `browser-harness`, `browser-use` | Control a persistent Chromium; you sign in once and can watch over noVNC |
| `memory` | Shared notes with semantic search (SQLite, optional local embeddings) |
| `git`, `but` | GitHub over SSH, and the [GitButler](https://gitbutler.com) CLI for use inside worktrees |
| `rtk` | [Compresses command output](https://github.com/rtk-ai/rtk) to save tokens, through a hook in Claude Code; Codex calls it directly |
| `node`, `python3`, `uv`, `wrangler` | Common toolchains |
| `droidsim` | Optional: a [lightweight Android device](https://gist.github.com/tajchert/ccc05e87d94c3ab19b3e986afd504d0a) without an emulator. Needs an x86_64 machine |

## Daily use

Run these as root in the sandbox:

```bash
systemctl status tsq                  # is the daemon running?
journalctl -u tsq -f                  # daemon log
tmux ls                               # running tasks
tmux attach -t tsq-<id>               # watch one; detach with Ctrl-b d
memory list --limit 20                # what agents recorded
tail /var/log/tsq-autoupdate.log      # daemon updates
```

- **Change how agents behave:** edit `/root/workspace/AGENTS.md` for machine rules, or `<repo>/AGENTS.md`
  for project rules.
- **Add or change agents:** edit `config.toml`, then run `systemctl restart tsq` while no task is running.
- **Watch the browser or sign in again:** open the viewer, see [SKILL.md step 6](SKILL.md#6-persistent-agent-browser).
- **Move from Lima to OrbStack, or remove the sandbox:** see the end of [SKILL.md](SKILL.md).

## Repository layout

| Path | Content |
|---|---|
| `SKILL.md` | The full setup guide, step by step |
| `scripts/` | Machine creation, browser, memory CLI, Android device, daemon wrapper and updater |
| `systemd/` | Units for the daemon, its updater and the browser |
| `templates/` | `AGENTS.md`, the daemon's `config.toml` and the Lima machine |
