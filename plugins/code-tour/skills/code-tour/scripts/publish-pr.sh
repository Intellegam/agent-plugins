#!/usr/bin/env bash
set -euo pipefail

if [[ $# != 3 ]]; then
  printf 'Usage: %s <GitHub PR URL> <source head SHA> <tour.html or summary.md>\n' "$0" >&2
  exit 2
fi

pr_url=${1%/}
source_head=$2
file=$3

if [[ ! $pr_url =~ ^https://github\.com/[[:alnum:]-]+/[[:alnum:]_.-]+/pull/[1-9][0-9]*$ ]]; then
  printf 'Expected a GitHub.com pull request URL.\n' >&2
  exit 2
fi

if [[ ! $source_head =~ ^([0-9a-f]{40}|[0-9a-f]{64})$ ]]; then
  printf 'Expected the full source head SHA.\n' >&2
  exit 2
fi

if [[ ! -f $file || ! -s $file ]]; then
  printf 'Expected a non-empty artifact file.\n' >&2
  exit 2
fi

case "$file" in
  *.html) name="Code Tour"; type="embedded_html" ;;
  *.md) name="Code Tour Summary"; type="generic" ;;
  *) printf 'Expected an HTML tour or a Markdown summary.\n' >&2; exit 2 ;;
esac

pr_path=${pr_url#https://github.com/}
endpoint=repos/${pr_path/\/pull\//\/pulls\/}
pr_state=$(gh api "$endpoint" --jq '[.state, .head.sha] | join(" ")')
if [[ $pr_state != "open $source_head" ]]; then
  printf 'The pull request is closed or its head has changed. Check the current revision before publishing.\n' >&2
  exit 1
fi

artifact_number=$(gh api --method PUT -H 'X-GitHub-Api-Version: 2026-03-10' \
  "$endpoint/artifacts/${name// /%20}" \
  --raw-field "type=$type" \
  --raw-field "commit_oid=$source_head" \
  --field "body=@$file" \
  --jq "select(.commit_oid == \"$source_head\") | .number")
if [[ ! $artifact_number =~ ^[1-9][0-9]*$ ]]; then
  printf 'GitHub did not return an artifact number for the requested commit.\n' >&2
  exit 1
fi

printf '%s/artifacts/%s\n' "$pr_url" "$artifact_number"
