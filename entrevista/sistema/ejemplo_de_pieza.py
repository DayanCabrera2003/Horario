"""El ejemplo que se le ensena al usuario para confirmar una pieza.

Una sola responsabilidad: calcular, con el evaluador del nucleo, que daria
cada candidata de una pieza (un calculo o la condicion de un aviso) sobre
varios juegos de filas inventadas, y escoger el juego y las filas que mejor
las distinguen. Asi, cuando el usuario dice "no, eso no sale asi", el "no"
descarta de una vez todas las candidatas que darian lo mismo.

De un aviso se ensena, siempre que se pueda, una fila en la que sale y otra
en la que no: si en los juegos de siempre la mejor candidata no salta nunca
(o salta siempre), se prueban mas juegos (hasta JUEGOS_MAXIMOS) buscando uno
en que si. Los avisos que el usuario confirmaba
sin querer eran justo esos: en las filas ensenadas no saltaban, y lo que el
usuario esperaba tampoco.

Un ejemplo es un diccionario:
  {'lista': nombre de la lista de la pieza,
   'datos': el juego de filas entero (para que el usuario simulado lo
            evalue con su referencia),
   'filas': indices de las filas de esa lista que se ensenan,
   'columnas': los datos de esa lista que se ensenan junto al resultado,
   'tabla': [{dato: valor}] de esas filas, con esas columnas,
   'otras': {lista: [{dato: valor}]} las otras listas que usa el calculo,
   'salidas': [resultado por cada candidata en esas filas, normalizado],
   'crudas': [lo mismo, tal cual sale, para ensenarlo],
   'etiquetas': {lista: (etiqueta, {dato: etiqueta})} para ensenarlo}
El resultado de un calculo es su valor; el de un aviso, True si sale.
"""

import zlib

import evaluar
import ficha
import filas_de_ejemplo
import generador
import sexp

JUEGOS = 8          # juegos de filas que se prueban por pieza
JUEGOS_MAXIMOS = 40 # hasta cuantos se buscan para que un aviso salte y no salte
FILAS_A_ENSENAR = 4
MAX_FILAS_OTRAS = 6


def clave_de(pieza):
    if pieza['tipo'] == 'calculo':
        return ('dato', pieza['lista'], pieza['dato'])
    return ('aviso', pieza['nombre'])


def ya_decididas(f, sin):
    """Las expresiones que ya tiene la ficha, salvo la de la pieza SIN."""
    res = {}
    for l in f['listas']:
        for d in l['datos']:
            expr = (d.get('calculo') or {}).get('expr')
            if expr:
                res[('dato', l['nombre'], d['nombre'])] = expr
    for a in f['avisos']:
        expr = (a.get('condicion') or {}).get('expr')
        if expr:
            res[('aviso', a['nombre'])] = expr
    res.pop(sin, None)
    return res


def _salida(evaluado, pieza, crudo=False):
    """El resultado de la pieza en cada fila de su lista, o None si no esta.

    Normalizado para comparar (normalizar), o tal cual sale si CRUDO, para
    ensenarlo.
    """
    filas = evaluado.get(pieza['lista'])
    if filas is None:
        return None
    if pieza['tipo'] == 'calculo':
        return [x['valores'].get(pieza['dato']) if crudo else normalizar(x['valores'].get(pieza['dato']))
                for x in filas]
    return [pieza['nombre'] in x['avisos'] for x in filas]


def normalizar(v):
    """Un valor comparable: los vacios son None y los numeros, redondeados."""
    if v is None or v == '':
        return None
    if isinstance(v, (int, float)) and not isinstance(v, bool):
        return round(float(v), 4)
    return str(v).strip().lower()


def _evaluar_candidata(f, pieza, expr, base, datos):
    """Lo que calcula la descripcion con la candidata EXPR, o None si no evalua.

    Primero con las demas piezas ya decididas (un calculo puede usar otro);
    si asi no compila, con la candidata sola.
    """
    clave = clave_de(pieza)
    for elegidas in ({**base, clave: expr}, {clave: expr}):
        evaluado = evaluar.evaluar(generador.lisp(f, elegidas, set()), datos)
        if evaluado is not None:
            return evaluado
    return None


def _simbolos(expr):
    try:
        formas = sexp.leer_todas(expr)
    except sexp.ErrorDeLectura:
        return set()
    res = set()

    def recorrer(x):
        if isinstance(x, list):
            for y in x:
                recorrer(y)
        elif isinstance(x, str):
            res.add(x)
    recorrer(formas)
    return res


def _columnas(f, pieza, exprs):
    """Los datos de la lista de la pieza que se ensenan, y las otras listas que usa."""
    l = ficha.lista(f, pieza['lista'])
    usados = set().union(*[_simbolos(e) for e in exprs]) if exprs else set()
    propios = [d['nombre'] for d in l['datos'] if d['nombre'] != pieza.get('dato')]
    columnas = [n for n in propios if n in usados]
    clave = [n for n in (l.get('clave') or []) if n in propios and n not in columnas]
    if not columnas:
        columnas = [d['nombre'] for d in l['datos'] if d['rol'] != 'derivado' and d['nombre'] != pieza.get('dato')]
    otras = {}
    for o in f['listas']:
        if o['nombre'] == l['nombre'] or o['nombre'] not in usados or not o['datos']:
            continue
        cols = [d['nombre'] for d in o['datos'] if d['nombre'] in usados]
        cols = [n for n in (o.get('clave') or []) if n not in cols] + cols
        otras[o['nombre']] = cols
    return clave + columnas, otras


def _distintas(salidas, filas):
    return len({tuple(s[i] for i in filas) for s in salidas})


def _interes(salida, filas, pieza):
    """Cuanto dice un ejemplo de la primera candidata: valores distintos, no vacios."""
    vistos = [salida[i] for i in filas]
    puntos = len(set(vistos)) + sum(v is not None for v in vistos) * 0.1
    if pieza['tipo'] == 'condicion' and True in vistos and False in vistos:
        puntos += 2
    return puntos


def _mezcla(salida, filas, pieza):
    """1 si se ensena un aviso que sale y no sale (o si es un calculo), 0 si no."""
    vistos = {salida[i] for i in filas}
    return 1 if pieza['tipo'] == 'calculo' or {True, False} <= vistos else 0


def _escoger_filas(salidas, n_filas, pieza):
    """Las filas que mas separan a las candidatas; luego, las mas variadas."""
    filas = []
    resto = list(range(n_filas))
    while resto and len(filas) < FILAS_A_ENSENAR:
        mejor = max(resto, key=lambda i: (_distintas(salidas, filas + [i]),
                                          _mezcla(salidas[0], filas + [i], pieza),
                                          _interes(salidas[0], filas + [i], pieza)))
        filas.append(mejor)
        resto.remove(mejor)
    return sorted(filas)


def _juegos_con_mezcla(f, pieza, candidatas, base, juegos, semilla):
    """Un juego mas en el que la primera candidata de un aviso salta y no salta, si hace falta.

    [] si es un calculo, si ya hay un juego asi entre JUEGOS, o si no se
    encuentra ninguno hasta JUEGOS_MAXIMOS.
    """
    if pieza['tipo'] != 'condicion' or not candidatas:
        return []
    expr = candidatas[0]['expr']
    for k in range(JUEGOS_MAXIMOS):
        datos = juegos[k] if k < len(juegos) else filas_de_ejemplo.inventar(f, semilla + k)
        evaluado = _evaluar_candidata(f, pieza, expr, base, datos)
        salida = _salida(evaluado, pieza) if evaluado else None
        if salida is None:
            return []
        if {True, False} <= set(salida):
            return [] if k < len(juegos) else [datos]
    return []


def preparar(f, pieza, candidatas):
    """(ejemplo, validas): el mejor ejemplo y las candidatas que se pudieron evaluar.

    CANDIDATAS son diccionarios con 'expr', en el orden en que se ofrecerian.
    Devuelve (None, []) si ninguna se puede evaluar.
    """
    base = ya_decididas(f, clave_de(pieza))
    semilla = zlib.crc32(repr(clave_de(pieza)).encode())
    juegos = [filas_de_ejemplo.inventar(f, semilla + k) for k in range(JUEGOS)]
    juegos += _juegos_con_mezcla(f, pieza, candidatas, base, juegos, semilla)
    resultados = {}                     # indice de candidata -> [evaluado por juego]
    for i, c in enumerate(candidatas):
        por_juego = []
        for datos in juegos:
            evaluado = _evaluar_candidata(f, pieza, c['expr'], base, datos)
            if evaluado is None or _salida(evaluado, pieza) is None:
                break
            por_juego.append(evaluado)
        if len(por_juego) == len(juegos):
            resultados[i] = por_juego
    validas = [candidatas[i] for i in sorted(resultados)]
    if not validas:
        return None, []
    mejor = None
    for k, datos in enumerate(juegos):
        salidas = [_salida(resultados[i][k], pieza) for i in sorted(resultados)]
        filas = _escoger_filas(salidas, len(salidas[0]), pieza)
        puntos = (_distintas(salidas, filas), _mezcla(salidas[0], filas, pieza),
                  _interes(salidas[0], filas, pieza))
        if mejor is None or puntos > mejor[0]:
            mejor = (puntos, k, filas, salidas)
    _, k, filas, salidas = mejor
    evaluado = resultados[min(resultados)][k]
    columnas, otras = _columnas(f, pieza, [c['expr'] for c in validas])
    tabla = [{n: evaluado[pieza['lista']][i]['valores'].get(n) for n in columnas} for i in filas]
    otras_tablas = {o: [{n: x['valores'].get(n) for n in cols} for x in evaluado.get(o, [])[:MAX_FILAS_OTRAS]]
                    for o, cols in otras.items()}
    ejemplo = {'lista': pieza['lista'], 'datos': juegos[k], 'filas': filas, 'columnas': columnas,
               'tabla': tabla, 'otras': otras_tablas,
               'salidas': [[s[i] for i in filas] for s in salidas],
               'crudas': [[_salida(resultados[j][k], pieza, crudo=True)[i] for i in filas]
                          for j in sorted(resultados)],
               'etiquetas': {l['nombre']: (l['etiqueta'], {d['nombre']: d['etiqueta'] for d in l['datos']})
                             for l in f['listas']}}
    return ejemplo, validas
