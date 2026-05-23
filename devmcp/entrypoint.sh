#!/bin/sh
# Container entrypoint for arthadev-mcp on Railway / Cloud Run.
#
# Steps:
#   1. If REPO_GIT_URL is set and LOCAL_REPO_PATH is empty, clone it.
#   2. Start arthadev-mcp-http.
#
# REPO_GIT_URL may embed credentials, e.g.:
#   https://<user>:<pat>@dev.azure.com/<org>/<project>/_git/<repo>
#   https://<user>:<pat>@github.com/<owner>/<repo>.git
# Use repo-scoped tokens (read-only) for safety.

set -e

: "${LOCAL_REPO_PATH:=/app/userrepo}"
: "${REPO_BRANCH:=develop}"

export LOCAL_REPO_PATH

if [ -n "$REPO_GIT_URL" ] && [ ! -d "$LOCAL_REPO_PATH/.git" ]; then
  echo "[entrypoint] Cloning $(echo "$REPO_GIT_URL" | sed -E 's#://[^@]+@#://***@#') -> $LOCAL_REPO_PATH (branch=$REPO_BRANCH)"
  git clone --depth=1 --branch "$REPO_BRANCH" "$REPO_GIT_URL" "$LOCAL_REPO_PATH"
elif [ -d "$LOCAL_REPO_PATH/.git" ]; then
  echo "[entrypoint] Repo already present at $LOCAL_REPO_PATH — skipping clone"
else
  echo "[entrypoint] WARNING: no REPO_GIT_URL set and $LOCAL_REPO_PATH is empty — introspection tools will return 'not a git repo' errors"
fi

exec arthadev-mcp-http
