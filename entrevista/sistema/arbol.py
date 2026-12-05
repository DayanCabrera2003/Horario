"""Constructor recursivo de calculos y condiciones, hueco a hueco.

Una sola responsabilidad: decir, para una expresion a medio construir, cual
es el siguiente hueco y que opciones tiene, y escribir la expresion (entera
o con un hueco marcado) a partir de las respuestas.

Sustituye al catalogo fijo de plantillas.py. En vez de una lista cerrada de
formas ("contar con filtro", "dos condiciones"...), cada parte de la
expresion se elige de un menu segun lo que tiene que ser: un valor, un
numero o una condicion. Cada opcion abre sus propios huecos: "una cuenta
entre dos cosas" pide la operacion y luego las dos cosas, que a su vez
pueden ser datos, numeros u otras cuentas. Con unos veinte tipos de parte
se escribe mas del 98 % de los calculos y avisos de los casos de
referencia, porque lo correcto usa solo unos 25 operadores del lenguaje y
como mucho cuatro o cinco niveles.

Los huecos se guardan en un diccionario H de ruta -> respuesta. La raiz es
'r'; las partes de un nodo cuelgan de su ruta ('r.a', 'r.a.op'...). Asi la
interfaz es la de plantillas.py: SIGUIENTE(h, f, aqui, tipo) da el proximo
hueco y CONSTRUIR(h, f, aqui, tipo) la expresion.

Dentro de un conteo, una suma, una busqueda o un "hay otra fila", los
nombres sueltos se refieren a la fila de la otra lista y (de fila x) a la
fila de esta: ese es el CONTEXTO ('fila', None) u ('otra', lista).
"""

import ficha

HUECO = '□'
POR_VER = '…'
MAX_PROFUNDIDAD = 5
MAX_PARTES = 4          # de un "y" / "o"

OPERADORES = [('=', 'es igual a'), ('/=', 'es distinto de'), ('>', 'es mayor que'), ('<', 'es menor que'),
              ('>=', 'es mayor o igual que'), ('<=', 'es menor o igual que')]
CUENTAS = [('+', 'más'), ('-', 'menos'), ('*', 'por'), ('/', 'entre')]

DE_OTRA_FORMA = ('otra', 'de otra forma (no se puede escribir con estas opciones)')


def _opciones_valor(tipo, contexto, f, aqui):
    """Las clases de parte que pueden ir donde se espera un valor de TIPO."""
    ops = []
    if contexto[0] == 'otra':
        ops.append(('dato-otra', 'un dato de la fila de «%s»' % _etiqueta_lista(f, contexto[1])))
        ops.append(('dato', 'un dato de esta fila (la de «%s»)' % _etiqueta_lista(f, aqui)))
    else:
        ops.append(('dato', 'un dato de esta fila'))
    ops.append(('numero', 'un número escrito'))
    # Tambien donde va un numero: "" deja la celda en blanco.
    ops.append(('texto', 'un texto escrito (o vacío)'))
    if f['constantes']:
        ops.append(('constante', 'un número fijo con nombre'))
    ops.append(('cuenta', 'una cuenta entre dos cosas (más, menos, por, entre)'))
    if contexto[0] == 'fila':
        ops += [('contar', 'cuántas filas de una lista cumplen algo'),
                ('sumar', 'la suma de un dato en las filas de una lista'),
                ('extremo', 'el mayor o el menor valor de un dato en una lista'),
                ('distintos', 'cuántos valores distintos tiene un dato en una lista'),
                ('buscar', 'un dato de la fila que le corresponde en otra lista'),
                ('si', 'un valor u otro según se cumpla una condición'),
                ('redondear', 'otro valor, redondeado')]
    return ops


def _opciones_condicion(contexto, f, aqui):
    ops = [('comparar', 'comparar dos cosas (igual, distinto, mayor, menor)'),
           ('vacio', 'algo está vacío'),
           ('escrito', 'algo está escrito (no vacío)'),
           ('y', 'varias condiciones que tienen que cumplirse todas'),
           ('o', 'varias condiciones de las que basta una'),
           ('no', 'lo contrario de una condición')]
    if contexto[0] == 'fila':
        ops += [('otra-fila', 'hay otra fila de esta misma lista que cumple algo'),
                ('alguna-fila', 'hay alguna fila de otra lista que cumple algo')]
    return ops


def _etiqueta_lista(f, nombre):
    l = ficha.lista(f, nombre)
    return l['etiqueta'] if l else nombre


def _datos(f, lista, propio=None):
    l = ficha.lista(f, lista)
    return [(d['nombre'], '%s (%s)' % (d['nombre'], d['etiqueta'])) for d in (l['datos'] if l else [])
            if d['nombre'] != propio]


def _listas(f):
    return [(l['nombre'], '%s (%s)' % (l['nombre'], l['etiqueta'])) for l in f['listas']]


def _numerico(f, lista, nombre):
    d = ficha.dato(f, lista, nombre)
    return bool(d) and d['tipo'] in ficha.NUMERICOS


# --- Recorrido ----------------------------------------------------------------
#
# _parte(h, ruta, tipo, contexto, ...) recorre el nodo de RUTA. Devuelve
# ('falta', hueco) con el primer hueco sin contestar, o ('hecho', texto) con
# la expresion. Con PARCIAL, en vez de pararse en el primer hueco devuelve la
# expresion con HUECO en su lugar (para ensenarle al modelo lo que va).

class _Falta(ValueError):
    # Es un ValueError: si una expresion se queda a medias (por ejemplo, por el
    # tope de huecos), quien la construye la descarta como cualquier otra sin sentido.
    def __init__(self, hueco):
        self.hueco = hueco


class _Recorrido:
    def __init__(self, h, f, aqui, propio, parcial):
        self.h, self.f, self.aqui, self.propio, self.parcial = h, f, aqui, propio, parcial

    def _pide(self, ruta, hueco):
        """La respuesta de RUTA, o el hueco (o HUECO si es un recorrido parcial)."""
        if ruta in self.h:
            return self.h[ruta]
        if self.parcial:
            return None
        raise _Falta(hueco)

    def valor(self, ruta, tipo, contexto, profundidad=0):
        if tipo == 'bool':
            return self.condicion(ruta, contexto, profundidad)
        ops = _opciones_valor(tipo, contexto, self.f, self.aqui)
        if profundidad == 0:
            ops = ops + [DE_OTRA_FORMA]
        if profundidad >= MAX_PROFUNDIDAD:
            ops = [o for o in ops if o[0] in ('dato', 'dato-otra', 'numero', 'texto', 'constante')]
        clase = self._pide(ruta, ('menu', ruta, '¿Qué es esta parte?', ops))
        if clase is None:
            return HUECO
        return getattr(self, '_' + clase.replace('-', '_'))(ruta, tipo, contexto, profundidad)

    def condicion(self, ruta, contexto, profundidad=0):
        ops = _opciones_condicion(contexto, self.f, self.aqui)
        if profundidad == 0:
            ops = ops + [DE_OTRA_FORMA]
        if profundidad >= MAX_PROFUNDIDAD:
            ops = [o for o in ops if o[0] in ('comparar', 'vacio', 'escrito')]
        clase = self._pide(ruta, ('menu', ruta, '¿Qué condición es esta parte?', ops))
        if clase is None:
            return HUECO
        return getattr(self, '_' + clase.replace('-', '_'))(ruta, 'bool', contexto, profundidad)

    def _otra(self, *_):
        raise ValueError('la persona pide algo que no se puede escribir con estas opciones')

    # Hojas

    def _dato(self, ruta, tipo, contexto, p):
        propio = self.propio if contexto[0] == 'fila' else None
        x = self._pide(ruta + '.dato', ('menu', ruta + '.dato', '¿Qué dato de esta fila?',
                                        _datos(self.f, self.aqui, propio)))
        return '(de fila %s)' % (x or HUECO)

    def _dato_otra(self, ruta, tipo, contexto, p):
        x = self._pide(ruta + '.dato', ('menu', ruta + '.dato', '¿Qué dato de «%s»?'
                                        % _etiqueta_lista(self.f, contexto[1]), _datos(self.f, contexto[1])))
        return x or HUECO

    def _numero(self, ruta, tipo, contexto, p):
        x = self._pide(ruta + '.n', ('valor', ruta + '.n', '¿Qué número?', True))
        return _literal(x, True) if x is not None else HUECO

    def _texto(self, ruta, tipo, contexto, p):
        x = self._pide(ruta + '.t', ('valor', ruta + '.t', '¿Qué texto? (vacío si no va nada)', False))
        return _literal(x, False) if x is not None else HUECO

    def _constante(self, ruta, tipo, contexto, p):
        x = self._pide(ruta + '.k', ('menu', ruta + '.k', '¿Qué número fijo?',
                                     [(k['nombre'], '%s (%s, vale %s)' % (k['nombre'], k['etiqueta'], k['valor']))
                                      for k in self.f['constantes']]))
        return '(parametro %s)' % (x or HUECO)

    # Valores compuestos

    def _cuenta(self, ruta, tipo, contexto, p):
        op = self._pide(ruta + '.op', ('menu', ruta + '.op', '¿Qué operación?', CUENTAS))
        a = self.valor(ruta + '.a', 'num', contexto, p + 1) if op or not self.parcial else HUECO
        b = self.valor(ruta + '.b', 'num', contexto, p + 1) if op or not self.parcial else HUECO
        return '(%s %s %s)' % (op or HUECO, a, b)

    def _filtro(self, ruta, lista, p):
        """' :donde C' (o nada) para las filas de LISTA que cuentan."""
        filtro = self._pide(ruta + '.filtro', ('menu', ruta + '.filtro', '¿Qué filas de «%s» cuentan?'
                                               % _etiqueta_lista(self.f, lista),
                                               [('todas', 'todas las filas'),
                                                ('cumplen', 'solo las que cumplen una condición')]))
        if filtro is None:
            return ' :donde ' + HUECO
        if filtro == 'todas':
            return ''
        return ' :donde ' + self.condicion(ruta + '.cond', ('otra', lista), p + 1)

    def _lista(self, ruta, pregunta):
        return self._pide(ruta + '.lista', ('menu', ruta + '.lista', pregunta, _listas(self.f)))

    def _dato_de(self, ruta, lista, pregunta):
        if lista is None:
            return None
        return self._pide(ruta + '.dato', ('menu', ruta + '.dato', pregunta % _etiqueta_lista(self.f, lista),
                                           _datos(self.f, lista)))

    def _contar(self, ruta, tipo, contexto, p):
        lista = self._lista(ruta, '¿Filas de qué lista?')
        if lista is None:
            return '(cuantas %s)' % HUECO
        return '(cuantas %s%s)' % (lista, self._filtro(ruta, lista, p))

    def _sumar(self, ruta, tipo, contexto, p):
        lista = self._lista(ruta, '¿De qué lista?')
        dato = self._dato_de(ruta, lista, '¿Qué dato de «%s» se suma?')
        if dato is None:
            return '(suma %s de %s)' % (HUECO, lista or HUECO)
        return '(suma %s de %s%s)' % (dato, lista, self._filtro(ruta, lista, p))

    def _extremo(self, ruta, tipo, contexto, p):
        cual = self._pide(ruta + '.cual', ('menu', ruta + '.cual', '¿El mayor o el menor?',
                                           [('maximo', 'el mayor'), ('minimo', 'el menor')]))
        lista = self._lista(ruta, '¿De qué lista?') if cual or not self.parcial else None
        dato = self._dato_de(ruta, lista, '¿De qué dato de «%s»?')
        if dato is None:
            return '(%s %s de %s)' % (cual or HUECO, HUECO, lista or HUECO)
        return '(%s %s de %s%s)' % (cual, dato, lista, self._filtro(ruta, lista, p))

    def _distintos(self, ruta, tipo, contexto, p):
        lista = self._lista(ruta, '¿De qué lista?')
        dato = self._dato_de(ruta, lista, '¿Qué dato de «%s»?')
        if dato is None:
            return '(cuantas-distintas %s de %s)' % (HUECO, lista or HUECO)
        return '(cuantas-distintas %s de %s%s)' % (dato, lista, self._filtro(ruta, lista, p))

    def _buscar(self, ruta, tipo, contexto, p):
        lista = self._lista(ruta, '¿En qué lista se busca la fila?')
        dato = self._dato_de(ruta, lista, '¿Qué dato de «%s» se trae?')
        if dato is None:
            return '(el %s de (la-fila-de %s :donde %s))' % (HUECO, lista or HUECO, HUECO)
        cond = self.condicion(ruta + '.cond', ('otra', lista), p + 1)
        sino = self._pide(ruta + '.sino', ('menu', ruta + '.sino', '¿Qué se pone si no hay fila que corresponda?',
                                           [('cero', '0'), ('vacio', 'vacío'), ('otro', 'otro valor')]))
        if sino is None:
            si_no = HUECO
        elif sino == 'cero':
            si_no = '0'
        elif sino == 'vacio':
            si_no = '""'
        else:
            si_no = self.valor(ruta + '.otro', 'valor', contexto, p + 1)
        return '(el %s de (la-fila-de %s :donde %s) :si-no %s)' % (dato, lista, cond, si_no)

    def _si(self, ruta, tipo, contexto, p):
        cond = self.condicion(ruta + '.cond', contexto, p + 1)
        a = self.valor(ruta + '.a', tipo, contexto, p + 1)
        b = self.valor(ruta + '.b', tipo, contexto, p + 1)
        return '(si %s %s %s)' % (cond, a, b)

    def _redondear(self, ruta, tipo, contexto, p):
        a = self.valor(ruta + '.a', 'num', contexto, p + 1)
        dec = self._pide(ruta + '.dec', ('valor', ruta + '.dec', '¿Con cuántos decimales?', True))
        return '(redondear %s %s)' % (a, _literal(dec, True) if dec is not None else HUECO)

    # Condiciones

    def _comparar(self, ruta, tipo, contexto, p):
        a = self.valor(ruta + '.a', 'valor', contexto, p + 1)
        op = self._pide(ruta + '.op', ('menu', ruta + '.op', '¿Qué tiene que pasar?', OPERADORES))
        b = self.valor(ruta + '.b', 'valor', contexto, p + 1) if op or not self.parcial else HUECO
        if not self.parcial and a == b:
            raise ValueError('compara una cosa consigo misma')
        return '(%s %s %s)' % (op or HUECO, a, b)

    def _vacio(self, ruta, tipo, contexto, p):
        return '(vacio? %s)' % self.valor(ruta + '.a', 'valor', contexto, p + 1)

    def _escrito(self, ruta, tipo, contexto, p):
        return '(no (vacio? %s))' % self.valor(ruta + '.a', 'valor', contexto, p + 1)

    def _varias(self, cabeza, ruta, contexto, p):
        partes = [self.condicion(ruta + '.p0', contexto, p + 1), self.condicion(ruta + '.p1', contexto, p + 1)]
        for k in range(2, MAX_PARTES):
            mas = self._pide(ruta + '.mas%d' % k, ('menu', ruta + '.mas%d' % k, '¿Hay alguna condición más?',
                                                    [('no', 'no, ya están todas'), ('si', 'sí, otra más')]))
            if mas != 'si':
                break
            partes.append(self.condicion(ruta + '.p%d' % k, contexto, p + 1))
        if not self.parcial and len(set(partes)) < len(partes):
            raise ValueError('condiciones repetidas')
        return '(%s %s)' % (cabeza, ' '.join(partes))

    def _y(self, ruta, tipo, contexto, p):
        return self._varias('y', ruta, contexto, p)

    def _o(self, ruta, tipo, contexto, p):
        return self._varias('o', ruta, contexto, p)

    def _no(self, ruta, tipo, contexto, p):
        return '(no %s)' % self.condicion(ruta + '.p', contexto, p + 1)

    def _otra_fila(self, ruta, tipo, contexto, p):
        cond = self.condicion(ruta + '.cond', ('otra', self.aqui), p + 1)
        return '(existe otra :en %s :distinta-de fila :donde %s)' % (self.aqui, cond)

    def _alguna_fila(self, ruta, tipo, contexto, p):
        lista = self._lista(ruta, '¿Filas de qué lista?')
        if lista is None:
            return '(existe otra :en %s :donde %s)' % (HUECO, HUECO)
        cond = self.condicion(ruta + '.cond', ('otra', lista), p + 1)
        return '(existe otra :en %s :donde %s)' % (lista, cond)


def _literal(x, numerico):
    s = str(x if x is not None else '').strip()
    if numerico:
        try:
            v = float(s.replace(',', '.'))
            return str(int(v)) if v == int(v) else str(v)
        except ValueError:
            pass
    return '"%s"' % s.replace('\\', '\\\\').replace('"', '\\"')


def tipo_raiz(pieza, f):
    """'bool' para una condicion o un dato si/no; 'num' para un numero; si no, 'valor'."""
    if pieza['tipo'] == 'condicion':
        return 'bool'
    d = ficha.dato(f, pieza['lista'], pieza.get('dato'))
    if d and d['tipo'] == 'booleano':
        return 'bool'
    return 'num' if d and d['tipo'] in ficha.NUMERICOS else 'valor'


def siguiente(h, f, aqui, tipo, propio=None):
    """El proximo hueco, como en plantillas.py, o None si la expresion esta completa."""
    try:
        _Recorrido(h, f, aqui, propio, False).valor('r', tipo, ('fila', None))
    except _Falta as falta:
        return falta.hueco
    except ValueError:
        # "De otra forma" o algo sin sentido: no hay mas huecos que preguntar.
        return None
    return None


def construir(h, f, aqui, tipo, propio=None):
    """La expresion completa. Senala ValueError si no tiene sentido o es "de otra forma"."""
    return _Recorrido(h, f, aqui, propio, False).valor('r', tipo, ('fila', None))


def parcial(h, f, aqui, tipo, propio=None):
    """La expresion con HUECO donde falta algo, para leersela al modelo."""
    try:
        texto = _Recorrido(h, f, aqui, propio, True).valor('r', tipo, ('fila', None))
    except ValueError:
        return HUECO
    # El primer hueco es el que se pregunta; los demas aun no importan.
    i = texto.find(HUECO)
    return texto if i < 0 else texto[:i + 1] + texto[i + 1:].replace(HUECO, POR_VER)
