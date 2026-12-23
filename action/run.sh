#!/usr/bin/env bash
# The step of the GitHub Action: run testbite, show the result, and pass its verdict on.
set -uo pipefail

folder="$(mktemp -d)"
trap 'rm -rf "$folder"' EXIT
report="$folder/report.md"
base="${INPUT_BASE:-}"
if [ -z "$base" ] && [ -n "${GITHUB_BASE_REF:-}" ]; then
  base="origin/$GITHUB_BASE_REF"
fi

options=(--markdown "$report")
[ -n "$base" ] && options+=(--base "$base")
[ -n "${INPUT_BUDGET:-}" ] && options+=(--budget "$INPUT_BUDGET")
[ -n "${INPUT_FAIL_UNDER:-}" ] && options+=(--fail-under "$INPUT_FAIL_UNDER")
# xargs splits the arguments the way a shell does, but without running anything in them.
while IFS= read -r argument; do
  [ -n "$argument" ] && options+=("$argument")
done < <(printf '%s' "${INPUT_ARGUMENTS:-}" | xargs -n 1 printf '%s\n')

# From the sources of this action, so that the version is the one that `uses:` names.
output="$(${TESTBITE:-uvx --from "$GITHUB_ACTION_PATH" testbite} "${options[@]}" 2>&1)"
status=$?
printf '%s\n' "$output"

if [ ! -s "$report" ]; then
  # A pull request that touches no source code is fine. Everything else is worth a red cross.
  if printf '%s' "$output" | grep -q "No source lines changed"; then
    exit 0
  fi
  exit "$status"
fi
cat "$report" >> "${GITHUB_STEP_SUMMARY:-/dev/null}"

if [ "${INPUT_COMMENT:-}" = "true" ] && [ -n "${PULL_REQUEST:-}" ]; then
  comments="repos/$GITHUB_REPOSITORY/issues/$PULL_REQUEST/comments"
  find='.[] | select(.body | startswith("<!-- testbite -->")) | .id'
  existing="$(gh api --paginate "$comments" --jq "$find" 2>/dev/null | head -n 1)"
  if [ -n "$existing" ]; then
    gh api --method PATCH "repos/$GITHUB_REPOSITORY/issues/comments/$existing" -F "body=@$report"
  else
    gh api --method POST "$comments" -F "body=@$report"
  fi > /dev/null || echo "::warning::testbite could not write the comment. It needs the permission pull-requests: write, which pull requests from forks do not have."
fi
exit "$status"
