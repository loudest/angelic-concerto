#!/usr/bin/env bash
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
TARGET_DIR="${1:-$ROOT_DIR/samples/sso}"
SSO_REPO="https://github.com/peastman/sso.git"
SSO_COMMIT="825e240ee518103e11903c49f42983914ed713cc"

if [[ -d "$TARGET_DIR/Sonatina Symphonic Orchestra" ]]; then
    echo "Sonatina Symphonic Orchestra already present at: $TARGET_DIR"
    exit 0
fi

mkdir -p "$(dirname "$TARGET_DIR")"
STAGE_DIR="$(mktemp -d "$(dirname "$TARGET_DIR")/.sso_stage.XXXXXX")"
trap 'rm -rf "$STAGE_DIR"' EXIT

echo "Downloading Sonatina Symphonic Orchestra (peastman/sso @ ${SSO_COMMIT:0:12}) into $TARGET_DIR..."
git init -q "$STAGE_DIR"
git -C "$STAGE_DIR" remote add origin "$SSO_REPO"
git -C "$STAGE_DIR" fetch --depth 1 origin "$SSO_COMMIT"
git -C "$STAGE_DIR" checkout -q FETCH_HEAD

ACTUAL_COMMIT="$(git -C "$STAGE_DIR" rev-parse HEAD)"
if [[ "$ACTUAL_COMMIT" != "$SSO_COMMIT" ]]; then
    echo "Error: SSO commit mismatch (expected $SSO_COMMIT, got $ACTUAL_COMMIT)" >&2
    exit 1
fi

mv "$STAGE_DIR" "$TARGET_DIR"
trap - EXIT
echo "Verified commit $ACTUAL_COMMIT."
echo "Done! Export ANGELIC_SSO_DIR=\"$TARGET_DIR/Sonatina Symphonic Orchestra\" or pass --sso-dir."
