#!/bin/sh
# Genera el texto, la pagina y el libro de una situacion propia.
#
#   ./generar.sh ARCHIVO.lisp NOMBRE-SITUACION NOMBRE-DATOS
#   ./generar.sh ARCHIVO.lisp NOMBRE-SITUACION ARCHIVO-DE-DATOS.json
#
# Ejemplo, desde tutoriales/situaciones/:
#   ./generar.sh leccion-1.lisp carga datos-de-carga
#   ./generar.sh leccion-4.lisp carga salida/carga-datos.json
#
# La segunda forma genera con los datos de un archivo en el formato neutral:
# el que descarga la pagina ("Descargar los datos") o el que devuelve el
# libro (materializador/devolver_datos.py). Asi el trabajo hecho en un
# documento pasa al otro. El archivo tiene que ser de esta descripcion: si
# no, se dice y no se genera nada.
#
# Funciona desde cualquier carpeta: el repositorio se encuentra a partir de
# donde esta este guion (dos carpetas mas arriba). Los resultados quedan en
# ./salida/, en la carpeta desde donde se llama.
set -e
AQUI="$(cd "$(dirname "$0")" && pwd)"
HORARIO="$(cd "$AQUI/../.." && pwd)"
ARCHIVO="$(realpath "$1")"
SALIDA="$(pwd)/salida/"
# Un archivo de datos se busca desde donde se llama, antes de cambiar de
# carpeta. Si no, el tercer argumento es el nombre de una variable de Lisp.
ARCHIVO_DATOS=""
case "$3" in
  *.json) ARCHIVO_DATOS="$(realpath "$3")" ;;
esac
mkdir -p "$SALIDA"
cd "$HORARIO"
# Si la descripcion tiene un error, se escribe solo el mensaje (sin la
# traza de SBCL) y el guion termina con codigo 1.
sbcl --noinform --disable-debugger --no-userinit \
  --eval '(require :asdf)' \
  --eval '(asdf:initialize-source-registry
            (list :source-registry (list :directory (uiop:getcwd))
                  :inherit-configuration))' \
  --eval '(handler-bind ((warning (function muffle-warning)))
            (asdf:load-system :situacion/demostracion))' \
  --eval "(handler-case
            (progn
              (load \"$ARCHIVO\")
              (let ((situacion.demostracion::+salida+ #p\"$SALIDA\")
                    (situacion (symbol-value (find-symbol (string-upcase \"$2\")
                                                          :situacion.casos))))
                (if (string= \"$ARCHIVO_DATOS\" \"\")
                    (situacion.demostracion:generar
                      situacion
                      (symbol-value (find-symbol (string-upcase \"$3\") :situacion.casos))
                      \"$2\")
                    (multiple-value-bind (datos con-parametros)
                        (portabilidad:leer-datos-neutrales situacion \"$ARCHIVO_DATOS\")
                      (situacion.demostracion:generar con-parametros datos \"$2\")))))
            ((or portabilidad:datos-ajenos portabilidad:json-mal-formado) (e)
              (format *error-output* \"~&~%ERROR en el archivo de datos:~%~a~%\" e)
              (uiop:quit 1))
            (error (e)
              (format *error-output* \"~&~%ERROR en la descripcion:~%~a~%\" e)
              (uiop:quit 1)))" \
  --quit
python3 materializador/materializar.py "$SALIDA/$2-plano.json" "$SALIDA/$2.xlsx"
# Los oraculos de verificacion no hacen falta para usar el resultado.
rm -f "$SALIDA/$2-plano.json" "$SALIDA/$2-esperado.json" \
      "$SALIDA/$2-cruces.json" "$SALIDA/$2-vistas.json"
