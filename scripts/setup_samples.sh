#!/usr/bin/env bash
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
TARGET_DIR="${1:-$ROOT_DIR/samples/sso}"

if [[ -d "$TARGET_DIR/Sonatina Symphonic Orchestra" ]]; then
    echo "Sonatina Symphonic Orchestra already present at: $TARGET_DIR"
    exit 0
fi

mkdir -p "$(dirname "$TARGET_DIR")"
echo "Downloading Sonatina Symphonic Orchestra (peastman/sso) into $TARGET_DIR..."
git clone --depth 1 https://github.com/peastman/sso.git "$TARGET_DIR"
echo "Done! Export ANGELIC_SSO_DIR=\"$TARGET_DIR/Sonatina Symphonic Orchestra\" or pass --sso-dir."
