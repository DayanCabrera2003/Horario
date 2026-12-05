"""Lectura de s-expresiones del lenguaje "situacion" desde Python.

Una sola responsabilidad: pasar texto Lisp a listas de Python y sacar de la
salida de un modelo la forma (defsituacion ...). No interpreta nada del
lenguaje; eso lo hace estructura.py.

Representacion: un simbolo es un str en minusculas, una cadena es Cadena,
un numero es int o float, una lista es list.
"""

import re


class Cadena(str):
    """Una cadena literal de Lisp, para distinguirla de un simbolo."""


class ErrorDeLectura(Exception):
    """El texto no es una s-expresion bien formada."""


_FICHA = re.compile(r'''\s+|;[^\n]*|"(?:\\.|[^"\\])*"|[()']|[^\s()";']+''', re.S)


def fichas(texto):
    """Las fichas de TEXTO, sin espacios ni comentarios."""
    for m in _FICHA.finditer(texto):
        f = m.group(0)
        if f[0].isspace() or f[0] == ';':
            continue
        yield f


def _atomo(f):
    if f.startswith('"'):
        return Cadena(f[1:-1].replace('\\"', '"').replace('\\\\', '\\'))
    try:
        return int(f)
    except ValueError:
        pass
    try:
        return float(f)
    except ValueError:
        return f.lower()


def leer_todas(texto):
    """Todas las formas de TEXTO como listas de Python."""
    pila = [[]]
    for f in fichas(texto):
        if f == '(':
            pila.append([])
        elif f == ')':
            if len(pila) == 1:
                raise ErrorDeLectura("Parentesis de cierre de mas")
            hecha = pila.pop()
            pila[-1].append(hecha)
        elif f == "'":
            continue
        else:
            pila[-1].append(_atomo(f))
    if len(pila) != 1:
        raise ErrorDeLectura("Faltan %d parentesis de cierre" % (len(pila) - 1))
    return pila[0]


def extraer_defsituacion(salida):
    """Saca de la salida de un modelo el texto de la forma defsituacion.

    Quita las vallas de Markdown, empieza en el primer "(defsituacion" y corta
    donde se equilibran los parentesis. Si el modelo se quedo corto, cierra
    los que falten. Devuelve (texto, parentesis_añadidos) o (None, 0).
    """
    texto = re.sub(r'```[a-zA-Z]*', '', salida)
    i = texto.lower().find('(defsituacion')
    if i < 0:
        return None, 0
    texto = texto[i:]
    nivel = 0
    fin = None
    for m in _FICHA.finditer(texto):
        f = m.group(0)
        if f == '(':
            nivel += 1
        elif f == ')':
            nivel -= 1
            if nivel == 0:
                fin = m.end()
                break
    if fin is not None:
        return texto[:fin], 0
    # Una cadena sin cerrar se cierra antes que los parentesis.
    sin_cerrar = len(re.findall(r'(?<!\\)"', texto)) % 2 == 1
    if sin_cerrar:
        texto += '"'
    nivel = 0
    for f in fichas(texto):
        if f == '(':
            nivel += 1
        elif f == ')':
            nivel -= 1
    return texto + ')' * max(nivel, 0), max(nivel, 0)


def forma_cerrada(texto):
    """Cierto si TEXTO ya contiene una forma (defsituacion ...) completa."""
    i = texto.lower().find('(defsituacion')
    if i < 0:
        return False
    nivel = 0
    for m in _FICHA.finditer(texto[i:]):
        f = m.group(0)
        if f == '(':
            nivel += 1
        elif f == ')':
            nivel -= 1
            if nivel == 0:
                return True
    return False


def extraer_forma_por_nombre(texto, nombre):
    """El texto de la forma (defsituacion NOMBRE ...) dentro de un archivo."""
    i = texto.find('(defsituacion %s ' % nombre)
    if i < 0:
        raise KeyError(nombre)
    forma, _ = extraer_defsituacion(texto[i:])
    return forma
