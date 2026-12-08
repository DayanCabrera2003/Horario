"""Devuelve los datos de un libro editado, en el formato neutral.

Quien trabaja en el libro generado escribe datos en el: una tutoria, una
fila nueva, un turno en la rejilla, el tope en la hoja de parametros. Este
programa los saca y los escribe en un archivo de datos que se puede llevar a
otro documento: con el se genera la pagina (o un libro nuevo), con
tutoriales/situaciones/generar.sh o con lo que use el formato neutral.

El libro basta solo. La arquitectura de Excel le pone una hoja oculta que
dice donde esta cada dato (excel/devolucion.lisp, materializar.py); aqui se
busca esa hoja por la marca de su primera celda, se lee cada dato donde ella
dice y se escribe como lo representa el lenguaje:

  - un numero tecleado, como numero;
  - una fecha tecleada (Excel la guarda como numero de serie), como
    "AAAA-MM-DD" si el campo es de fecha;
  - una hora, como "HH:MM";
  - un VERDADERO o FALSO, como "si" o "no";
  - una celda vacia, como null.

De una coleccion que crece se leen todas sus filas, las de reserva
incluidas, y se quedan las que tienen algo escrito; de una que no crece,
exactamente las que traia. Si en una celda de entrada alguien escribio una
formula, se lee su ultimo valor calculado; si el libro nunca se abrio con
una hoja de calculo y no hay valor calculado, se dice y no se escribe nada.

Uso:
    python3 devolver_datos.py <libro.xlsx> <datos.json>
"""

import datetime
import json
import sys
from pathlib import Path

from openpyxl import load_workbook

MARCA = "datos-de-situacion"

# El dia cero de los numeros de serie de fecha, tal como lo cuentan Excel y
# LibreOffice (con el falso 29 de febrero de 1900 ya descontado).
EPOCA = datetime.datetime(1899, 12, 30)


class LibroSinDevolucion(ValueError):
    """El libro no lleva la hoja oculta de la devolucion, o esta rota."""


class FormulaSinCalcular(ValueError):
    """Una celda de entrada lleva una formula que nunca se calculo."""


def descripcion_del_libro(libro):
    """La descripcion de donde esta cada dato: el JSON de la hoja oculta.

    La hoja se busca por la marca de su A1, no por su nombre."""
    for hoja in libro.worksheets:
        if hoja["A1"].value == MARCA:
            trozos = []
            fila = 2
            while hoja.cell(row=fila, column=1).value not in (None, ""):
                trozos.append(str(hoja.cell(row=fila, column=1).value))
                fila += 1
            try:
                return json.loads("".join(trozos))
            except ValueError as e:
                raise LibroSinDevolucion(
                    "La hoja oculta {!r} esta rota: {}".format(hoja.title, e))
    raise LibroSinDevolucion(
        "Este libro no lleva la hoja que dice donde estan sus datos. O no lo "
        "genero el sistema, o se genero antes de que pudiera devolverlos, o "
        "en el no se escribe nada.")


def numero(x):
    """X como entero si no tiene parte decimal: 6.0 es 6, como en el
    lenguaje."""
    if isinstance(x, float) and x.is_integer() and abs(x) < 1e15:
        return int(x)
    return x


def como_fecha(valor):
    """Una fecha tecleada como "AAAA-MM-DD". Un numero de serie se convierte;
    un texto se deja como esta (el lenguaje juzga su forma)."""
    if isinstance(valor, datetime.datetime):
        return valor.strftime("%Y-%m-%d")
    if isinstance(valor, datetime.date):
        return valor.isoformat()
    if isinstance(valor, (int, float)) and not isinstance(valor, bool):
        return (EPOCA + datetime.timedelta(days=int(valor))).strftime("%Y-%m-%d")
    return valor


def como_hora(valor):
    """Una hora tecleada como "HH:MM". Una fraccion de dia se redondea al
    minuto; un texto se deja como esta."""
    if isinstance(valor, datetime.datetime):
        valor = valor.time()
    if isinstance(valor, datetime.time):
        return "{:02d}:{:02d}".format(valor.hour, valor.minute)
    if isinstance(valor, datetime.timedelta):
        valor = valor.total_seconds() / 86400
    if isinstance(valor, (int, float)) and not isinstance(valor, bool):
        minutos = int(round((valor % 1) * 24 * 60)) % (24 * 60)
        return "{:02d}:{:02d}".format(minutos // 60, minutos % 60)
    return valor


def valor_neutral(valor, tipo):
    """VALOR, como lo leyo openpyxl, como valor del formato neutral."""
    if valor is None or (isinstance(valor, str) and valor == ""):
        return None
    if isinstance(valor, bool):
        return "si" if valor else "no"
    if tipo == "fecha":
        return como_fecha(valor)
    if tipo == "hora":
        return como_hora(valor)
    if isinstance(valor, datetime.datetime):
        # Una fecha tecleada en un campo que no es de fecha se escribe como
        # fecha, que es lo que se ve en la celda.
        if valor.time() == datetime.time(0, 0):
            return valor.strftime("%Y-%m-%d")
        return valor.strftime("%Y-%m-%d %H:%M")
    if isinstance(valor, (datetime.date, datetime.time)):
        return valor.isoformat()
    if isinstance(valor, (int, float)):
        return numero(valor)
    return str(valor)


class Lector:
    """Lee celdas del libro con su ultimo valor calculado, y avisa si una
    celda es una formula que nunca se calculo."""

    def __init__(self, ruta):
        self.valores = load_workbook(ruta, data_only=True)
        self.formulas = load_workbook(ruta, data_only=False)

    def celda(self, hoja, coordenada):
        valor = self.valores[hoja][coordenada].value
        if valor is None:
            escrito = self.formulas[hoja][coordenada].value
            if isinstance(escrito, str) and escrito.startswith("="):
                raise FormulaSinCalcular(
                    "En {}!{} hay una formula ({}) que nunca se calculo: abre el "
                    "libro con una hoja de calculo, guardalo y vuelve a "
                    "intentarlo.".format(hoja, coordenada, escrito))
        return valor


def leer_fila(lector, coleccion, indice):
    """La fila INDICE (desde 0) de COLECCION, como objeto campo -> valor."""
    numero_de_fila = coleccion["fila_primera"] + indice
    fila = {}
    for campo in coleccion["campos"]:
        rejilla = campo.get("rejilla")
        if rejilla is not None:
            # El dato vive en la rejilla: la columna de la hoja de datos solo
            # lo copia.
            casilla = rejilla[indice] if indice < len(rejilla) else None
            crudo = lector.celda(casilla["hoja"], casilla["celda"]) if casilla else None
        else:
            crudo = lector.celda(coleccion["hoja"],
                                 "{}{}".format(campo["columna"], numero_de_fila))
        fila[campo["campo"]] = valor_neutral(crudo, campo["tipo"])
    return fila


def leer_coleccion(lector, coleccion):
    """Las filas de COLECCION en el orden del libro."""
    if not coleccion["crece"]:
        return [leer_fila(lector, coleccion, i) for i in range(coleccion["filas"])]
    filas = (leer_fila(lector, coleccion, i) for i in range(coleccion["capacidad"]))
    return [f for f in filas if any(v is not None for v in f.values())]


def devolver(ruta):
    """Los datos del libro RUTA, como objeto del formato neutral."""
    lector = Lector(ruta)
    descripcion = descripcion_del_libro(lector.valores)
    return {
        "formato": descripcion["formato"],
        "version": descripcion["version"],
        "situacion": descripcion["situacion"],
        "huella": descripcion["huella"],
        "parametros": {
            p["parametro"]: valor_neutral(lector.celda(p["hoja"], p["celda"]), p["tipo"])
            for p in descripcion["parametros"]
        },
        "colecciones": {
            c["coleccion"]: leer_coleccion(lector, c) for c in descripcion["colecciones"]
        },
    }


def escribir(datos, destino):
    """Escribe DATOS en DESTINO como JSON legible, una fila por linea."""
    lineas = ["{"]
    for clave in ("formato", "version", "situacion", "huella", "parametros"):
        lineas.append("  {}: {},".format(json.dumps(clave),
                                         json.dumps(datos[clave], ensure_ascii=False)))
    lineas.append('  "colecciones": {')
    colecciones = list(datos["colecciones"].items())
    for i, (nombre, filas) in enumerate(colecciones):
        cierre = "," if i < len(colecciones) - 1 else ""
        if not filas:
            lineas.append("    {}: []{}".format(json.dumps(nombre, ensure_ascii=False), cierre))
            continue
        lineas.append("    {}: [".format(json.dumps(nombre, ensure_ascii=False)))
        for j, fila in enumerate(filas):
            lineas.append("      {}{}".format(json.dumps(fila, ensure_ascii=False),
                                              "," if j < len(filas) - 1 else ""))
        lineas.append("    ]{}".format(cierre))
    lineas.append("  }")
    lineas.append("}")
    Path(destino).write_text("\n".join(lineas) + "\n", encoding="utf-8")


def main(argv):
    if len(argv) != 3:
        print(__doc__)
        return 2
    try:
        datos = devolver(argv[1])
    except (LibroSinDevolucion, FormulaSinCalcular) as e:
        print("No se pueden devolver los datos de {}: {}".format(argv[1], e))
        return 1
    escribir(datos, argv[2])
    filas = sum(len(f) for f in datos["colecciones"].values())
    print("Escrito {} ({} filas, {} parametros)".format(argv[2], filas, len(datos["parametros"])))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
