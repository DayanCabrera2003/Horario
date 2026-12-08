"""Convierte hojas de calculo o CSV en un archivo de datos de una situacion.

Quien ya tiene los datos en una hoja de calculo no tiene que reescribirlos
como (fila ...) en Lisp: los guarda como un .xlsx con una hoja por
coleccion, o como un .csv por coleccion, y este programa los pasa al
formato neutral, el mismo que devuelven el Excel y la pagina. Con ese
archivo se genera todo como siempre (tutoriales/situaciones/generar.sh).

Como conoce la situacion: por su esquema, un JSON que escribe la
demostracion (SITUACION.DEMOSTRACION:ESCRIBIR-ESQUEMA-DE-DATOS) con las
colecciones y campos que viajan, sus etiquetas, sus tipos, las claves, los
parametros de entrada y la huella. El guion tutoriales/situaciones/importar.sh
lo escribe y llama a este programa; no hace falta hacerlo a mano.

Las reglas de las tablas:

  - Cada CSV es una coleccion, la que se llama como el archivo; cada hoja
    visible de un .xlsx, la que se llama como la hoja. Vale el nombre de la
    coleccion o su etiqueta, sin distinguir mayusculas ni tildes.
  - La primera fila son las cabeceras: el nombre del campo o su etiqueta.
    Las columnas de campos calculados se saltan; una columna que no es
    nada es un error.
  - Una tabla (o una hoja) llamada "parametros" da los valores de los
    parametros de entrada: parametro en la primera columna, valor en la
    segunda. Sin ella valen los de la descripcion.

Uso:
    python3 importar_tabla.py ESQUEMA.json SALIDA.json TABLA [TABLA ...]

Sale con codigo 1, sin escribir nada, si hay algun error; los dice todos.
"""

import json
import sys
from pathlib import Path

from importacion.conversion import a_formato_neutral
from importacion.problemas import ErrorDeImportacion, Informe
from importacion.tabla_csv import leer_csv
from importacion.tabla_xlsx import leer_xlsx


def leer_tablas(rutas, informe):
    """Las Tablas de los archivos de RUTAS, en el orden dado."""
    tablas = []
    for ruta in map(Path, rutas):
        extension = ruta.suffix.lower()
        if not ruta.is_file():
            raise ErrorDeImportacion(["{}: no existe".format(ruta)])
        if extension == ".csv":
            tablas.append(leer_csv(ruta))
        elif extension in (".xlsx", ".xlsm"):
            tablas.extend(leer_xlsx(ruta, informe))
        else:
            raise ErrorDeImportacion(["{}: solo se leen .csv y .xlsx".format(ruta.name)])
    return tablas


def importar(esquema, rutas):
    """El arbol del formato neutral y el Informe de importar RUTAS segun
    ESQUEMA. Lanza ErrorDeImportacion si no se puede."""
    informe = Informe()
    tablas = leer_tablas(rutas, informe)
    return a_formato_neutral(esquema, tablas, informe), informe


def main(argv):
    if len(argv) < 4:
        print(__doc__.strip().split("Uso:")[1].strip(), file=sys.stderr)
        return 2
    esquema = json.loads(Path(argv[1]).read_text(encoding="utf-8"))
    salida = Path(argv[2])
    try:
        datos, informe = importar(esquema, argv[3:])
    except ErrorDeImportacion as e:
        print("No se importo nada. Hay que corregir:", file=sys.stderr)
        for error in e.errores:
            print("  - " + error, file=sys.stderr)
        return 1
    for aviso in informe.avisos:
        print("Aviso: " + aviso, file=sys.stderr)
    salida.write_text(json.dumps(datos, ensure_ascii=False, indent=2) + "\n",
                      encoding="utf-8")
    cuantas = ", ".join("{} {}".format(len(filas), nombre)
                        for nombre, filas in datos["colecciones"].items())
    print("Escrito {} ({})".format(salida, cuantas))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
