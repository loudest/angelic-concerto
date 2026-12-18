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
echo "Downloading Sonatina Symphonic Orchestra (peastman/sso @ ${SSO_COMMIT:0:12}) into $TARGET_DIR..."
git init -q "$TARGET_DIR"
git -C "$TARGET_DIR" remote add origin "$SSO_REPO"
git -C "$TARGET_DIR" fetch --depth 1 origin "$SSO_COMMIT"
git -C "$TARGET_DIR" checkout -q FETCH_HEAD

ACTUAL_COMMIT="$(git -C "$TARGET_DIR" rev-parse HEAD)"
if [[ "$ACTUAL_COMMIT" != "$SSO_COMMIT" ]]; then
    echo "Error: SSO commit mismatch (expected $SSO_COMMIT, got $ACTUAL_COMMIT)" >&2
    rm -rf "$TARGET_DIR"
    exit 1
fi

echo "Verified commit $ACTUAL_COMMIT."
echo "Done! Export ANGELIC_SSO_DIR=\"$TARGET_DIR/Sonatina Symphonic Orchestra\" or pass --sso-dir."
