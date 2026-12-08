"""Elige unas ediciones como las de un usuario, para la ida y vuelta.

La prueba de portabilidad (./demostrar-portabilidad.sh) edita un libro y una
pagina generados, les pide sus datos de vuelta y comprueba que traen lo que
se escribio. Este programa decide QUE se escribe, a partir de los datos con
que se genero (el archivo neutral que escribe Lisp) y de la descripcion que
el libro lleva dentro (su hoja oculta, excel/devolucion.lisp):

  - en la primera fila de cada coleccion, hasta tres campos de entrada, de
    tipos distintos si los hay: un numero, una fecha, una hora, un "si" o
    "no", o un valor de un desplegable sacado de la propia lista del libro;
  - en la segunda fila, se vacia un campo de entrada que tenga algo;
  - a cada coleccion que crece se le anade una fila completa, con una clave
    que no tiene ninguna otra;
  - cada parametro de entrada cambia de valor.

No se tocan los campos del orden de una coleccion: cambiarlos movera la fila,
y la prueba la busca por su posicion. Y escribe tambien el resultado
esperado: los datos originales con esas ediciones, calculado aqui y no
leido de ningun documento.

Aqui esta tambien CANONICO, la forma de comparar dos archivos de datos que
usan las sondas: en una coleccion con orden declarado, la pagina coloca una
fila nueva en su sitio y el libro la deja al final, y las dos cosas son lo
mismo (al regenerar, el nucleo ordena).

Uso:
    python3 ediciones_portabilidad.py <datos.json> <libro.xlsx> <ediciones.json>
"""

import copy
import datetime
import json
import sys
from pathlib import Path

from openpyxl import load_workbook
from openpyxl.utils import range_boundaries

from devolver_datos import descripcion_del_libro, numero


def canonico(datos, ordenes):
    """DATOS (un archivo neutral ya leido) en forma comparable: los numeros
    enteros como enteros y, en cada coleccion de ORDENES (nombre -> lista de
    campos del orden, no vacia), las filas ordenadas por su texto."""
    def limpio(v):
        return numero(v) if isinstance(v, float) else v

    salida = {k: v for k, v in datos.items() if k not in ("parametros", "colecciones")}
    salida["parametros"] = {k: limpio(v) for k, v in datos.get("parametros", {}).items()}
    salida["colecciones"] = {}
    for nombre, filas in datos.get("colecciones", {}).items():
        filas = [{k: limpio(v) for k, v in f.items()} for f in filas]
        if ordenes.get(nombre):
            filas = sorted(filas, key=lambda f: json.dumps(f, sort_keys=True, ensure_ascii=False))
        salida["colecciones"][nombre] = filas
    return salida


def ordenes_de(descripcion):
    """El orden declarado de cada coleccion de la descripcion del libro."""
    return {c["coleccion"]: c["orden"] for c in descripcion["colecciones"] if c["orden"]}


def lista_del_desplegable(libro, hoja, celda):
    """Los valores del desplegable que cubre HOJA!CELDA, leidos de la hoja
    de listas a la que apunta, o [] si la celda no tiene desplegable."""
    for dv in libro[hoja].data_validations.dataValidation:
        if dv.type != "list" or not dv.formula1 or celda not in dv.sqref:
            continue
        formula = dv.formula1.lstrip("=")
        if "!" not in formula:
            continue
        nombre, rango = formula.rsplit("!", 1)
        nombre = nombre.strip("'").replace("''", "'")
        minc, minr, maxc, maxr = range_boundaries(rango.replace("$", ""))
        valores = []
        for fila in libro[nombre].iter_rows(min_row=minr, max_row=maxr,
                                            min_col=minc, max_col=maxc, values_only=True):
            valores.extend(v for v in fila if v not in (None, ""))
        return valores
    return []


def otra_fecha(valor):
    try:
        dia = datetime.date.fromisoformat(valor)
    except (TypeError, ValueError):
        return "2026-11-15"
    return (dia + datetime.timedelta(days=1)).isoformat()


def otra_hora(valor):
    try:
        h, m = (int(x) for x in str(valor).split(":"))
    except ValueError:
        return "10:30"
    minutos = (h * 60 + m + 30) % (24 * 60)
    return "{:02d}:{:02d}".format(minutos // 60, minutos % 60)


def otro_valor(valor, tipo, lista):
    """Un valor distinto de VALOR para un campo de TIPO. Si el campo tiene
    desplegable (LISTA), uno de la lista."""
    if lista:
        distintos = [v for v in lista if v != valor]
        return numero(distintos[0]) if distintos else numero(lista[0])
    if tipo == "entero":
        return (valor + 1) if isinstance(valor, int) else 7
    if tipo == "numero":
        return numero(valor + 0.5) if isinstance(valor, (int, float)) else 7.5
    if tipo == "fecha":
        return otra_fecha(valor)
    if tipo == "hora":
        return otra_hora(valor)
    if tipo == "booleano":
        return "no" if valor == "si" else "si"
    return "Editado" if valor != "Editado" else "Editado otra vez"


def celda_de(coleccion, campo, indice):
    """(HOJA, CELDA) donde vive CAMPO en la fila INDICE: la casilla de la
    rejilla si se escribe en una rejilla de entrada."""
    if campo.get("rejilla") is not None:
        casilla = campo["rejilla"][indice]
        return casilla["hoja"], casilla["celda"]
    return coleccion["hoja"], "{}{}".format(campo["columna"], coleccion["fila_primera"] + indice)


def editables(coleccion):
    """Los campos de entrada de COLECCION que no estan en su orden."""
    return [c for c in coleccion["campos"]
            if c["rol"] == "entrada" and c["campo"] not in coleccion["orden"]]


def por_variedad(campos):
    """CAMPOS con los de tipos distintos primero: asi tres cambios tocan un
    numero, una fecha y un booleano si los hay, y no tres textos."""
    vistos, primero, despues = set(), [], []
    for c in campos:
        (despues if c["tipo"] in vistos else primero).append(c)
        vistos.add(c["tipo"])
    return primero + despues


def fila_nueva(libro, coleccion, filas):
    """Una fila completa para anadir a COLECCION, con una clave que no tiene
    ninguna de FILAS. Toma como modelo la ultima fila, si la hay."""
    modelo = dict(filas[-1]) if filas else {}
    hoja, primera = coleccion["hoja"], coleccion["fila_primera"]
    nueva = {}
    for campo in coleccion["campos"]:
        celda = "{}{}".format(campo["columna"], primera + len(filas))
        lista = lista_del_desplegable(libro, hoja, celda)
        valor = modelo.get(campo["campo"])
        # Con desplegable, un valor de su lista: el de la fila modelo puede
        # estar fuera de ella, y un desplegable que bloquea no lo admite.
        if valor is None or (lista and valor not in lista):
            valor = otro_valor(None, campo["tipo"], lista)
        nueva[campo["campo"]] = valor
    # La clave (o el primer campo, si no la declara) se cambia hasta que no
    # la tenga ninguna fila.
    clave = coleccion["clave"] or [coleccion["campos"][0]["campo"]]
    cambia = next(c for c in coleccion["campos"] if c["campo"] == clave[0])
    existentes = {tuple(f.get(k) for k in clave) for f in filas}
    n = 1
    while tuple(nueva.get(k) for k in clave) in existentes:
        if cambia["tipo"] in ("entero", "numero"):
            nueva[cambia["campo"]] = max([f[cambia["campo"]] for f in filas
                                          if isinstance(f.get(cambia["campo"]), (int, float))]
                                         + [0]) + n
        elif cambia["tipo"] == "fecha":
            nueva[cambia["campo"]] = otra_fecha(nueva[cambia["campo"]])
        elif cambia["tipo"] == "hora":
            nueva[cambia["campo"]] = otra_hora(nueva[cambia["campo"]])
        else:
            nueva[cambia["campo"]] = "Nueva fila {}".format(n)
        n += 1
    return nueva


def elegir(original, ruta_libro):
    """Las ediciones para el libro RUTA_LIBRO y los datos ORIGINAL, y el
    resultado esperado."""
    libro = load_workbook(ruta_libro)
    descripcion = descripcion_del_libro(libro)
    cambios, nuevas, parametros = [], [], {}
    esperado = copy.deepcopy(original)
    for coleccion in descripcion["colecciones"]:
        nombre = coleccion["coleccion"]
        filas = original["colecciones"][nombre]
        candidatos = por_variedad(editables(coleccion))
        if filas:
            for campo in candidatos[:3]:
                hoja, celda = celda_de(coleccion, campo, 0)
                valor = otro_valor(filas[0][campo["campo"]], campo["tipo"],
                                   lista_del_desplegable(libro, hoja, celda))
                cambios.append({"coleccion": nombre, "fila": 0, "campo": campo["campo"],
                                "tipo": campo["tipo"], "valor": valor})
                esperado["colecciones"][nombre][0][campo["campo"]] = valor
        if len(filas) > 1:
            llenos = [c for c in candidatos if filas[1][c["campo"]] is not None]
            if llenos:
                campo = llenos[0]
                cambios.append({"coleccion": nombre, "fila": 1, "campo": campo["campo"],
                                "tipo": campo["tipo"], "valor": None})
                esperado["colecciones"][nombre][1][campo["campo"]] = None
        if coleccion["crece"]:
            nueva = fila_nueva(libro, coleccion, filas)
            nuevas.append({"coleccion": nombre, "valores": nueva,
                           "tipos": {c["campo"]: c["tipo"] for c in coleccion["campos"]}})
            esperado["colecciones"][nombre].append(nueva)
    for p in descripcion["parametros"]:
        valor = otro_valor(original["parametros"].get(p["parametro"]), p["tipo"], [])
        parametros[p["parametro"]] = {"tipo": p["tipo"], "valor": valor}
        esperado["parametros"][p["parametro"]] = valor
    return {"cambios": cambios, "nuevas": nuevas, "parametros": parametros,
            "ordenes": ordenes_de(descripcion), "esperado": esperado}


def main(argv):
    if len(argv) != 4:
        print(__doc__)
        return 2
    original = json.loads(Path(argv[1]).read_text(encoding="utf-8"))
    ediciones = elegir(original, argv[2])
    Path(argv[3]).write_text(json.dumps(ediciones, ensure_ascii=False, indent=1) + "\n",
                             encoding="utf-8")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
