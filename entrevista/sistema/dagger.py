"""Graba, durante una entrevista real, la respuesta correcta en el estado real.

Una sola responsabilidad: la parte de recogida de datos de DAgger. El
modelo ajustado se entreno con preguntas hechas desde la ficha de la
referencia, pero en la entrevista pregunta desde la ficha que el mismo fue
armando: con sus nombres, sus etiquetas, a veces un dato de mas o de menos.
Si en ese estado se equivoca, el error se encadena. Aqui, antes de que el
modelo resuelva cada pieza, se calcula que habria que contestar en cada
hueco *en ese estado* y se guardan esas preguntas con su respuesta.

Como: el usuario simulado (oraculo.py) ya sabe que lista y que dato de la
referencia es cada nombre del sistema. Con eso se traduce la expresion
correcta a los nombres del sistema, se invierte en el arbol sobre la ficha
real (invertir_arbol, del experimento de ajuste fino) y se repite el
formulario con esas respuestas forzadas, grabando cada pregunta.

Solo se activa si NLBENCH_DAGGER tiene la ruta del archivo de salida.
"""

import json
import os
import sys

import arbol
import piezas

SALIDA = os.environ.get('NLBENCH_DAGGER', '')
if SALIDA:
    sys.path.insert(0, os.environ.get('NLBENCH_AJUSTE', ''))
    import invertir_arbol  # noqa: E402


def activo():
    return bool(SALIDA)


class _SinTraduccion(Exception):
    pass


class Traductor:
    """De los nombres de la referencia a los del sistema, con lo que sabe el ORACULO."""

    def __init__(self, oraculo, f):
        self.listas = {c['nombre']: nombre for nombre, c in oraculo.listas.items()}
        self.datos = {}
        for (lista, dato), campo in oraculo.datos.items():
            col = oraculo.listas.get(lista)
            if col is not None:
                self.datos[(col['nombre'], campo['nombre'])] = dato
        # Numeros fijos: por valor (los del sistema solo se aceptan si su
        # valor esta escrito en la descripcion, asi que el valor manda).
        self.parametros = {}
        for p in oraculo.oro['parametros']:
            for k in f['constantes']:
                if str(k['valor']).rstrip('0').rstrip('.') == str(p['valor']).rstrip('0').rstrip('.'):
                    self.parametros[p['nombre']] = k['nombre']
                    break

    def lista(self, nombre):
        if nombre not in self.listas:
            raise _SinTraduccion(nombre)
        return self.listas[nombre]

    def dato(self, lista_oro, nombre):
        if (lista_oro, nombre) not in self.datos:
            raise _SinTraduccion('%s.%s' % (lista_oro, nombre))
        return self.datos[(lista_oro, nombre)]

    def expresion(self, x, aqui, otra=None):
        """X con los nombres del sistema. AQUI: lista (de la referencia) de la fila; OTRA: la de los nombres sueltos."""
        if not isinstance(x, list):
            if type(x) is str and otra is not None and x not in ('fila', 'otra', 't', 'nil') \
                    and not x.startswith(':'):
                try:
                    float(x)
                    return x
                except ValueError:
                    return self.dato(otra, x)
            return x
        if not x:
            return x
        cab = x[0]
        if cab == 'de' and len(x) == 3 and x[1] == 'fila':
            return ['de', 'fila', self.dato(aqui, x[2])]
        if cab == 'parametro':
            if x[1] not in self.parametros:
                raise _SinTraduccion(x[1])
            return ['parametro', self.parametros[x[1]]]
        if cab == 'cuantas' and len(x) >= 2:
            return ['cuantas', self.lista(x[1])] + self._resto(x[2:], aqui, x[1])
        if cab in ('suma', 'maximo', 'minimo', 'cuantas-distintas') and len(x) >= 4:
            return [cab, self.dato(x[3], x[1]), 'de', self.lista(x[3])] + self._resto(x[4:], aqui, x[3])
        if cab == 'el' and len(x) >= 4 and isinstance(x[3], list) and x[3][:1] == ['la-fila-de']:
            otra_l = x[3][1]
            busqueda = ['la-fila-de', self.lista(otra_l)] + self._resto(x[3][2:], aqui, otra_l)
            return ['el', self.dato(otra_l, x[1]), 'de', busqueda] + [self.expresion(y, aqui, otra) for y in x[4:]]
        if cab == 'existe' and ':en' in x:
            otra_l = x[x.index(':en') + 1]
            res = []
            k = 0
            while k < len(x):
                if x[k] == ':en':
                    res += [':en', self.lista(otra_l)]
                    k += 2
                elif x[k] == ':donde':
                    res += [':donde', self.expresion(x[k + 1], aqui, otra_l)]
                    k += 2
                else:
                    res.append(x[k])
                    k += 1
            return res
        return [cab] + [self.expresion(y, aqui, otra) for y in x[1:]]

    def _resto(self, resto, aqui, otra):
        res, k = [], 0
        while k < len(resto):
            if resto[k] == ':donde' and k + 1 < len(resto):
                res += [':donde', self.expresion(resto[k + 1], aqui, otra)]
                k += 2
            else:
                res.append(resto[k])
                k += 1
        return res


def grabar_pieza(f, descripcion, pieza, oraculo):
    """Antes de resolver PIEZA: graba sus preguntas con la respuesta correcta en el estado real."""
    objetivo = oraculo._objetivo(pieza)
    if objetivo is None:
        return
    col = oraculo.listas.get(pieza['lista'])
    if col is None:
        return
    try:
        x = Traductor(oraculo, f).expresion(objetivo, col['nombre'])
    except _SinTraduccion:
        return
    tipo = arbol.tipo_raiz(pieza, f)
    h, _ = invertir_arbol.reconstruir(x, f, pieza['lista'], tipo, pieza.get('dato'))
    if h is None:
        h = {'r': 'otra'}
    ejemplos = []

    def grabador(clase, clave, mensajes, opciones, respuesta):
        if clase == 'menu':
            ejemplos.append({'etapa': 'dagger-hueco-' + pieza['tipo'], 'mensajes': mensajes,
                             'respuesta': 'ABCDEFGHIJKLMNOPQRSTUVWXYZ'[respuesta]})
        else:
            ejemplos.append({'etapa': 'dagger-valor-' + pieza['tipo'], 'mensajes': mensajes,
                             'respuesta': json.dumps(respuesta, ensure_ascii=False)})

    piezas.GRABADOR = grabador
    try:
        hecha = piezas.formulario(f, descripcion, pieza, 'arbol', '', dict(h))
        # Si alguna respuesta forzada no estaba en su menu, el formulario
        # habra cogido otra: entonces no se graba nada.
        if h.get('r') != 'otra' and (not hecha or invertir_arbol.canonica(
                invertir_arbol.sexp.leer_todas(hecha['expr'])[0]) != invertir_arbol.canonica(
                invertir_arbol.normalizar(x))):
            ejemplos = []
    except Exception:  # cualquier fallo aqui no debe tocar la entrevista
        ejemplos = []
    finally:
        piezas.GRABADOR = None
    with open(SALIDA, 'a', encoding='utf-8') as fh:
        for e in ejemplos:
            fh.write(json.dumps(e, ensure_ascii=False) + '\n')
