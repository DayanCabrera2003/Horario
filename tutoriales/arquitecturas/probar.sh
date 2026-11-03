#!/bin/sh
# Carga una arquitectura propia y la prueba con las descripciones del corpus.
#
#   ./probar.sh ARCHIVO.lisp                 una situacion: plan-del-grupo
#   ./probar.sh ARCHIVO.lisp departamento    otra situacion del corpus
#   ./probar.sh ARCHIVO.lisp todas           las seis del corpus y los doce
#                                            casos de robustez, con resumen
#
# Funciona desde cualquier carpeta: el repositorio se encuentra a partir de
# donde esta este guion (dos carpetas mas arriba). El resultado queda en
# ./salida/NOMBRE.org, en la carpeta desde donde se llama.
set -e
AQUI="$(cd "$(dirname "$0")" && pwd)"
HORARIO="$(cd "$AQUI/../.." && pwd)"
ARCHIVO="$(realpath "$1")"
QUE="${2:-plan-del-grupo}"
SALIDA="$(pwd)/salida/"
mkdir -p "$SALIDA"
cd "$HORARIO"
sbcl --noinform --disable-debugger --no-userinit \
  --eval '(require :asdf)' \
  --eval '(asdf:initialize-source-registry
            (list :source-registry (list :directory (uiop:getcwd))
                  :inherit-configuration))' \
  --eval '(handler-bind ((warning (function muffle-warning)))
            (asdf:load-system :situacion/protocolo)
            (asdf:load-system :situacion/corpus)
            (asdf:load-system :situacion/casos))' \
  --eval "(handler-bind ((warning (function muffle-warning)))
            (load \"$ARCHIVO\"))" \
  --eval "(load \"$AQUI/banco.lisp\")" \
  --eval "(banco:probar \"$QUE\" #p\"$SALIDA\")" \
  --quit
