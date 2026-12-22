---
name: find-credentials
description: Find the logins, passwords and API tokens the owner gave you in a TaskSquad sandbox. They are all in /root/workspace/secrets.env. Use whenever a task needs a username, password, email account, API key or token, before you ask anyone for one or report a login wall.
---

# Find credentials

Every credential the owner gave the agents in this sandbox is in one file:

```
/root/workspace/secrets.env
```

The owner fills it in the TaskSquad app, while creating the sandbox or later under **Secrets → Edit…**.
It lives at the root of the workspace folder shared with the owner's Mac. It is mode 600, and the
workspace's `.gitignore` lists `/secrets.env`, so git never commits it.

Look here first, before you ask for a credential or report that one is missing.

## Format

One `KEY='value'` per line, plus `#` comments. Values are single-quoted, so spaces, `#` and `$` are
literal. Names are shell variable names. For example:

```
MAIL_ADDRESS='...'
MAIL_PASSWORD='...'
GITHUB_USERNAME='...'
CLOUDFLARE_API_TOKEN='...'
```

Names usually say what they are for: `<SERVICE>_USERNAME`, `<SERVICE>_PASSWORD`, `<SERVICE>_API_TOKEN`.
The `MAIL_*` login is the business mailbox. It receives verification codes and password resets for
the other accounts.

## See what is there (names only)

```bash
sed -n 's/^\(export \)\{0,1\}\([A-Za-z_][A-Za-z0-9_]*\)=.*/\2/p' /root/workspace/secrets.env
```

This prints the names, never the values. Never `cat`, `grep` or `head` the file in a way that prints
values into your output, a log or a report.

## Use a value

Load the file into the one command that needs it. The values become environment variables there and
nowhere else:

```bash
( set -a; . /root/workspace/secrets.env; set +a; some-cli --token-from-env )
```

- **A CLI that reads an environment variable** (for example `CLOUDFLARE_API_TOKEN` for `wrangler`):
  load the file as above in the same command.
- **A sign-in page in the agent browser**: read the value inside the `browser-harness` script and
  type it into the field. Do not print it or put it in a screenshot you share.
  In the dedicated sandbox, call `activate_tab(current_tab())` on your own sign-in tab before
  each step. Confirm the official origin and a visible, enabled field before entering a secret.
  A hidden password input or a changed URL alone does not mean the form is ready.
- **A CLI that prompts for a password**: pipe the value from the loaded variable to its own prompt or
  stdin, never as a command-line argument, which other processes can see.
- **Project tooling that wants `.env`**: write only the keys it needs to a git-ignored `<repo>/.env`
  with mode 600. Do not symlink or copy the whole `secrets.env`.

## Add a credential you created

When you create a token or key yourself (see the `missing-access` skill), add it to the same file
under a clear name, without printing it, and keep the file private:

```bash
# $token holds the new value; the sed keeps a ' in it intact when the file is loaded.
printf "%s='%s'\n" GITHUB_API_TOKEN "$(printf %s "$token" | sed "s/'/'\\\\''/g")" >> /root/workspace/secrets.env
chmod 600 /root/workspace/secrets.env
```

Do not change or remove the owner's entries.

## If it is not there

1. Check the name list again. A login may be under a different service name, such as a Google
   account used for "Sign in with Google".
2. Older sandboxes may also have `/root/workspace/.env` or `/root/workspace/secret.ini`. Use them
   only for a key `secrets.env` lacks.
3. Try to get access yourself through the business mailbox and the agent browser (the
   `missing-access` skill).
4. Only then report it, naming the exact key you need (for example `STRIPE_API_TOKEN`) and what it
   is for. The owner adds it under **Secrets → Edit…**.

## Rules

- Type a credential only into the official sign-in page or CLI of the service it belongs to.
- Never put a value in a note, memory, skill, commit, URL, log, report, email or chat.
- Never copy `secrets.env` out of the workspace, and never remove `/secrets.env` from `.gitignore`.
