#!/bin/sh
# Convierte los datos de una hoja de calculo o de unos CSV en un archivo de
# datos de una situacion propia, listo para generar con el.
#
#   ./importar.sh ARCHIVO.lisp NOMBRE-SITUACION TABLA [TABLA ...]
#
# Cada TABLA es un .csv (una coleccion, la que se llama como el archivo) o
# un .xlsx (una coleccion por hoja, la que se llama como la hoja). La
# primera fila de cada tabla son las cabeceras: el nombre del campo o lo que
# dice su :etiqueta. Una tabla u hoja llamada "parametros" da los valores
# de los parametros de entrada (parametro en la primera columna, valor en la
# segunda).
#
# Ejemplo, desde tutoriales/situaciones/:
#   ./importar.sh leccion-4.lisp carga profesores.csv asignaciones.csv
#   ./generar.sh leccion-4.lisp carga salida/carga-datos.json
#
# El resultado queda en ./salida/NOMBRE-SITUACION-datos.json, en la carpeta
# desde donde se llama. Si las tablas tienen errores, se dicen todos (con
# archivo, fila y columna), no se escribe nada y el guion termina con
# codigo 1.
set -e
if [ $# -lt 3 ]; then
  sed -n '2,13p' "$0" | sed 's/^# \{0,1\}//' >&2
  exit 2
fi
AQUI="$(cd "$(dirname "$0")" && pwd)"
HORARIO="$(cd "$AQUI/../.." && pwd)"
ARCHIVO="$(realpath "$1")"
SITUACION="$2"
shift 2
# Solo Lisp cambia de carpeta (en un subshell): las rutas de las tablas
# siguen valiendo tal como se escribieron.
for TABLA in "$@"; do
  [ -e "$TABLA" ] || { echo "No existe: $TABLA" >&2; exit 1; }
done
SALIDA="$(pwd)/salida"
mkdir -p "$SALIDA"
ESQUEMA="$(mktemp "${TMPDIR:-/tmp}/esquema-XXXXXX.json")"
trap 'rm -f "$ESQUEMA"' EXIT
# 1. Lisp lee la descripcion y escribe su esquema: que colecciones y campos
#    viajan, con sus etiquetas y tipos, y la huella.
(cd "$HORARIO" && sbcl --noinform --disable-debugger --no-userinit \
  --eval '(require :asdf)' \
  --eval '(asdf:initialize-source-registry
            (list :source-registry (list :directory (uiop:getcwd))
                  :inherit-configuration))' \
  --eval '(handler-bind ((warning (function muffle-warning)))
            (asdf:load-system :situacion/demostracion))' \
  --eval "(handler-case
            (progn
              (load \"$ARCHIVO\")
              (situacion.demostracion:escribir-esquema-de-datos
                (symbol-value (find-symbol (string-upcase \"$SITUACION\") :situacion.casos))
                #p\"$ESQUEMA\"))
            (error (e)
              (format *error-output* \"~&~%ERROR en la descripcion:~%~a~%\" e)
              (uiop:quit 1)))" \
  --quit >/dev/null)
# 2. Python lee las tablas y escribe el formato neutral.
python3 "$HORARIO/materializador/importar_tabla.py" \
  "$ESQUEMA" "$SALIDA/$SITUACION-datos.json" "$@"
