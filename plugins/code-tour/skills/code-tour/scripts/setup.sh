#!/usr/bin/env bash
#   skills/code-tour/scripts/setup.sh <targetDir> [--diff PATH | --base REF --head REF] [--no-install]
set -euo pipefail

script_dir="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
viewer_setup="$script_dir/../../../tools/tour-viewer/scripts/setup.ts"

if ! command -v bun >/dev/null 2>&1; then
  echo "bun is required (https://bun.sh)" >&2
  exit 1
fi

exec bun run "$viewer_setup" "$@"
