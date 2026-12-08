"""Leer un CSV como una Tabla.

Lo que se encuentra en la practica, y que hay que aceptar sin pedir nada:

  - UTF-8 con BOM (lo que escribe Excel con "CSV UTF-8") o sin el (lo que
    escriben LibreOffice y casi todo lo demas). Se lee con utf-8-sig, que
    quita el BOM si esta y no hace nada si no.
  - Separador coma (configuracion inglesa) o punto y coma (la espanola, en
    la que la coma es el separador decimal). Tambien tabulador. Se elige
    mirando la primera fila: el que mas aparece fuera de comillas.

Lo que no es UTF-8 se rechaza diciendolo: adivinar la codificacion acaba
cambiando una tilde por otra letra sin que nadie lo note.
"""

import csv
from pathlib import Path

from .problemas import ErrorDeImportacion, Lugar
from .tabla import Celda, Tabla, vacio

SEPARADORES = (",", ";", "\t")


def elegir_separador(primera_linea):
    """El separador mas frecuente fuera de comillas en PRIMERA_LINEA, o la
    coma si no hay ninguno (una tabla de una sola columna)."""
    cuentas = dict.fromkeys(SEPARADORES, 0)
    entre_comillas = False
    for caracter in primera_linea:
        if caracter == '"':
            entre_comillas = not entre_comillas
        elif not entre_comillas and caracter in cuentas:
            cuentas[caracter] += 1
    mejor = max(SEPARADORES, key=lambda s: cuentas[s])
    return mejor if cuentas[mejor] else ","


def leer_csv(ruta):
    """La Tabla del CSV de RUTA. Su nombre es el del archivo sin extension."""
    ruta = Path(ruta)
    try:
        texto = ruta.read_text(encoding="utf-8-sig")
    except UnicodeDecodeError as e:
        raise ErrorDeImportacion([
            "{}: no esta en UTF-8 (byte {} no valido). Guardelo como "
            "\"CSV UTF-8\" desde la hoja de calculo.".format(ruta.name, e.start)])
    lineas = texto.splitlines()
    primera = next((linea for linea in lineas if linea.strip()), "")
    separador = elegir_separador(primera)

    lugar = Lugar(archivo=ruta.name)
    tabla = Tabla(nombre=ruta.stem, lugar=lugar)
    lector = csv.reader(texto.splitlines(keepends=True), delimiter=separador)
    for registro in lector:
        # line_num es la ultima linea leida: la de este registro, salvo que
        # una celda entre comillas ocupe varias lineas.
        numero = lector.line_num
        if all(vacio(v) for v in registro):
            continue
        celdas = [Celda(valor, lugar.en_fila(numero).en_columna(str(i + 1), None))
                  for i, valor in enumerate(registro)]
        if not tabla.cabeceras:
            tabla.cabeceras = celdas
        else:
            tabla.filas.append((numero, celdas))
    return tabla
