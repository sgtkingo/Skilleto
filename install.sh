#!/bin/sh
# Skilleto installer and updater for macOS, Linux, WSL and Git Bash.
#
#   curl -fsSL https://raw.githubusercontent.com/sgtkingo/Skilleto/main/install.sh | sh
#
# Installs the skill for the current user, so that every project can use it,
# or with SKILLETO_SCOPE=project into the current directory only. Needs curl
# (or wget), tar and sha256sum (or shasum); no npm. Updates only on request
# and never replaces a locally changed skill without SKILLETO_FORCE=1, which
# keeps a backup.
#
#   SKILLETO_HOST    claude (default), codex or both
#   SKILLETO_SCOPE   Skilleto itself only: global (default) or project
#   SKILLETO_UPDATE  1 updates an existing install; check only reports
#   SKILLETO_FORCE   1 replaces a changed or untracked install after a backup
#   SKILLETO_REF     branch, tag or commit to install (default: main); 0.4.0 or later
#   SKILLETO_SOURCE  local checkout or skill directory, instead of downloading
#   SKILLETO_SECURITY  none (default), skillspector or guard (installs and enables Guard with SkillSpector)
#   sh install.sh --with-guard      or      sh install.sh --with-skillspector
set -eu

repo="sgtkingo/Skilleto"
ref="${SKILLETO_REF:-main}"
manifest=".skilleto-sha256"

fail() { echo "skilleto: $*" >&2; exit 1; }
say() { echo "skilleto: $*"; }

case "${SKILLETO_SCOPE:-global}" in
  project) base="." ;;
  global) base="${HOME:?HOME is not set}" ;;
  *) fail "SKILLETO_SCOPE must be project or global" ;;
esac
case "${SKILLETO_HOST:-claude}" in
  claude) roots=".claude" ;;
  codex) roots=".agents" ;;
  both) roots=".claude .agents" ;;
  *) fail "SKILLETO_HOST must be claude, codex or both" ;;
esac
case "${SKILLETO_UPDATE:-}" in
  "" | 0) mode=install ;;
  1) mode=update ;;
  check) mode=check ;;
  *) fail "SKILLETO_UPDATE must be 1 or check" ;;
esac
force=""
if [ "${SKILLETO_FORCE:-}" = 1 ]; then force=1; fi

security="${SKILLETO_SECURITY:-none}"
if [ "$#" -gt 0 ]; then
  [ "$#" = 1 ] && [ "$security" = none ] || fail "select one security option"
  case "$1" in
    --with-guard) security=guard ;;
    --with-skillspector) security=skillspector ;;
    *) fail "usage: sh install.sh [--with-guard | --with-skillspector]" ;;
  esac
fi
case "$security" in
  none) ;;
  guard | skillspector)
    [ "$base" != . ] || fail "security tools are user-wide; use global scope for setup"
    case "$(uname -s)" in
      Linux | Darwin) ;;
      *) fail "use Linux, macOS or WSL for Guard, or install.ps1 -WithSkillSpector on Windows" ;;
    esac
    command -v python3.12 >/dev/null 2>&1 || fail "security setup needs python3.12"
    ;;
  *) fail "SKILLETO_SECURITY must be none, guard or skillspector" ;;
esac

if command -v sha256sum >/dev/null 2>&1; then
  sha() { sha256sum "$1" | cut -d' ' -f1; }
elif command -v shasum >/dev/null 2>&1; then
  sha() { shasum -a 256 "$1" | cut -d' ' -f1; }
else
  fail "sha256sum or shasum is required"
fi

# "<sha256>  <relative path>" for every file of a skill directory. Whole lines
# are sorted bytewise, as install.ps1 does, so manifests compare across tools.
listing() {
  (cd "$1" && find . -type f ! -name "$manifest" | sed 's|^\./||' |
    while IFS= read -r file; do printf '%s  %s\n' "$(sha "$file")" "$file"; done) | LC_ALL=C sort
}
version() {
  sed -n 's/^  version: *"\{0,1\}\([^"]*\)"\{0,1\} *$/\1/p' "$1/SKILL.md" 2>/dev/null | head -n 1
}
# Files that differ between two listings, one per line, prefixed by the change.
describe() {
  awk 'NR == FNR { old[substr($0, 67)] = $1; next }
       { path = substr($0, 67)
         if (!(path in old)) print "    added    " path
         else if (old[path] != $1) print "    changed  " path
         delete old[path] }
       END { for (path in old) print "    removed  " path }' "$1" "$2" | LC_ALL=C sort -k2
}

tmp="$(mktemp -d)"
trap 'rm -rf "$tmp"' EXIT

if [ "$base" = . ]; then
  say "Using project scope for Skilleto ($(pwd) only)."
else
  say "Using global scope for Skilleto (all your projects)."
fi
say "Skills it installs stay in the active project only."

# 1. Check every target before downloading or changing anything.
for root in $roots; do
  target="$base/$root/skills/skilleto"
  key="$(echo "$root" | tr -d .)"
  if [ -L "$target" ]; then
    fail "$target is a link; update it with the tool that created it."
  elif [ ! -e "$target" ]; then
    continue
  elif [ "$mode" = install ]; then
    fail "$target already exists. To update it, run again with SKILLETO_UPDATE=1."
  fi
  listing "$target" >"$tmp/current-$key"
  if [ ! -f "$target/$manifest" ]; then
    # Decided after the download: a copy identical to the new version is safe.
    untracked="${untracked:-} $root"
    continue
  elif LC_ALL=C sort "$target/$manifest" | cmp -s - "$tmp/current-$key"; then
    continue
  else
    reason="it was changed after installation:"
    LC_ALL=C sort "$target/$manifest" >"$tmp/recorded-$key"
    reason="$reason
$(describe "$tmp/recorded-$key" "$tmp/current-$key")"
  fi
  if [ -n "$force" ]; then
    say "$target: $reason"
    say "SKILLETO_FORCE=1 is set: it will be replaced after a backup."
  elif [ "$mode" = check ]; then
    say "$target: $reason"
  else
    fail "$target is not updated because $reason
To replace it anyway, after a backup, run again with SKILLETO_FORCE=1."
  fi
done

# 2. Get the new version.
if [ -n "${SKILLETO_SOURCE:-}" ]; then
  for candidate in "$SKILLETO_SOURCE/skills/skilleto" "$SKILLETO_SOURCE"; do
    if [ -f "$candidate/SKILL.md" ]; then source="$candidate"; break; fi
  done
  [ -n "${source:-}" ] || fail "no skill found in $SKILLETO_SOURCE"
  origin="$SKILLETO_SOURCE"
else
  url="https://codeload.github.com/$repo/tar.gz/$ref"
  if command -v curl >/dev/null 2>&1; then
    download() { curl -fsSL "$url" -o "$tmp/skilleto.tar.gz"; }
  elif command -v wget >/dev/null 2>&1; then
    download() { wget -q "$url" -O "$tmp/skilleto.tar.gz"; }
  else
    fail "curl or wget is required"
  fi
  download || fail "cannot download '$ref' from github.com/$repo"
  mkdir "$tmp/archive"
  tar -xzf "$tmp/skilleto.tar.gz" -C "$tmp/archive"
  source=""
  for top in "$tmp/archive"/*/; do
    if [ -f "${top}skills/skilleto/SKILL.md" ]; then source="${top}skills/skilleto"; break; fi
  done
  [ -n "$source" ] || fail "the archive for '$ref' does not contain skills/skilleto.
Versions before 0.4.0 keep it in POC/; install them with the installer from that version:
  curl -fsSL https://raw.githubusercontent.com/$repo/$ref/POC/install.sh | SKILLETO_REF=$ref sh"
  origin="github.com/$repo at $ref"
fi
listing "$source" >"$tmp/new"
# An empty listing means a broken find or checksum tool, not an empty skill.
grep -q '  SKILL.md$' "$tmp/new" || fail "cannot list the skill's files; check that find and sha256sum work"
new="$(version "$source")"
new="${new:-unknown}"

for root in ${untracked:-}; do
  target="$base/$root/skills/skilleto"
  key="$(echo "$root" | tr -d .)"
  if cmp -s "$tmp/current-$key" "$tmp/new"; then continue; fi
  reason="it has no install manifest and differs from the new version, so local changes cannot be ruled out"
  if [ -n "$force" ]; then
    say "$target: $reason"
    say "SKILLETO_FORCE=1 is set: it will be replaced after a backup."
  elif [ "$mode" = check ]; then
    say "$target: $reason"
  else
    fail "$target is not updated because $reason.
To replace it anyway, after a backup, run again with SKILLETO_FORCE=1."
  fi
done

install_to() {
  mkdir -p "$(dirname "$1")" && cp -R "$source" "$1" && cp "$tmp/new" "$1/$manifest"
}

if [ "$security" != none ]; then
  # Never execute an arbitrary helper supplied by SKILLETO_SOURCE or SKILLETO_REF.
  helper="$tmp/install_security.py"
  cp "$source/../../tools/install_security.py" "$helper" || fail "security setup needs the full repository"
  [ "$(sha "$helper")" = c67c99d1fb2562fbfd9dd9245e80005b59924a21ae42e4f058b60dca2aa24303 ] ||
    fail "security setup checksum mismatch; use the installer from the matching revision"
  if [ "$mode" = check ]; then
    python3.12 -I "$helper" "$security" --check
  else
    python3.12 -I "$helper" "$security"
  fi
fi

# 3. Install or update each target.
changed=""
for root in $roots; do
  target="$base/$root/skills/skilleto"
  key="$(echo "$root" | tr -d .)"
  if [ ! -e "$target" ]; then
    if [ "$mode" = check ]; then
      say "$target: not installed; version $new is available."
    else
      install_to "$target" || fail "installation into $target failed"
      changed=1
      say "installed version $new into $target"
    fi
    continue
  fi
  old="$(version "$target")"
  if cmp -s "$tmp/current-$key" "$tmp/new"; then
    if [ ! -f "$target/$manifest" ] && [ "$mode" != check ]; then
      cp "$tmp/new" "$target/$manifest"
      say "$target is up to date (version ${old:-unknown}); its checksums are now recorded."
    else
      say "$target is up to date (version ${old:-unknown})."
    fi
    continue
  fi
  say "$target: version ${old:-unknown} -> $new from $origin"
  describe "$tmp/current-$key" "$tmp/new"
  if [ "$mode" = check ]; then continue; fi
  backup="$base/$root/skilleto-backups/$(date +%Y%m%d-%H%M%S)"
  suffix=1
  while [ -e "$backup/skilleto" ]; do
    suffix=$((suffix + 1))
    backup="$base/$root/skilleto-backups/$(date +%Y%m%d-%H%M%S)-$suffix"
  done
  mkdir -p "$backup"
  mv "$target" "$backup/skilleto"
  if ! install_to "$target"; then
    rm -rf "$target"
    mv "$backup/skilleto" "$target"
    fail "update of $target failed; the previous version was restored."
  fi
  say "updated $target; the previous version is in $backup/skilleto"
  changed=1
done

# Two copies of the same skill can shadow each other.
if [ "$base" = . ]; then other="$HOME"; else other="."; fi
for root in $roots; do
  if [ -e "$other/$root/skills/skilleto" ] && [ "$(cd "$other" && pwd)" != "$(cd "$base" && pwd)" ]; then
    say "note: $other/$root/skills/skilleto also exists; the agent may use either copy."
  fi
done
if [ -n "$changed" ]; then
  say "start a new agent session, then say: Use Skilleto."
fi
