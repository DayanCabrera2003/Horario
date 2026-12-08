#!/bin/sh
# Genera el texto, la pagina y el libro de una situacion propia.
#
#   ./generar.sh ARCHIVO.lisp NOMBRE-SITUACION NOMBRE-DATOS
#
# Ejemplo, desde tutoriales/situaciones/:
#   ./generar.sh leccion-1.lisp carga datos-de-carga
#
# Funciona desde cualquier carpeta: el repositorio se encuentra a partir de
# donde esta este guion (dos carpetas mas arriba). Los resultados quedan en
# ./salida/, en la carpeta desde donde se llama.
set -e
AQUI="$(cd "$(dirname "$0")" && pwd)"
HORARIO="$(cd "$AQUI/../.." && pwd)"
ARCHIVO="$(realpath "$1")"
SALIDA="$(pwd)/salida/"
mkdir -p "$SALIDA"
cd "$HORARIO"
# Si la descripcion o la orden tienen un error, se escribe solo el mensaje
# (sin la traza de SBCL ni los avisos del compilador) y el guion termina con
# codigo 1 (demostracion/archivo-propio.lisp).
sbcl --noinform --disable-debugger --no-userinit \
  --eval '(require :asdf)' \
  --eval '(asdf:initialize-source-registry
            (list :source-registry (list :directory (uiop:getcwd))
                  :inherit-configuration))' \
  --eval '(handler-bind ((warning (function muffle-warning)))
            (asdf:load-system :situacion/demostracion))' \
  --eval "(unless (situacion.demostracion:generar-archivo
                    \"$ARCHIVO\" \"$2\" \"$3\" \"$SALIDA\")
            (uiop:quit 1))" \
  --quit
python3 materializador/materializar.py "$SALIDA/$2-plano.json" "$SALIDA/$2.xlsx"
# Los oraculos de verificacion no hacen falta para usar el resultado.
rm -f "$SALIDA/$2-plano.json" "$SALIDA/$2-esperado.json" \
      "$SALIDA/$2-cruces.json" "$SALIDA/$2-vistas.json"
