"""Convertir una celda al tipo que declara un campo o un parametro.

El destino es como el lenguaje representa cada valor en el nucleo, que es
tambien como lo escribe el formato neutral: un numero es un numero, una
fecha la cadena "AAAA-MM-DD", una hora "HH:MM", un booleano "si" o "no", y
una celda vacia es None (null).

Lo que llega puede ser una cadena (de un CSV, o de una celda de texto de un
libro) o un valor que la hoja de calculo ya tipo: un entero, un decimal,
una fecha, una hora, un VERDADERO. Se aceptan las escrituras habituales en
una hoja en espanol: coma decimal ("4,5"), fecha dia/mes/ano, "si" con o
sin tilde. Lo que no encaja no se adivina: se rechaza con un ValueError que
dice que se esperaba, y quien llama le pone el lugar.
"""

import datetime
import re

from openpyxl.utils.datetime import from_excel

from .nombres import normalizar
from .tabla import vacio

# Cifras significativas con que se escribe un decimal que viene de una hoja
# de calculo: las de un doble, sin el ruido de la ultima (0.1 + 0.2 da
# 0.30000000000000004 y en la hoja se ve 0.3).
CIFRAS = 15

VERDADEROS = {"si", "s", "verdadero", "true", "cierto", "1", "x"}
FALSOS = {"no", "n", "falso", "false", "0"}


def convertir(valor, tipo):
    """VALOR convertido a TIPO ("texto", "entero", "numero", "fecha", "hora"
    o "booleano"), o None si esta vacio. ValueError si no encaja."""
    if vacio(valor):
        return None
    if isinstance(valor, str):
        valor = valor.strip()
    conversor = CONVERSORES.get(tipo)
    if conversor is None:
        raise ValueError('el tipo "{}" no se sabe importar'.format(tipo))
    return conversor(valor)


def a_texto(valor):
    """Un texto. Un numero que la hoja de calculo guardo como tal (un codigo
    de grupo 111) se escribe como lo veria el usuario, sin ".0"."""
    if isinstance(valor, bool):
        return "si" if valor else "no"
    if isinstance(valor, float) and valor.is_integer():
        return str(int(valor))
    if isinstance(valor, datetime.datetime):
        return valor.date().isoformat() if valor.time() == datetime.time() else valor.isoformat(" ")
    if isinstance(valor, (datetime.date, datetime.time)):
        return valor.isoformat()
    return str(valor)


def numero_de_cadena(texto):
    """Un numero escrito como texto, con punto o con coma decimal."""
    limpio = texto.replace(" ", "").replace(" ", "")
    if "," in limpio and "." not in limpio:
        limpio = limpio.replace(",", ".")
    if not re.fullmatch(r"[+-]?(\d+(\.\d*)?|\.\d+)", limpio):
        raise ValueError
    return float(limpio)


def a_numero(valor):
    """Un numero: entero si no tiene parte decimal, decimal si la tiene."""
    if isinstance(valor, bool):
        raise ValueError("se esperaba un numero")
    if isinstance(valor, int):
        return valor
    if isinstance(valor, float):
        x = valor
    elif isinstance(valor, str):
        try:
            x = numero_de_cadena(valor)
        except ValueError:
            raise ValueError("se esperaba un numero") from None
    else:
        raise ValueError("se esperaba un numero")
    x = float("{:.{}g}".format(x, CIFRAS))
    return int(x) if x.is_integer() else x


def a_entero(valor):
    """Un entero. Se acepta 6.0 (la hoja de calculo no distingue), no 6.5."""
    try:
        x = a_numero(valor)
    except ValueError:
        raise ValueError("se esperaba un numero entero") from None
    if not isinstance(x, int):
        raise ValueError("se esperaba un numero entero, sin decimales")
    return x


def a_fecha(valor):
    """Una fecha como "AAAA-MM-DD". De texto se acepta AAAA-MM-DD, AAAA/MM/DD
    y DD/MM/AAAA (o con guiones); un numero solo si viene de un libro, donde
    es el numero de serie con que la hoja guarda las fechas."""
    if isinstance(valor, datetime.datetime):
        return valor.date().isoformat()
    if isinstance(valor, datetime.date):
        return valor.isoformat()
    if isinstance(valor, (int, float)) and not isinstance(valor, bool):
        return from_excel(valor).date().isoformat()
    if isinstance(valor, str):
        for formato in ("%Y-%m-%d", "%Y/%m/%d", "%d/%m/%Y", "%d-%m-%Y"):
            try:
                return datetime.datetime.strptime(valor, formato).date().isoformat()
            except ValueError:
                pass
    raise ValueError("se esperaba una fecha (AAAA-MM-DD o DD/MM/AAAA)")


def a_hora(valor):
    """Una hora como "HH:MM". De texto, H:MM o HH:MM, con ":00" de segundos
    o sin ellos; de un libro, una hora, o la fraccion del dia con que la
    hoja guarda las horas."""
    if isinstance(valor, datetime.datetime):
        valor = valor.time()
    if isinstance(valor, float) and 0 <= valor < 1:
        minutos = round(valor * 24 * 60)
        valor = datetime.time(minutos // 60 % 24, minutos % 60)
    if isinstance(valor, datetime.time):
        if valor.second or valor.microsecond:
            raise ValueError("se esperaba una hora en minutos exactos (HH:MM)")
        return "{:02d}:{:02d}".format(valor.hour, valor.minute)
    if isinstance(valor, str):
        m = re.fullmatch(r"(\d{1,2}):(\d{2})(:00)?", valor)
        if m and int(m.group(1)) < 24 and int(m.group(2)) < 60:
            return "{:02d}:{}".format(int(m.group(1)), m.group(2))
    raise ValueError("se esperaba una hora (HH:MM)")


def a_booleano(valor):
    """"si" o "no". Se aceptan si/no (con o sin tilde), verdadero/falso,
    true/false, 1/0 y una x para marcar; y el VERDADERO/FALSO de un libro."""
    if isinstance(valor, bool):
        return "si" if valor else "no"
    if isinstance(valor, (int, float)) and valor in (0, 1):
        return "si" if valor else "no"
    forma = normalizar(valor) if isinstance(valor, str) else None
    if forma in VERDADEROS:
        return "si"
    if forma in FALSOS:
        return "no"
    raise ValueError('se esperaba "si" o "no"')


CONVERSORES = {
    "texto": a_texto,
    "entero": a_entero,
    "numero": a_numero,
    "fecha": a_fecha,
    "hora": a_hora,
    "booleano": a_booleano,
}
