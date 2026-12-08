"""Comprueba que un libro editado devuelve lo que se escribio en el.

Es la mitad de hoja de calculo de la prueba de portabilidad
(./demostrar-portabilidad.sh). Con un libro recien generado, los datos con
que se genero y las ediciones que eligio ediciones_portabilidad.py:

  1. El libro sin tocar tiene que devolver exactamente los datos originales.
  2. Se escriben las ediciones con openpyxl, con los tipos de verdad: una
     fecha como fecha, una hora como hora, un numero como numero, un "si" o
     "no" como VERDADERO o FALSO; en la casilla de la rejilla si el campo se
     escribe en una rejilla de entrada; una fila nueva en la primera fila de
     reserva. Se devuelven los datos y tienen que ser los esperados.
  3. El libro editado pasa por LibreOffice, como si alguien lo hubiera
     abierto y guardado, y se vuelve a devolver: tiene que dar lo mismo. Asi
     se comprueba tambien que la hoja oculta sobrevive a una hoja de calculo
     real.

Los datos del paso 3 se escriben en DEVUELTO: con ellos la pagina carga lo
que salio del libro y se regenera todo.

Uso:
    python3 sonda_devolucion.py <libro.xlsx> <datos.json> <ediciones.json> <devuelto.json>
"""

import datetime
import json
import shutil
import sys
import tempfile
from pathlib import Path

from openpyxl import load_workbook

from devolver_datos import descripcion_del_libro, devolver, escribir
from ediciones_portabilidad import canonico, celda_de
from verificar import recalcular_con_libreoffice


def valor_tecleado(valor, tipo):
    """VALOR como lo teclearia alguien en la celda: con el tipo de la hoja de
    calculo y no como texto."""
    if valor is None:
        return None
    if tipo == "fecha":
        return datetime.date.fromisoformat(valor)
    if tipo == "hora":
        h, m = (int(x) for x in valor.split(":"))
        return datetime.time(h, m)
    if tipo == "booleano" and valor in ("si", "no"):
        return valor == "si"
    return valor


def escribir_ediciones(libro_origen, ediciones, destino):
    """Escribe EDICIONES en una copia del libro LIBRO_ORIGEN, en DESTINO."""
    libro = load_workbook(libro_origen)
    descripcion = descripcion_del_libro(libro)
    colecciones = {c["coleccion"]: c for c in descripcion["colecciones"]}
    for cambio in ediciones["cambios"]:
        coleccion = colecciones[cambio["coleccion"]]
        campo = next(c for c in coleccion["campos"] if c["campo"] == cambio["campo"])
        hoja, celda = celda_de(coleccion, campo, cambio["fila"])
        libro[hoja][celda].value = valor_tecleado(cambio["valor"], cambio["tipo"])
    for nueva in ediciones["nuevas"]:
        coleccion = colecciones[nueva["coleccion"]]
        for campo in coleccion["campos"]:
            hoja, celda = celda_de(coleccion, campo, coleccion["filas"])
            libro[hoja][celda].value = valor_tecleado(nueva["valores"][campo["campo"]],
                                                      campo["tipo"])
    for p in descripcion["parametros"]:
        cambio = ediciones["parametros"].get(p["parametro"])
        if cambio:
            libro[p["hoja"]][p["celda"]].value = valor_tecleado(cambio["valor"], cambio["tipo"])
    libro.save(destino)


def diferencias(obtenido, esperado, ordenes):
    """Lo que difiere entre dos archivos de datos, en palabras; [] si nada."""
    a, b = canonico(obtenido, ordenes), canonico(esperado, ordenes)
    salida = []
    for clave in ("huella", "parametros"):
        if a.get(clave) != b.get(clave):
            salida.append("{}: {!r} y no {!r}".format(clave, a.get(clave), b.get(clave)))
    for nombre, filas in b["colecciones"].items():
        otras = a["colecciones"].get(nombre)
        if otras is None:
            salida.append("falta la coleccion {}".format(nombre))
        elif len(otras) != len(filas):
            salida.append("{}: {} filas y no {}".format(nombre, len(otras), len(filas)))
        else:
            for i, (x, y) in enumerate(zip(otras, filas)):
                if x != y:
                    salida.append("{}[{}]: {} y no {}".format(
                        nombre, i, json.dumps(x, ensure_ascii=False),
                        json.dumps(y, ensure_ascii=False)))
    return salida


def main(argv):
    if len(argv) != 5:
        print(__doc__)
        return 2
    libro, datos, ediciones_ruta, devuelto = argv[1:]
    nombre = Path(libro).name
    original = json.loads(Path(datos).read_text(encoding="utf-8"))
    ediciones = json.loads(Path(ediciones_ruta).read_text(encoding="utf-8"))
    ordenes = ediciones["ordenes"]
    fallos = []

    fallos += ["sin editar: " + d for d in diferencias(devolver(libro), original, ordenes)]

    temporal = Path(tempfile.mkdtemp(prefix="situacion-devolucion-"))
    try:
        editado = temporal / nombre
        escribir_ediciones(libro, ediciones, editado)
        fallos += ["editado: " + d
                   for d in diferencias(devolver(editado), ediciones["esperado"], ordenes)]
        guardado, otro = recalcular_con_libreoffice(editado)
        try:
            tras_libreoffice = devolver(guardado)
        finally:
            shutil.rmtree(otro, ignore_errors=True)
        fallos += ["tras LibreOffice: " + d
                   for d in diferencias(tras_libreoffice, ediciones["esperado"], ordenes)]
        escribir(tras_libreoffice, devuelto)
    finally:
        shutil.rmtree(temporal, ignore_errors=True)

    resumen = "{} cambios, {} filas nuevas, {} parametros".format(
        len(ediciones["cambios"]), len(ediciones["nuevas"]), len(ediciones["parametros"]))
    if fallos:
        print("FALLA  {}: {}".format(nombre, "; ".join(fallos[:6])))
        return 1
    print("  ok   {}: devuelve los datos sin editar, editado ({}) y tras LibreOffice"
          .format(nombre, resumen))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
