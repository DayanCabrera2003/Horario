"""Prepara la descripcion que sale de la entrevista para exportarla.

Una sola responsabilidad: tomar el (defsituacion ...) que escribio la
entrevista y dejarlo listo para tutoriales/situaciones/generar.sh:

- en el paquete de los casos, donde estan las macros del lenguaje;
- con (:crece) en cada lista que tiene clave, para que en el Excel y en la
  pagina se puedan anadir filas (la entrevista entiende la estructura, no
  trae los datos: sin esto las tablas saldrian vacias y cerradas);
- con unos datos vacios, que es lo que pide generar.sh.

Uso: python3 preparar_exportacion.py ENTRADA.lisp SALIDA.lisp
Escribe en la salida estandar el nombre de la situacion, que es el segundo
argumento de generar.sh (el tercero es siempre datos-vacios).
"""

import re
import sys


def preparar(texto):
    """(texto listo para exportar, nombre de la situacion)."""
    nombre = re.search(r'\(defsituacion\s+([^\s()]+)', texto)
    if not nombre:
        raise SystemExit('No hay ninguna forma (defsituacion NOMBRE ...)')
    # Las listas con clave (las de resumen llevan :una-sola-fila y no crecen).
    texto = re.sub(r'^(\s*)\(:clave ([^)]*)\)', r'\1(:clave \2)\n\1(:crece)', texto, flags=re.M)
    return ('(in-package #:situacion.casos)\n\n%s\n\n(defparameter datos-vacios nil)\n' % texto.strip(),
            nombre.group(1))


if __name__ == '__main__':
    texto, nombre = preparar(open(sys.argv[1], encoding='utf-8').read())
    with open(sys.argv[2], 'w', encoding='utf-8') as f:
        f.write(texto)
    print(nombre)
