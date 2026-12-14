#!/bin/bash
# Perfil privado para la demostración sintética de DentalCore CAD.
set -eu
base="$(cd "$(dirname "$0")" && pwd)"
cliente=${DENTALCORE_TUNEL:-tunnel-client}
python=${DENTALCORE_PYTHON:-python3}
perfil=dentalcore-demo
: "${CONTROL_PLANE_API_KEY:?Falta la credencial de ejecución en el entorno}"
if [ "${1:-}" = iniciar ]; then
    : "${DENTALCORE_TUNEL_ID:?Falta el identificador del túnel}"
    "$cliente" init --profile "$perfil" --sample sample_mcp_stdio_local \
        --tunnel-id "$DENTALCORE_TUNEL_ID" --mcp-command "\"$python\" \"$base/demo.py\" corona"
fi
"$cliente" doctor --profile "$perfil" --explain
exec "$cliente" run --profile "$perfil"
