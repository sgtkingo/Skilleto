#!/bin/sh
# The installer moved to the repository root in Skilleto 0.4.0:
#
#   curl -fsSL https://raw.githubusercontent.com/sgtkingo/Skilleto/main/install.sh | sh
#
# This stub runs it, with the same SKILLETO_* variables, and will be removed
# in a later version.
set -eu

url="https://raw.githubusercontent.com/sgtkingo/Skilleto/main/install.sh"
echo "skilleto: the installer moved to $url" >&2
tmp="$(mktemp)"
trap 'rm -f "$tmp"' EXIT
if command -v curl >/dev/null 2>&1; then
  curl -fsSL "$url" -o "$tmp"
elif command -v wget >/dev/null 2>&1; then
  wget -q "$url" -O "$tmp"
else
  echo "skilleto: curl or wget is required" >&2
  exit 1
fi
sh "$tmp"
