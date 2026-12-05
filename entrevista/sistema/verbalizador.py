"""De una expresion del lenguaje a una frase en espanol.

Una sola responsabilidad: leer en voz alta un calculo o una condicion, con
las etiquetas que la persona entiende, de manera determinista. Es la
"arquitectura en lenguaje natural" de la propuesta de Fernando aplicada a
las piezas: sirve para que el modelo reconozca cual de varias candidatas
dice lo mismo que la persona (reconocer es mas facil que redactar), para
preguntarle al usuario con frases y no con Lisp, y para comprobar que cada
frase de la descripcion quedo cubierta.

Ejemplo: (cuantas prestamos :donde (y (= persona (de fila nombre))
(vacio? devolucion))) en la lista personas se lee "cuántas filas de
Préstamos hay en las que «Persona» es igual a «Nombre» de esta fila y además
«Devolución» está vacío".
"""

import sexp

COMPARA = {'=': 'es igual a', '/=': 'es distinto de', '<': 'es menor que', '>': 'es mayor que',
           '<=': 'es menor o igual que', '>=': 'es mayor o igual que'}
# Los huecos de una expresion a medio construir (arbol.py): el que se esta
# preguntando y los que aun no importan.
HUECOS = {'□': '[esto]', '…': '[…]'}
CUENTA = {'+': 'más', '-': 'menos', '*': 'por', '/': 'entre'}


class Lector:
    def __init__(self, f, lista):
        self.f = f
        self.lista = lista

    def _etiqueta_lista(self, nombre):
        if nombre in HUECOS:
            return HUECOS[nombre]
        l = next((x for x in self.f['listas'] if x['nombre'] == nombre), None)
        return l['etiqueta'] if l else nombre

    def _etiqueta(self, nombre, lista):
        if nombre in HUECOS:
            return HUECOS[nombre]
        for l in self.f['listas']:
            if l['nombre'] == lista:
                for d in l['datos']:
                    if d['nombre'] == nombre:
                        return '«%s»' % d['etiqueta']
        for k in self.f['constantes']:
            if k['nombre'] == nombre:
                return 'el número fijo «%s» (%s)' % (k['etiqueta'], k['valor'])
        return '«%s»' % nombre

    def leer(self, x, otra=None, de_esta=False):
        """X leida. OTRA: lista a la que se refieren los nombres sueltos (:donde)."""
        if isinstance(x, sexp.Cadena):
            return '"%s"' % x if x else 'vacío'
        if isinstance(x, (int, float)):
            return str(x)
        if type(x) is str:
            if x in HUECOS:
                return HUECOS[x]
            if x == 't':
                return 'sí'
            if x == 'nil':
                return 'no'
            return self._etiqueta(x, otra or self.lista)
        if not isinstance(x, list) or not x:
            return '?'
        cab, args = x[0], x[1:]
        if cab in HUECOS:
            # Falta la operacion de una cuenta o una comparacion.
            return (' %s ' % HUECOS[cab]).join(self.leer(a, otra) for a in args) if args else HUECOS[cab]
        if cab == 'de' and len(args) == 2:
            if args[0] == 'fila':
                texto = self._etiqueta(args[1], self.lista)
                return texto + (' de esta fila' if otra else '')
            if isinstance(args[0], list) and args[0][:1] in (['anterior'], ['siguiente']):
                return '%s de la fila %s' % (self._etiqueta(args[1], self.lista), args[0][0])
        if cab == 'parametro' and args:
            return self._etiqueta(args[0], self.lista)
        if cab in CUENTA:
            return (' %s ' % CUENTA[cab]).join(self.leer(a, otra) for a in args)
        if cab in COMPARA and len(args) == 2:
            return '%s %s %s' % (self.leer(args[0], otra), COMPARA[cab], self.leer(args[1], otra))
        if cab in ('y', 'o'):
            return (' y además ' if cab == 'y' else ' o ').join(self.leer(a, otra) for a in args)
        if cab == 'no' and args:
            dentro = args[0]
            if isinstance(dentro, list) and dentro[:1] == ['vacio?']:
                return '%s está escrito' % self.leer(dentro[1], otra)
            return 'no se cumple que %s' % self.leer(dentro, otra)
        if cab == 'vacio?' and args:
            return '%s está vacío' % self.leer(args[0], otra)
        if cab == 'si' and len(args) == 3:
            return 'si %s, %s; si no, %s' % tuple(self.leer(a, otra) for a in args)
        if cab == 'redondear' and args:
            return '%s redondeado' % self.leer(args[0], otra)
        if cab == 'texto':
            return 'el texto ' + ' seguido de '.join(self.leer(a, otra) for a in args)
        if cab in ('suma', 'maximo', 'minimo', 'cuantas-distintas') and len(args) >= 3 and args[1] == 'de':
            campo, tabla, resto = args[0], args[2], args[3:]
            que = {'suma': 'la suma de', 'maximo': 'el mayor valor de', 'minimo': 'el menor valor de',
                   'cuantas-distintas': 'cuántos valores distintos hay de'}[cab]
            return '%s %s en las filas de %s%s' % (que, self._etiqueta(campo, tabla),
                                                   self._etiqueta_lista(tabla), self._donde(resto, tabla))
        if cab == 'cuantas' and args:
            tabla = args[0]
            return 'cuántas filas de %s hay%s' % (self._etiqueta_lista(tabla), self._donde(args[1:], tabla))
        if cab == 'las-filas-de' and args:
            tabla = args[0]
            return 'las filas de %s%s' % (self._etiqueta_lista(tabla), self._donde(args[1:], tabla))
        if cab == 'el' and len(args) >= 3 and args[1] == 'de' and isinstance(args[2], list):
            busqueda = args[2]
            tabla = busqueda[1] if len(busqueda) > 1 else '?'
            si_no = args[args.index(':si-no') + 1] if ':si-no' in args else ''
            texto = '%s de la fila de %s%s' % (self._etiqueta(args[0], tabla), self._etiqueta_lista(tabla),
                                               self._donde(busqueda[2:], tabla, singular=True))
            return texto + (' (si no hay, %s)' % self.leer(si_no) if si_no not in ('', None) else '')
        if cab == 'existe' and len(args) >= 3:
            tabla = args[args.index(':en') + 1] if ':en' in args else self.lista
            distinta = ' otra' if ':distinta-de' in args else ''
            return 'hay%s fila de %s%s' % (distinta, self._etiqueta_lista(tabla),
                                           self._donde(args, tabla, singular=True))
        return '(%s)' % ' '.join(str(a) for a in x)

    def _donde(self, resto, tabla, singular=False):
        if ':donde' not in resto:
            return ''
        cond = resto[resto.index(':donde') + 1]
        return (' en la que ' if singular else ' en las que ') + self.leer(cond, otra=tabla)


def leer(expr, f, lista):
    """La frase de EXPR (texto o ya leida) en la lista LISTA de la ficha F."""
    if isinstance(expr, str) and not isinstance(expr, sexp.Cadena):
        try:
            expr = sexp.leer_todas(expr)[0]
        except (sexp.ErrorDeLectura, IndexError):
            return expr
    return Lector(f, lista).leer(expr)
