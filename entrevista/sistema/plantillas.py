"""Catalogo combinable de calculos y condiciones, como formularios.

Una sola responsabilidad: decir que tipos de calculo y de condicion hay, que
huecos tiene cada uno, en que orden se preguntan, y como se escribe la
expresion una vez rellenos.

Sale de los patrones de los casos sinteticos (datos/sinteticos.jsonl): en
62 casos, seis formas de calculo cubren mas de la mitad de los 301 calculos
y cinco formas de condicion, el 58 % de los 163 avisos. En vez de una
plantilla por forma, el catalogo combina piezas: una operacion sobre otra
lista (contar, sumar, maximo, minimo, promedio, distintos) con un filtro
(todas, las que corresponden a esta fila, las que cumplen una condicion, o
las dos cosas); una cuenta con datos de la fila; una busqueda; elegir entre
dos valores segun una condicion. Las condiciones de los avisos son una
comparacion simple, dos comparaciones unidas, o un choque entre filas.

Cada plantilla es un formulario: SIGUIENTE(huecos, ficha, lista) devuelve el
proximo hueco por preguntar, o None cuando esta completo. Los huecos se
preguntan de uno en uno porque, rellenando un JSON con opciones cerradas, el
modelo de 2B elegia casi siempre la primera opcion de cada hueco (prueba de
humo del 2026-10-25). Un hueco es:
  ('menu', clave, pregunta, [(valor, texto)])   se elige por probabilidad
  ('valor', clave, pregunta, numerico)          se escribe (JSON de un campo)
Los menus dependen de lo ya elegido: "¿que dato?" ofrece solo los datos de
la lista elegida antes.
"""

import ficha

OPERADORES = {'está vacío': None, 'no está vacío': None, 'es igual a': '=', 'es distinto de': '/=',
              'es mayor que': '>', 'es menor que': '<', 'es mayor o igual que': '>=',
              'es menor o igual que': '<='}

CALCULOS = [
    ('contar', 'contando filas de otra lista'),
    ('sumar', 'sumando un dato de las filas de otra lista'),
    ('extremo', 'el mayor, el menor o el promedio de un dato de otra lista'),
    ('distintos', 'contando cuántos valores distintos tiene un dato de otra lista'),
    ('buscar', 'trayendo un dato de la fila que le corresponde en otra lista'),
    ('cuenta', 'una cuenta con datos de esta misma fila o números fijos (sumar, restar, multiplicar, dividir)'),
    ('si', 'eligiendo entre dos valores según se cumpla una condición'),
    ('redondeo', 'redondeando otro dato de esta fila'),
]
CONDICIONES = [
    ('simple', 'un dato de la fila comparado con algo, o vacío'),
    ('dos', 'dos comparaciones a la vez (las dos, o una de las dos)'),
    ('choque', 'otra fila de la misma lista tiene los mismos valores en ciertos datos'),
]
OTRA = ('otra', 'de otra forma')

FILTROS = [('todas', 'todas las filas'), ('suyas', 'las filas que corresponden a esta'),
           ('cumplen', 'las filas que cumplen una condición'),
           ('suyas-y-cumplen', 'las que corresponden a esta y además cumplen una condición')]


def menu(tipo):
    return (CALCULOS if tipo == 'calculo' else CONDICIONES) + [OTRA]


# --- Ayudas ---------------------------------------------------------------

def _otras(f, aqui):
    otras = [l for l in f['listas'] if l['nombre'] != aqui and not l.get('resumen')]
    return otras or [l for l in f['listas'] if l['nombre'] != aqui]


def _opciones_listas(listas):
    return [(l['nombre'], '%s (%s)' % (l['nombre'], l['etiqueta'])) for l in listas]


def _opciones_datos(l, numericos=False):
    datos = l['datos']
    if numericos:
        datos = [d for d in datos if d['tipo'] in ficha.NUMERICOS] or datos
    return [(d['nombre'], '%s (%s)' % (d['nombre'], d['etiqueta'])) for d in datos]


def _tipo_de(f, nombre_lista, nombre_dato):
    d = ficha.dato(f, nombre_lista, nombre_dato)
    return d['tipo'] if d else 'texto'


def relacion(f, aqui, otra):
    """(dato de OTRA, dato de AQUI) que dicen que una fila de OTRA es de esta.

    Se deduce sin modelo: un dato de OTRA que se escoge de AQUI (su
    dominio), o uno que se llama como la clave de AQUI, o como AQUI en
    singular. None si no hay forma de saberlo.
    """
    la, lo = ficha.lista(f, aqui), ficha.lista(f, otra)
    if not la or not lo or not la['datos']:
        return None
    clave = la.get('clave') or [la['datos'][0]['nombre']]
    for d in lo['datos']:
        if (d.get('dominio') or {}).get('lista') == aqui:
            return d['nombre'], clave[0]
    singular = aqui[:-2] if aqui.endswith('es') else aqui[:-1] if aqui.endswith('s') else aqui
    for d in lo['datos']:
        if d['nombre'] in (singular, aqui):
            return d['nombre'], clave[0]
    nombres_aqui = {d['nombre'] for d in la['datos']}
    for d in lo['datos']:
        if d['nombre'] in nombres_aqui and d['nombre'] in clave:
            return d['nombre'], d['nombre']
    return None


def _comparacion(h, prefijo, f, lista, excluir=()):
    """El siguiente hueco de una comparacion simple sobre los datos de LISTA.

    EXCLUIR quita datos del primer menu: en "dos condiciones" la segunda no
    puede mirar el mismo dato que la primera (el 2B caia ahi y salian
    tautologias como "x escrito y x escrito").
    """
    l = ficha.lista(f, lista)
    if prefijo + 'dato' not in h:
        opciones = [o for o in _opciones_datos(l) if o[0] not in excluir] or _opciones_datos(l)
        return ('menu', prefijo + 'dato', '¿Qué dato de "%s" se mira?' % lista, opciones)
    tipo = _tipo_de(f, lista, h[prefijo + 'dato'])
    if prefijo + 'como' not in h:
        # A un texto no se le ofrece "mayor que": solo vacio, igual, distinto.
        ordenables = tipo in ficha.NUMERICOS or tipo in ('fecha', 'hora')
        return ('menu', prefijo + 'como', '¿Qué tiene que pasar con "%s"?' % h[prefijo + 'dato'],
                [(o, o) for o, op in OPERADORES.items() if ordenables or op in (None, '=', '/=')])
    if OPERADORES[h[prefijo + 'como']] is None:
        return None
    con = [('valor', 'con un valor escrito')]
    if f['constantes']:
        con.append(('constante', 'con un número fijo con nombre'))
    con.append(('otro', 'con otro dato de la misma fila'))
    if prefijo + 'con' not in h:
        return ('menu', prefijo + 'con', '¿Con qué se compara "%s"?' % h[prefijo + 'dato'], con)
    if h[prefijo + 'con'] == 'constante' and prefijo + 'constante' not in h:
        return ('menu', prefijo + 'constante', '¿Con qué número fijo?',
                [(k['nombre'], '%s (%s, vale %s)' % (k['nombre'], k['etiqueta'], k['valor']))
                 for k in f['constantes']])
    if h[prefijo + 'con'] == 'otro' and prefijo + 'otro_dato' not in h:
        opciones = [o for o in _opciones_datos(l) if o[0] != h[prefijo + 'dato']
                    and _tipo_de(f, lista, o[0]) == tipo] or \
            [o for o in _opciones_datos(l) if o[0] != h[prefijo + 'dato']]
        return ('menu', prefijo + 'otro_dato', '¿Con qué otro dato de "%s"?' % lista, opciones)
    if h[prefijo + 'con'] == 'valor' and prefijo + 'valor' not in h:
        d = ficha.dato(f, lista, h[prefijo + 'dato'])
        valores = (d.get('dominio') or {}).get('valores') if d else None
        if valores:
            return ('menu', prefijo + 'valor', '¿Con qué valor?', [(v, v) for v in valores])
        return ('valor', prefijo + 'valor', '¿Con qué valor se compara "%s"?' % h[prefijo + 'dato'],
                _tipo_de(f, lista, h[prefijo + 'dato']) in ficha.NUMERICOS)
    return None


# --- Formularios ------------------------------------------------------------

def siguiente(tipo, ident, h, f, aqui):
    """El proximo hueco de la plantilla IDENT, o None si esta completa."""
    if ident in ('contar', 'sumar', 'extremo', 'distintos', 'buscar'):
        if 'lista' not in h:
            return ('menu', 'lista', '¿De qué otra lista?', _opciones_listas(_otras(f, aqui)))
        otra = ficha.lista(f, h['lista'])
        if ident == 'sumar' and 'dato_sumado' not in h:
            return ('menu', 'dato_sumado', '¿Qué dato de "%s" se suma?' % h['lista'], _opciones_datos(otra, True))
        if ident == 'extremo':
            if 'cual' not in h:
                return ('menu', 'cual', '¿Cuál?', [('mayor', 'el mayor'), ('menor', 'el menor'),
                                                   ('promedio', 'el promedio')])
            if 'dato_medido' not in h:
                return ('menu', 'dato_medido', '¿De qué dato de "%s"?' % h['lista'], _opciones_datos(otra, True))
        if ident == 'distintos':
            if 'dato_contado' not in h:
                return ('menu', 'dato_contado', '¿Qué dato de "%s"?' % h['lista'], _opciones_datos(otra))
            return None
        if ident == 'buscar':
            if 'dato_traido' not in h:
                return ('menu', 'dato_traido', '¿Qué dato de "%s" se trae?' % h['lista'], _opciones_datos(otra))
            if 'si_no_hay' not in h:
                return ('valor', 'si_no_hay', '¿Qué se pone si no hay fila que corresponda? (puede ir vacío)',
                        _tipo_de(f, h['lista'], h['dato_traido']) in ficha.NUMERICOS)
            return None
        if 'filtro' not in h:
            return ('menu', 'filtro', '¿Qué filas de "%s" cuentan?' % h['lista'], list(FILTROS))
        if h['filtro'].startswith('suyas') and relacion(f, aqui, h['lista']) is None:
            # La relacion no se deduce por nombre: se pregunta en dos menus.
            if 'rel_otro' not in h:
                return ('menu', 'rel_otro', '¿Qué dato de "%s" dice a qué fila de "%s" pertenece?'
                        % (h['lista'], aqui), _opciones_datos(otra))
            if 'rel_aqui' not in h:
                return ('menu', 'rel_aqui', '¿Con qué dato de "%s" se compara "%s"?' % (aqui, h['rel_otro']),
                        _opciones_datos(ficha.lista(f, aqui)))
        if h['filtro'] in ('cumplen', 'suyas-y-cumplen'):
            return _comparacion(h, 'cond_', f, h['lista'])
        return None
    if ident == 'cuenta':
        l = ficha.lista(f, aqui)
        # Un dato no se calcula a partir de si mismo.
        operandos = [o for o in _opciones_datos(l, True) if o[0] != h.get('_propio')]
        operandos += [(k['nombre'], 'el número fijo %s (%s)' % (k['nombre'], k['valor']))
                      for k in f['constantes']] + [('#', 'un número escrito')]
        if 'primero' not in h:
            return ('menu', 'primero', '¿Con qué empieza la cuenta?', operandos)
        if 'operacion' not in h:
            return ('menu', 'operacion', '¿Qué operación?', [('+', 'más'), ('-', 'menos'), ('*', 'por'),
                                                             ('/', 'entre')])
        if 'segundo' not in h:
            return ('menu', 'segundo', '¿Con qué otra cosa?', [o for o in operandos if o[0] != h['primero']
                                                               or o[0] == '#'])
        if '#' in (h['primero'], h['segundo']) and 'numero' not in h:
            return ('valor', 'numero', '¿Qué número?', True)
        return None
    if ident == 'si':
        sig = _comparacion(h, 'cond_', f, aqui)
        if sig:
            return sig
        if 'si_se_cumple' not in h:
            return ('valor', 'si_se_cumple', '¿Qué valor se pone si se cumple?', False)
        if 'si_no_se_cumple' not in h:
            return ('valor', 'si_no_se_cumple', '¿Y si no se cumple?', False)
        return None
    if ident == 'redondeo':
        if 'dato' not in h:
            return ('menu', 'dato', '¿Qué dato se redondea?',
                    [o for o in _opciones_datos(ficha.lista(f, aqui), True) if o[0] != h.get('_propio')])
        return None
    if ident == 'simple':
        return _comparacion(h, '', f, aqui) or _escrito(h, h.get('dato'), h.get('como'))
    if ident == 'dos':
        sig = _comparacion(h, 'a_', f, aqui)
        if sig:
            return sig
        if 'union' not in h:
            return ('menu', 'union', '¿Tienen que cumplirse las dos o basta una?',
                    [('y', 'las dos'), ('o', 'una de las dos')])
        return _comparacion(h, 'b_', f, aqui, (h['a_dato'],)) or _escrito(h, h.get('a_dato'), h.get('a_como'))
    if ident == 'choque':
        iguales = h.setdefault('datos_iguales', [])
        if h.get('_choque_completo') or len(iguales) >= 3:
            return _escrito(h, iguales[0] if iguales else None, None)
        opciones = [o for o in _opciones_datos(ficha.lista(f, aqui)) if o[0] not in iguales]
        if iguales:
            opciones.append(('_fin', 'ninguno más'))
        return ('menu', '_choque', '¿Qué dato tiene que coincidir con el de otra fila?' if not iguales
                else '¿Y qué otro dato tiene que coincidir?', opciones)
    raise ValueError(ident)


def _escrito(h, dato, como):
    """Hueco final de una condicion: ¿vale solo si DATO ya esta escrito?

    En los casos sinteticos es muy comun "(y (no (vacio? x)) ...)", y no es
    un adorno: en el lenguaje un vacio vale 0 en una cuenta, asi que
    "cantidad <= 0" se cumple tambien cuando nadie ha escrito la cantidad.
    """
    if 'escrito' in h or not dato or como in ('está vacío', 'no está vacío'):
        return None
    return ('menu', 'escrito', '¿El aviso vale solo cuando "%s" ya está escrito?' % dato,
            [('no', 'no hace falta'), (dato, 'sí, solo cuando "%s" ya está escrito' % dato)])


def anotar(h, clave, valor):
    """Guarda la respuesta a un hueco (el choque acumula una lista)."""
    if clave == '_choque':
        if valor == '_fin':
            h['_choque_completo'] = True
        else:
            h['datos_iguales'].append(valor)
    else:
        h[clave] = valor


# --- Construccion de la expresion ---------------------------------------------

def _f(x):
    return '(de fila %s)' % x


def _literal(texto, numerico):
    s = str(texto if texto is not None else '').strip()
    if numerico:
        try:
            float(s.replace(',', '.'))
            return s.replace(',', '.')
        except ValueError:
            pass
    return '"%s"' % s.replace('\\', '\\\\').replace('"', '\\"')


def _comparar(h, prefijo, f, lista, dentro):
    dato, como = h[prefijo + 'dato'], h[prefijo + 'como']
    ref = dato if dentro else _f(dato)
    if como == 'está vacío':
        return '(vacio? %s)' % ref
    if como == 'no está vacío':
        return '(no (vacio? %s))' % ref
    con = h[prefijo + 'con']
    if con == 'constante':
        otro = '(parametro %s)' % h[prefijo + 'constante']
    elif con == 'otro':
        otro = h[prefijo + 'otro_dato'] if dentro else _f(h[prefijo + 'otro_dato'])
    else:
        otro = _literal(h.get(prefijo + 'valor'), _tipo_de(f, lista, dato) in ficha.NUMERICOS)
    if otro == ref:
        raise ValueError('condicion que compara un dato consigo mismo')
    return '(%s %s %s)' % (OPERADORES[como], ref, otro)


def _donde(h, f, aqui):
    partes = []
    if h.get('filtro') in ('suyas', 'suyas-y-cumplen'):
        rel = relacion(f, aqui, h['lista']) or ((h['rel_otro'], h['rel_aqui']) if 'rel_otro' in h else None)
        if rel is None:
            raise ValueError('no se sabe que filas de %s corresponden a %s' % (h['lista'], aqui))
        partes.append('(= %s %s)' % (rel[0], _f(rel[1])))
    if h.get('filtro') in ('cumplen', 'suyas-y-cumplen'):
        partes.append(_comparar(h, 'cond_', f, h['lista'], True))
    if not partes:
        return ''
    return ' :donde ' + (partes[0] if len(partes) == 1 else '(y %s)' % ' '.join(partes))


def _operando(f, x, h):
    if x == '#':
        return str(h.get('numero', 0))
    if x in {k['nombre'] for k in f['constantes']}:
        return '(parametro %s)' % x
    return _f(x)


def construir(tipo, ident, h, f, aqui):
    """La expresion Lisp de la plantilla IDENT con los huecos H en la lista AQUI.

    Senala ValueError si los huecos no tienen sentido.
    """
    if ident == 'contar':
        return '(cuantas %s%s)' % (h['lista'], _donde(h, f, aqui))
    if ident == 'sumar':
        return '(suma %s de %s%s)' % (h['dato_sumado'], h['lista'], _donde(h, f, aqui))
    if ident == 'extremo':
        donde = _donde(h, f, aqui)
        if h['cual'] == 'promedio':
            return '(/ (suma %s de %s%s) (cuantas %s%s))' % (h['dato_medido'], h['lista'], donde,
                                                             h['lista'], donde)
        return '(%s %s de %s%s)' % ('maximo' if h['cual'] == 'mayor' else 'minimo',
                                    h['dato_medido'], h['lista'], donde)
    if ident == 'distintos':
        return '(cuantas-distintas %s de %s)' % (h['dato_contado'], h['lista'])
    if ident == 'buscar':
        rel = relacion(f, h['lista'], aqui)
        rel = (rel[1], rel[0]) if rel else None
        if rel is None:
            for d in ficha.lista(f, aqui)['datos']:
                if (d.get('dominio') or {}).get('lista') == h['lista']:
                    destino = ficha.lista(f, h['lista'])
                    rel = ((destino.get('clave') or [destino['datos'][0]['nombre']])[0], d['nombre'])
        if rel is None:
            raise ValueError('no se sabe que fila de %s corresponde' % h['lista'])
        return '(el %s de (la-fila-de %s :donde (= %s %s)) :si-no %s)' % (
            h['dato_traido'], h['lista'], rel[0], _f(rel[1]),
            _literal(h.get('si_no_hay', ''), _tipo_de(f, h['lista'], h['dato_traido']) in ficha.NUMERICOS))
    if ident == 'cuenta':
        a, b = _operando(f, h['primero'], h), _operando(f, h['segundo'], h)
        if a == b and h['operacion'] in '-/':
            raise ValueError('cuenta de un dato consigo mismo')
        return '(%s %s %s)' % (h['operacion'], a, b)
    if ident == 'si':
        return '(si %s %s %s)' % (_comparar(h, 'cond_', f, aqui, False),
                                  _literal(h.get('si_se_cumple'), True), _literal(h.get('si_no_se_cumple'), True))
    if ident == 'redondeo':
        return '(redondear %s 0)' % _f(h['dato'])
    if ident == 'simple':
        return _envolver(h, _comparar(h, '', f, aqui, False))
    if ident == 'dos':
        a, b = _comparar(h, 'a_', f, aqui, False), _comparar(h, 'b_', f, aqui, False)
        if a == b:
            raise ValueError('dos condiciones iguales')
        return _envolver(h, '(%s %s %s)' % (h['union'], a, b))
    if ident == 'choque':
        iguales = h.get('datos_iguales') or []
        if not iguales:
            raise ValueError('choque sin datos')
        partes = ['(= %s %s)' % (x, _f(x)) for x in iguales]
        donde = partes[0] if len(partes) == 1 else '(y %s)' % ' '.join(partes)
        return _envolver(h, '(existe otra :en %s :distinta-de fila :donde %s)' % (aqui, donde))
    raise ValueError(ident)


def _envolver(h, condicion):
    if h.get('escrito') and h['escrito'] != 'no':
        if '(no (vacio? %s))' % _f(h['escrito']) in condicion:
            return condicion
        return '(y (no (vacio? %s)) %s)' % (_f(h['escrito']), condicion)
    return condicion
