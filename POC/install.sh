#!/bin/sh
# Skilleto PoC installer for macOS, Linux, WSL and Git Bash.
#
#   curl -fsSL https://raw.githubusercontent.com/sgtkingo/Skilleto/main/POC/install.sh | sh
#
# Copies the skill into the project in the current directory. It needs only
# curl (or wget) and tar: no npm, no global changes, never overwrites.
#
#   SKILLETO_HOST  claude (default), codex or both
#   SKILLETO_REF   branch, tag or commit to install (default: main)
set -eu

repo="sgtkingo/Skilleto"
ref="${SKILLETO_REF:-main}"
agent="${SKILLETO_HOST:-claude}"

case "$agent" in
  claude) targets=".claude/skills/skilleto" ;;
  codex) targets=".agents/skills/skilleto" ;;
  both) targets=".claude/skills/skilleto .agents/skills/skilleto" ;;
  *) echo "skilleto: SKILLETO_HOST must be claude, codex or both" >&2; exit 1 ;;
esac

# Check every target before changing anything.
for target in $targets; do
  if [ -e "$target" ] || [ -L "$target" ]; then
    echo "skilleto: $PWD/$target already exists; inspect it before installing." >&2
    exit 1
  fi
done

tmp="$(mktemp -d)"
trap 'rm -rf "$tmp"' EXIT

url="https://codeload.github.com/$repo/tar.gz/$ref"
if command -v curl >/dev/null 2>&1; then
  download() { curl -fsSL "$url" -o "$tmp/skilleto.tar.gz"; }
elif command -v wget >/dev/null 2>&1; then
  download() { wget -q "$url" -O "$tmp/skilleto.tar.gz"; }
else
  echo "skilleto: curl or wget is required" >&2
  exit 1
fi
if ! download; then
  echo "skilleto: cannot download '$ref' from github.com/$repo" >&2
  exit 1
fi
tar -xzf "$tmp/skilleto.tar.gz" -C "$tmp"

source="$(find "$tmp" -mindepth 4 -maxdepth 4 -type d -path '*/POC/skills/skilleto' | head -n 1)"
if [ -z "$source" ] || [ ! -f "$source/SKILL.md" ]; then
  echo "skilleto: the archive for '$ref' does not contain POC/skills/skilleto" >&2
  exit 1
fi

for target in $targets; do
  mkdir -p "$(dirname "$target")"
  cp -R "$source" "$target"
  echo "skilleto: installed into $PWD/$target"
done
echo "skilleto: start a new agent session, then say: Use Skilleto."
