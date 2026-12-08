#!/bin/sh
# Corre las pruebas del importador de tablas (materializador/importar_tabla.py).
#
#   ./ejecutar.sh                  las rapidas: solo Python, menos de un segundo
#   ./ejecutar.sh --punta-a-punta  ademas las que arrancan SBCL y generan
#
# Sale con codigo distinto de 0 si alguna falla.
set -e
cd "$(dirname "$0")"
python3 -m unittest discover -s . -p 'test_*.py'
if [ "$1" = "--punta-a-punta" ]; then
  python3 -m unittest -v punta_a_punta
fi
