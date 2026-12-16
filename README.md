# tsq-sandbox-setup

Agent skill (Claude Code and Codex) that sets up a disposable Linux sandbox running the
[TaskSquad](https://tasksquad.ai) `tsq` daemon: dependencies, persistent agent browser, shared memory
DB, the daemon as a systemd service with hourly auto-update, and a common `AGENTS.md`.

Install the skill globally for both agents:

```bash
npx skills add xajik/tsq-sandbox-setup -g
```

Then ask your agent to "set up a tsq sandbox", or follow [SKILL.md](SKILL.md) by hand.

You choose where it runs: [OrbStack](https://orbstack.dev) (default), [Lima](https://lima-vm.io) or an
Ubuntu machine you already have. SKILL.md also covers moving a sandbox from Lima to OrbStack.
