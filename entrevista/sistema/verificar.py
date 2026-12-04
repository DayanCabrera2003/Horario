"""Armar la descripcion final probando pieza a pieza.

Una sola responsabilidad: decidir que expresion lleva cada pieza para que
todo compile. Se parte de la estructura sin calculos ni avisos (quitando las
vistas que no compilen), y se anaden las piezas de una en una: de cada una se
prueban sus candidatas en orden y se queda la primera que compila y pasa
las comprobaciones de sentido. Si ninguna, el dato calculado queda sin
expresion y el aviso se quita, y queda anotado.

Comprobaciones de sentido, que el compilador no hace:
- una comparacion de algo consigo mismo, (= x x), siempre vale lo mismo;
- aritmetica u orden (+ - * / < > <= >=) sobre un dato que la ficha dice
  que es texto o si/no. Esta se usa para preferir entre candidatas, no para
  rechazar: el tipo puede estar mal clasificado.
"""

import generador
import sexp
from validar import validar

ARITMETICA = {'+', '-', '*', '/', '<', '>', '<=', '>='}
COMPARACIONES = {'=', '/=', '<', '>', '<=', '>='}


def tautologica(expr):
    def recorrer(x):
        if isinstance(x, list) and x:
            if x[0] in COMPARACIONES and len(x) == 3 and x[1] == x[2]:
                return True
            return any(recorrer(y) for y in x)
        return False
    try:
        formas = sexp.leer_todas(expr)
    except sexp.ErrorDeLectura:
        return False
    return any(recorrer(x) for x in formas)


def tipos_raros(expr, f):
    """Cierto si hay aritmetica u orden sobre un dato de texto o si/no."""
    tipos = {d['nombre']: d['tipo'] for l in f['listas'] for d in l['datos']}

    def es_texto(x):
        nombre = x[2] if isinstance(x, list) and len(x) == 3 and x[:2] == ['de', 'fila'] else x
        return type(nombre) is str and tipos.get(nombre) in ('texto', 'booleano')

    def recorrer(x):
        if isinstance(x, list) and x:
            if x[0] in ARITMETICA and any(es_texto(y) for y in x[1:]):
                return True
            return any(recorrer(y) for y in x[1:])
        return False
    try:
        return any(recorrer(x) for x in sexp.leer_todas(expr))
    except sexp.ErrorDeLectura:
        return False


def _piezas(f):
    """Las piezas en orden: calculos de listas normales, del resumen, avisos."""
    res = []
    for l in sorted(f['listas'], key=lambda x: bool(x.get('resumen'))):
        for d in l['datos']:
            if d['rol'] == 'derivado' or l.get('resumen'):
                res.append((('dato', l['nombre'], d['nombre']), (d.get('calculo') or {}).get('candidatas', [])))
    for a in f['avisos']:
        res.append((('aviso', a['nombre']), (a.get('condicion') or {}).get('candidatas', [])))
    return res


def armar(f):
    """El texto final y lo que hubo que descartar."""
    generador.asignar_claves(f)
    n_vistas = len(generador.vistas_escritas(f))
    descartadas, sustituidas = [], []

    def compila(elegidas, vistas):
        return validar(generador.lisp(f, elegidas, vistas))['etapa'] == 'ok'

    vistas = set(range(n_vistas))
    if not compila({}, vistas):
        vistas = set()
        for i in range(n_vistas):
            if compila({}, vistas | {i}):
                vistas.add(i)
            else:
                descartadas.append('vista %d' % i)
    if not compila({}, vistas):
        return generador.lisp(f, {}, vistas), {'fallo': 'la estructura no compila',
                                              'descartadas': descartadas}
    elegidas = {}
    for clave, candidatas in _piezas(f):
        buenas = [c for c in candidatas if c and not tautologica(c)]
        # Primero las que no tienen tipos raros, sin perder el orden.
        buenas = [c for c in buenas if not tipos_raros(c, f)] + [c for c in buenas if tipos_raros(c, f)]
        puesta = None
        for c in buenas:
            if compila({**elegidas, clave: c}, vistas):
                puesta = c
                break
        if puesta is None:
            descartadas.append(' '.join(clave))
        else:
            elegidas[clave] = puesta
            if candidatas and puesta != candidatas[0]:
                sustituidas.append(' '.join(clave))
    return generador.lisp(f, elegidas, vistas), {'descartadas': descartadas, 'sustituidas': sustituidas,
                                                 'pendientes': pendientes(f, elegidas)}


def pendientes(f, elegidas):
    """Lo que quedo sin hacer, en palabras del usuario, para decirselo al final.

    Un calculo sin expresion (que el usuario rellena a mano, o que sale vacio
    en una lista de resumen) y un aviso sin condicion (que no se pone).
    """
    res = []
    for l in f['listas']:
        for d in l['datos']:
            if (d['rol'] == 'derivado' or l.get('resumen')) and not elegidas.get(('dato', l['nombre'], d['nombre'])):
                res.append({'tipo': 'calculo', 'lista': l['etiqueta'], 'dato': d['etiqueta'],
                            'a_mano': generador.pendiente(l, d, elegidas)})
    for a in f['avisos']:
        if not elegidas.get(('aviso', a['nombre'])):
            l = next((x for x in f['listas'] if x['nombre'] == a['lista']), None)
            res.append({'tipo': 'aviso', 'lista': l['etiqueta'] if l else a['lista'], 'mensaje': a['mensaje']})
    return res
