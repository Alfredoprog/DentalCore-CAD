#!/bin/bash
# Envía el ZIP firmado a Apple únicamente cuando se invoca este script.
set -euo pipefail
: "${DENTALCORE_PERFIL_MAC:?Falta el perfil del llavero para notarytool}"
zip="${1:?Indicar el ZIP firmado del plugin}"
tmp=$(mktemp -d)
trap 'rm -rf "$tmp"' EXIT
unzip -p "$zip" server/dentalcore > "$tmp/dentalcore"
chmod +x "$tmp/dentalcore"
codesign --verify --strict "$tmp/dentalcore"
codesign -dv --verbose=4 "$tmp/dentalcore" 2>&1 | grep '^Authority=Developer ID Application:'
xcrun notarytool submit "$zip" --keychain-profile "$DENTALCORE_PERFIL_MAC" --wait --output-format json > "$tmp/estado.json"
cat "$tmp/estado.json"
test "$(plutil -extract status raw -o - "$tmp/estado.json")" = Accepted
