#!/usr/bin/env bash
# Corre una vez, al crear el contenedor. Instala sin ejecutar código de los paquetes: pip sólo con paquetes ya
# compilados (PIP_ONLY_BINARY, ningún setup.py corre) y npm sin scripts de instalación (Frontend/.npmrc).
set -euo pipefail
cd "$(dirname "$0")/.."

node .github/seguridad/revisar-dependencias.mjs

python -m venv .venv                         # sin --system-site-packages: sólo lo de requisitos.txt
.venv/bin/pip install --no-cache-dir -r requisitos.txt

(cd Frontend && npm ci --ignore-scripts --no-fund && npm audit signatures)
(cd Frontend && npm run geometria)           # el núcleo Rust en WebAssembly

echo
echo "Listo. La pantalla:  cd Frontend && npm run dev   → http://localhost:5281"
echo "Las pruebas del Motor (de a una):  cd Motor && ../.venv/bin/python pruebas/<prueba>.py"
