"""Apply the sandbox sign-in exception without replacing project or upstream guidance."""
from pathlib import Path
import sys

root = Path(sys.argv[1]) if len(sys.argv) > 1 else Path("/root")
template = (Path(__file__).resolve().parents[1] / "templates/AGENTS.md").read_text()
start, end = "<!-- sandbox-signin -->", "<!-- /sandbox-signin -->"
block = template[template.index(start):template.index(end) + len(end)]
paths = [root / "workspace/AGENTS.md"]
for name in ("browser-harness", "browser-use", "find-credentials", "missing-access"):
    paths.append(root / ".agents/skills" / name / "SKILL.md")

for path in paths:
    if not path.is_file():
        continue
    text = path.read_text()
    if start in text:
        first = text.index(start)
        updated = text[:first] + block + text[text.index(end, first) + len(end):]
    else:
        anchor = "## Browser: use" if path.name == "AGENTS.md" else "# "
        pos = next((i for i, line in enumerate(text.splitlines(True)) if line.startswith(anchor)), None)
        if pos is None:
            print(f"Skipped {path}: no matching heading")
            continue
        lines = text.splitlines(True)
        lines.insert(pos + 1, "\n" + block + "\n\n")
        updated = "".join(lines)
    if updated != text:
        path.write_text(updated)
        print(f"Updated {path}")
