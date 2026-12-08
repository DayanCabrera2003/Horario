"""Leer las hojas de un .xlsx como Tablas, una por hoja.

Se leen los valores, no las formulas: si alguien calculo una columna con
una formula, lo que cuenta es lo que da. openpyxl solo conoce ese valor si
el libro se guardo con una hoja de calculo, que es la que lo calcula; si
una celda tiene formula y no tiene valor guardado (un libro escrito por un
programa y nunca abierto), se dice en vez de tomarla por vacia.

Las hojas ocultas se saltan: en un libro de verdad suelen ser listas
auxiliares, no datos. Se avisa de cada una.
"""

from pathlib import Path

from openpyxl import load_workbook
from openpyxl.utils import get_column_letter

from .problemas import ErrorDeImportacion, Lugar
from .tabla import Celda, Tabla, vacio


def leer_xlsx(ruta, informe):
    """Las Tablas de las hojas visibles del libro de RUTA, en su orden."""
    ruta = Path(ruta)
    try:
        valores = load_workbook(ruta, data_only=True)
        formulas = load_workbook(ruta, data_only=False)
    except Exception as e:  # openpyxl lanza varias clases segun el destrozo
        raise ErrorDeImportacion(["{}: no se puede abrir como libro .xlsx ({})"
                                  .format(ruta.name, e)])
    tablas = []
    try:
        for hoja in valores.worksheets:
            lugar = Lugar(archivo=ruta.name, hoja=hoja.title)
            if hoja.sheet_state != "visible":
                informe.aviso(lugar, "hoja oculta, no se lee")
                continue
            tablas.append(leer_hoja(hoja, formulas[hoja.title], lugar, informe))
    finally:
        valores.close()
        formulas.close()
    return tablas


def leer_hoja(hoja, hoja_con_formulas, lugar, informe):
    """La Tabla de una hoja. HOJA_CON_FORMULAS es la misma hoja leida sin
    valores calculados, para reconocer una formula que no tiene valor."""
    tabla = Tabla(nombre=hoja.title, lugar=lugar)
    # iter_rows empieza en la fila 1 aunque las primeras esten vacias, asi
    # que el numero que se cuenta es el que ve quien abre la hoja.
    for numero, fila in enumerate(hoja.iter_rows(values_only=True), start=1):
        if all(vacio(v) for v in fila):
            continue
        celdas = []
        for i, valor in enumerate(fila):
            sitio = lugar.en_fila(numero).en_columna(get_column_letter(i + 1), None)
            original = (hoja_con_formulas.cell(row=numero, column=i + 1).value
                        if valor is None else None)
            if isinstance(original, str) and original.startswith("="):
                informe.error(sitio, "tiene una formula sin valor calculado; abra el "
                                     "libro con una hoja de calculo y guardelo")
            celdas.append(Celda(valor, sitio))
        if not tabla.cabeceras:
            tabla.cabeceras = celdas
        else:
            tabla.filas.append((numero, celdas))
    return tabla
