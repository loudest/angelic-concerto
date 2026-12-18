#!/usr/bin/env bash
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
TARGET_DIR="${1:-$ROOT_DIR/samples/sso}"
SSO_REPO="https://github.com/peastman/sso.git"
SSO_COMMIT="825e240ee518103e11903c49f42983914ed713cc"

if [[ -z "$TARGET_DIR" || "$TARGET_DIR" == "-"* || "$TARGET_DIR" == "/" ]]; then
    echo "Error: invalid target directory: '$TARGET_DIR'" >&2
    exit 1
fi

if [[ -d "$TARGET_DIR/Sonatina Symphonic Orchestra" && ! -L "$TARGET_DIR" ]]; then
    echo "Sonatina Symphonic Orchestra already present at: $TARGET_DIR"
    exit 0
fi

if [[ -e "$TARGET_DIR" || -L "$TARGET_DIR" ]]; then
    echo "Error: target path already exists (or is a symlink) without SSO: $TARGET_DIR" >&2
    exit 1
fi

PARENT_DIR="$(dirname -- "$TARGET_DIR")"
mkdir -p -- "$PARENT_DIR"
STAGE_DIR="$(mktemp -d "$PARENT_DIR/.sso_stage.XXXXXX")"
trap 'rm -rf -- "$STAGE_DIR"' EXIT

GIT_SAFE_OPTS=(-c core.hooksPath=/dev/null -c core.symlinks=false -c submodule.recurse=false -c protocol.file.allow=never)

echo "Downloading Sonatina Symphonic Orchestra (peastman/sso @ ${SSO_COMMIT:0:12}) into $TARGET_DIR..."
git "${GIT_SAFE_OPTS[@]}" init -q "$STAGE_DIR"
git "${GIT_SAFE_OPTS[@]}" -C "$STAGE_DIR" remote add origin "$SSO_REPO"
git "${GIT_SAFE_OPTS[@]}" -C "$STAGE_DIR" fetch --depth 1 origin "$SSO_COMMIT"

FETCHED_COMMIT="$(git -C "$STAGE_DIR" rev-parse FETCH_HEAD)"
if [[ "$FETCHED_COMMIT" != "$SSO_COMMIT" ]]; then
    echo "Error: SSO commit mismatch before checkout (expected $SSO_COMMIT, got $FETCHED_COMMIT)" >&2
    exit 1
fi

git "${GIT_SAFE_OPTS[@]}" -C "$STAGE_DIR" checkout -q FETCH_HEAD

ACTUAL_COMMIT="$(git -C "$STAGE_DIR" rev-parse HEAD)"
if [[ "$ACTUAL_COMMIT" != "$SSO_COMMIT" ]]; then
    echo "Error: SSO commit mismatch after checkout (expected $SSO_COMMIT, got $ACTUAL_COMMIT)" >&2
    exit 1
fi

mv -- "$STAGE_DIR" "$TARGET_DIR"
trap - EXIT
echo "Verified commit $ACTUAL_COMMIT."
echo "Done! Export ANGELIC_SSO_DIR=\"$TARGET_DIR/Sonatina Symphonic Orchestra\" or pass --sso-dir."
