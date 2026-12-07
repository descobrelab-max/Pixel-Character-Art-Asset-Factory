#!/bin/sh
# Process (and validate) one character with the Pixel Character Art Asset Factory CLI.
# Usage: scripts/process.sh <character> [root]
#   root defaults to $PAF_ROOT, else the current directory.
# Exit code: the CLI's (0 = processed and passed, 1 = validation failure,
# 2 = error).
set -eu
if [ $# -lt 1 ]; then
  echo "usage: $0 <character> [root]" >&2
  exit 2
fi
CHARACTER=$1
ROOT=${2:-${PAF_ROOT:-.}}
exec paf --root "$ROOT" process --character "$CHARACTER"
