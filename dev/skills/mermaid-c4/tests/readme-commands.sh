#!/usr/bin/env bash
# readme-commands.sh — runs the commands in README.md the way a new user would,
# so a README change that breaks a command fails this test.
#
#   npm run test:readme                                     (installs from GitHub)
#   SKILL_SOURCE=/path/to/a/git/copy npm run test:readme    (installs from a local copy)
#
# It copies the bash blocks under "Install", "Use", "Updating a document" and
# "Checking the checker" out of README.md, runs them in a new, empty project in a
# temporary folder, and stops at the first command that fails. It also checks the
# README's allow line, the Makefile target and the GitHub Actions commands in ci/,
# and repeats the install for the Codex and Copilot folders.
set -euo pipefail

skill_root=$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)
source_url=https://github.com/lejsmont/mermaid-c4
SKILL_SOURCE=${SKILL_SOURCE:-$source_url}
# The source is pasted into commands that run through eval, so allow only the
# characters a URL or a file path needs.
[[ $SKILL_SOURCE =~ ^[A-Za-z0-9_./:@+-]+$ ]] || { echo "SKILL_SOURCE contains unsupported shell characters" >&2; exit 2; }
scratch=$(mktemp -d)
skill_clone=
cleanup() {
  if [[ -n ${skill_clone:-} ]]; then rm -rf -- "$skill_clone"; fi
  rm -rf -- "$scratch"
}
trap cleanup EXIT

# Save each README bash block, the README's allow line, and the two shell
# commands from ci/github-actions.yml as files for the steps below to run. Stop
# when the README no longer has the blocks this test expects.
python3 - "$skill_root/README.md" "$skill_root/ci/github-actions.yml" "$scratch" <<'PY'
from pathlib import Path
import re
import sys

readme = Path(sys.argv[1]).read_text()
actions = Path(sys.argv[2]).read_text()
output = Path(sys.argv[3])
headings = {
    "## Install": "install",
    "## Use": "use",
    "### Updating a document that already has diagrams": "updating",
    "## Checking the checker": "checking",
}
blocks = {name: [] for name in headings.values()}
section = None
fence = None
lines = []
for line in readme.splitlines():
    if fence is not None:
        if line.startswith("```"):
            if fence == "bash" and section is not None:
                blocks[section].append("\n".join(lines) + "\n")
            fence = None
            lines = []
        elif fence == "bash":
            lines.append(line)
        continue
    if line.startswith("```"):
        fence = line[3:].strip()
        continue
    if re.match(r"^#{1,3} ", line):
        section = headings.get(line)

expected = {"install": 1, "use": 1, "updating": 2, "checking": 1}
minimum_commands = {"install": 6, "use": 3, "updating": 1, "checking": 1}
for name, count in expected.items():
    if len(blocks[name]) != count:
        raise SystemExit(f"README: expected {count} bash block(s) in {name}, found {len(blocks[name])}")
    for index, block in enumerate(blocks[name], 1):
        commands = [line for line in block.splitlines() if line.strip() and not line.lstrip().startswith("#")]
        if len(commands) < minimum_commands[name]:
            raise SystemExit(f"README: too few commands in {name} block {index}")
        suffix = f"-{index}" if count > 1 else ""
        (output / f"{name}{suffix}.sh").write_text(block)

allow = re.findall(r"^%% mermaid-c4: allow [A-Z0-9_, -]+$", readme, re.M)
if len(allow) != 1:
    raise SystemExit(f"README: expected one allow line, found {len(allow)}")
(output / "allow.txt").write_text(allow[0] + "\n")

run_lines = re.findall(r"^\s+- run: (.+)$", actions, re.M)
setup = [line for line in run_lines if line == "bash .claude/skills/mermaid-c4/setup.sh"]
verify = [line for line in run_lines if line.startswith("node .claude/skills/mermaid-c4/tools/verify.mjs ") and "git ls-files" in line and ":(exclude).claude/skills/mermaid-c4/**" in line]
if len(setup) != 1 or len(verify) != 1:
    raise SystemExit("ci/github-actions.yml: expected setup and verify shell commands")
(output / "ci-setup.sh").write_text(setup[0] + "\n")
(output / "ci-verify.sh").write_text(verify[0] + "\n")
PY

# Runs one saved block line by line, as a reader pasting it would. The clone URL
# becomes SKILL_SOURCE and the Claude Code skill folder becomes $2. With a third
# argument, it stops after that many commands.
run_block() {
  local file=$1 folder=$2 limit=${3:-0} command count=0
  while IFS= read -r command || [[ -n $command ]]; do
    [[ -z ${command//[[:space:]]/} ]] && continue
    [[ $command =~ ^[[:space:]]*# ]] && continue
    command=${command//"$source_url"/$SKILL_SOURCE}
    command=${command//.claude\/skills\/mermaid-c4/$folder}
    printf '+ %s\n' "$command"
    eval "$command"
    count=$((count + 1))
    if (( limit > 0 && count >= limit )); then break; fi
  done < "$file"
  (( count > 0 )) || { echo "No command ran from $file" >&2; exit 1; }
}

# A new project with three Markdown files, each holding one diagram that passes.
host=$scratch/host
mkdir -p "$host/docs"
cp "$skill_root/tests/fixtures/good.md" "$host/docs/ARCHITECTURE.md"
cp "$skill_root/tests/fixtures/good.md" "$host/docs/design.md"
cp "$skill_root/tests/fixtures/good.md" "$host/README.md"
git init -q "$host"
git -C "$host" add README.md docs/ARCHITECTURE.md docs/design.md
cd "$host"

run_block "$scratch/install.sh" .claude/skills/mermaid-c4
# Track the installed skill, so the git ls-files exclusion in the ci/ commands
# has the skill's deliberately broken samples to leave out.
git add .claude/skills/mermaid-c4
run_block "$scratch/use.sh" .claude/skills/mermaid-c4
run_block "$scratch/updating-1.sh" .claude/skills/mermaid-c4
[[ -n $(find .before -type f -name '*.light.png' -print -quit) ]] || { echo ".before has no light PNG" >&2; exit 1; }
[[ -n $(find .before -type f -name '*.dark.png' -print -quit) ]] || { echo ".before has no dark PNG" >&2; exit 1; }
run_block "$scratch/updating-2.sh" .claude/skills/mermaid-c4
[[ -n $(find .after -type f -name '*.light.png' -print -quit) ]] || { echo ".after has no light PNG" >&2; exit 1; }
[[ -n $(find .after -type f -name '*.dark.png' -print -quit) ]] || { echo ".after has no dark PNG" >&2; exit 1; }

# The README runs the checker's own tests from inside the skill's folder.
cd "$host/.claude/skills/mermaid-c4"
run_block "$scratch/checking.sh" .claude/skills/mermaid-c4
cd "$host"

# Three boxes each joined to the same three others cannot be drawn without a
# crossing. The checker must fail this diagram, then pass it once the README's
# allow line is added, and say how many findings it skipped.
cat > "$scratch/crossing.mmd" <<'MMD'
---
title: Crossing test
---
flowchart LR
  accDescr: Three sources connect to three destinations.
  a[A]
  b[B]
  c[C]
  d[D]
  e[E]
  f[F]
  a --> d
  a --> e
  a --> f
  b --> d
  b --> e
  b --> f
  c --> d
  c --> e
  c --> f
MMD
printf '+ node .claude/skills/mermaid-c4/tools/verify.mjs %s\n' "$scratch/crossing.mmd"
if crossing_output=$(node .claude/skills/mermaid-c4/tools/verify.mjs "$scratch/crossing.mmd" 2>&1); then
  echo "Crossing diagram passed without the README allow line" >&2
  exit 1
fi
printf '%s\n' "$crossing_output"
[[ $crossing_output == *'[CROSSING]'* ]] || { echo "Crossing rule did not fire" >&2; exit 1; }
python3 - "$scratch/crossing.mmd" "$scratch/allow.txt" "$scratch/crossing-allowed.mmd" <<'PY'
from pathlib import Path
import sys

source = Path(sys.argv[1]).read_text()
allow = Path(sys.argv[2]).read_text()
assert source.count("flowchart LR\n") == 1
Path(sys.argv[3]).write_text(source.replace("flowchart LR\n", "flowchart LR\n" + allow))
PY
printf '+ node .claude/skills/mermaid-c4/tools/verify.mjs %s\n' "$scratch/crossing-allowed.mmd"
allowed_output=$(node .claude/skills/mermaid-c4/tools/verify.mjs "$scratch/crossing-allowed.mmd")
printf '%s\n' "$allowed_output"
[[ $allowed_output == *'suppressed by allow-list'* ]] || { echo "README allow line was not reported" >&2; exit 1; }

printf '+ make -f .claude/skills/mermaid-c4/ci/Makefile.snippet diagrams\n'
make -f .claude/skills/mermaid-c4/ci/Makefile.snippet diagrams
run_block "$scratch/ci-setup.sh" .claude/skills/mermaid-c4
run_block "$scratch/ci-verify.sh" .claude/skills/mermaid-c4

# Repeat the install, and the first Use command, for the Codex and Copilot folders.
for folder in .agents/skills/mermaid-c4 .github/skills/mermaid-c4; do
  run_block "$scratch/install.sh" "$folder"
  run_block "$scratch/use.sh" "$folder" 1
done

printf 'README commands passed in Claude Code, Codex, and Copilot locations.\n'
