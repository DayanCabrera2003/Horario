"""El usuario de verdad: una persona que contesta en la terminal.

Una sola responsabilidad: hacerle a una persona las mismas preguntas que la
entrevista le hace al usuario simulado (oraculo.py), en palabras llanas, y
devolver sus respuestas con la misma forma. Sirve para la prueba con
personas reales: ver donde se atasca alguien que no es tecnico antes de
redisenar las preguntas.

Reglas para la persona, en todas las preguntas: Enter sin escribir nada es
"esta bien asi" (o "no se", donde se pregunta algo); los numeros se separan
con comas. Nunca se le pide escribir una formula, y con la opcion
"confirmar" tampoco se le lee: se le ensena un ejemplo (confirmar_ejemplo).

Cada pregunta y su respuesta, con el tiempo que tardo, quedan en
self.registro para revisarlas despues.
"""

import time

import ficha

GRAVEDADES = [('informativa', 'solo para que se sepa'), ('advertencia', 'una advertencia'),
              ('problema', 'un problema grave')]
ROLES = {'fijo': 'se sabe de antemano (no cambia)', 'entrada': 'lo escribes tú en la hoja',
         'derivado': 'la hoja lo calcula sola'}
LETRAS = 'abcdefghij'


class Humano:
    contesta = True

    def __init__(self, leer=input, escribir=print):
        self.leer, self.escribir = leer, escribir
        self.etiquetas = {}      # nombre de lista -> como la llama la persona
        self.registro = []

    # --- utilidades --------------------------------------------------------

    def _preguntar(self, texto):
        inicio = time.time()
        r = self.leer(texto).strip()
        self.registro.append({'pregunta': texto, 'respuesta': r, 'segundos': round(time.time() - inicio, 1)})
        return r

    def _numeros(self, texto, cuantos):
        """Los indices (desde 0) que escribio la persona, ignorando lo que no entiende."""
        res = []
        for t in texto.replace(' ', ',').split(','):
            if t.isdigit() and 1 <= int(t) <= cuantos:
                res.append(int(t) - 1)
        return res

    def _nombres_nuevos(self, que):
        """Lo que la persona dice que falta, uno por linea, hasta una linea vacia."""
        nuevos = []
        while True:
            r = self._preguntar('  ¿Falta %s? Escribe su nombre (Enter si no falta nada): ' % que)
            if not r:
                return nuevos
            nuevos.append(r)

    def _lista_numerada(self, cosas):
        for i, c in enumerate(cosas, 1):
            self.escribir('   %d. %s' % (i, c))

    # --- las preguntas de la entrevista -----------------------------------

    def confirmar_listas(self, propuestas):
        self.escribir('\nEntendí que tu hoja tiene estas listas:')
        self._lista_numerada(['%s%s' % (e, ' (una sola fila con totales)' if r else '') for _, e, r in propuestas])
        for n, e, _ in propuestas:
            self.etiquetas[n] = e
        quitar = self._numeros(self._preguntar('  ¿Sobra alguna? Escribe sus números (Enter si ninguna): '),
                               len(propuestas))
        anadir = [(x, False) for x in self._nombres_nuevos('alguna lista')]
        # Las que quedan, para los menus de despues (las nuevas, con el
        # nombre que les pondra etapa_listas).
        for i in quitar:
            self.etiquetas.pop(propuestas[i][0], None)
        for x, _ in anadir:
            self.etiquetas.setdefault(ficha.slug(x, 'lista'), x)
        return {'quitar': [propuestas[i][0] for i in quitar], 'anadir': anadir, 'resumen': {}}

    def confirmar_datos(self, lista, propuestos):
        self.escribir('\nDe cada fila de «%s» se guardaría:' % self.etiquetas.get(lista, lista))
        self._lista_numerada([e for _, e in propuestos])
        quitar = self._numeros(self._preguntar('  ¿Sobra alguno? Escribe sus números (Enter si ninguno): '),
                               len(propuestos))
        anadir = self._nombres_nuevos('algún dato')
        return {'quitar': [propuestos[i][0] for i in quitar], 'anadir': anadir}

    def rol(self, lista, dato, opciones):
        menu = [o for o in opciones if o in ROLES] + ['sobra']
        self.escribir('\nEl dato «%s» de «%s»:' % (dato, self.etiquetas.get(lista, lista)))
        for letra, o in zip(LETRAS, menu):
            self.escribir('   %s) %s' % (letra, ROLES.get(o, 'no hace falta, sobra')))
        r = self._preguntar('  Elige una letra (Enter si no sabes): ').lower()
        return menu[LETRAS.index(r)] if len(r) == 1 and r in LETRAS[:len(menu)] else None

    def elegir_expresion(self, pieza, exprs, frases=None):
        frases = frases or exprs
        if pieza['tipo'] == 'calculo':
            self.escribir('\nPara calcular «%s» en «%s», ¿cuál es la forma correcta?'
                          % (pieza.get('etiqueta') or pieza['dato'], self.etiquetas.get(pieza['lista'], pieza['lista'])))
        else:
            self.escribir('\nEl aviso «%s» en «%s» tiene que salir cuando:'
                          % (pieza['mensaje'], self.etiquetas.get(pieza['lista'], pieza['lista'])))
        for letra, t in zip(LETRAS, frases):
            self.escribir('   %s) %s' % (letra, t))
        self.escribir('   n) ninguna de estas')
        while True:
            r = self._preguntar('  Elige una letra: ').lower()
            if r == 'n':
                return 'ninguna'
            if len(r) == 1 and r in LETRAS[:len(frases)]:
                return LETRAS.index(r)
            self.escribir('  (escribe una de las letras de arriba)')

    def confirmar_ejemplo(self, pieza, ejemplo):
        """True si el ejemplo sale como la persona espera, False si no, None si no sabe."""
        etiquetas = ejemplo['etiquetas']
        nombre_lista, de_lista = etiquetas.get(pieza['lista'], (pieza['lista'], {}))
        if pieza['tipo'] == 'calculo':
            self.escribir('\nPara comprobar «%s» en «%s», con unos datos inventados:'
                          % (de_lista.get(pieza['dato'], pieza['dato']), nombre_lista))
            resultado = '→ ' + de_lista.get(pieza['dato'], pieza['dato'])
            valores = [mostrar(v) for v in ejemplo['resultado']]
        else:
            self.escribir('\nPara comprobar el aviso «%s» en «%s», con unos datos inventados:'
                          % (pieza['mensaje'], nombre_lista))
            resultado = '→ ¿Avisa?'
            valores = ['sí, avisa' if v else 'no' for v in ejemplo['resultado']]
        for otra, filas in ejemplo['otras'].items():
            etiqueta, de_otra = etiquetas.get(otra, (otra, {}))
            self.escribir('\n  En «%s» hay:' % etiqueta)
            columnas = list(filas[0]) if filas else []
            self._tabla([de_otra.get(c, c) for c in columnas],
                        [[mostrar(x[c]) for c in columnas] for x in filas])
        self.escribir('\n  En «%s» saldría:' % nombre_lista)
        columnas = ejemplo['columnas']
        self._tabla([de_lista.get(c, c) for c in columnas] + [resultado],
                    [[mostrar(x[c]) for c in columnas] + [v] for x, v in zip(ejemplo['tabla'], valores)])
        r = self._preguntar('  ¿Saldría así? (s = sí, n = no, Enter = no sé): ').lower()
        return True if r.startswith('s') else False if r.startswith('n') else None

    def _tabla(self, cabecera, filas):
        anchos = [max(len(str(x)) for x in col) for col in zip(cabecera, *filas)]
        for fila in [cabecera] + filas:
            self.escribir('    ' + '  '.join(str(x).ljust(a) for x, a in zip(fila, anchos)).rstrip())

    def confirmar_avisos(self, propuestos):
        self.escribir('\nLa hoja avisaría de esto:')
        self._lista_numerada(['en «%s»: %s' % (self.etiquetas.get(l, l), m) for _, l, m in propuestos])
        quitar = self._numeros(self._preguntar('  ¿Sobra alguno? Escribe sus números (Enter si ninguno): '),
                               len(propuestos))
        anadir = []
        listas = list(self.etiquetas)
        while listas:
            cuando = self._preguntar('  ¿Falta algún aviso? Di cuándo tiene que avisar, con tus palabras '
                                     '(Enter si no falta): ')
            if not cuando:
                break
            self._lista_numerada([self.etiquetas[n] for n in listas])
            i = self._numeros(self._preguntar('  ¿En qué lista? Escribe el número: '), len(listas))
            for letra, (_, texto) in zip(LETRAS, GRAVEDADES):
                self.escribir('   %s) %s' % (letra, texto))
            g = self._preguntar('  ¿Qué tan grave es? Elige una letra: ').lower()
            gravedad = GRAVEDADES[LETRAS.index(g)][0] if len(g) == 1 and g in LETRAS[:3] else 'advertencia'
            anadir.append({'lista': listas[i[0] if i else 0], 'texto': cuando, 'gravedad': gravedad, 'datos': []})
        return {'quitar': [propuestos[i][0] for i in quitar], 'anadir': anadir}


def mostrar(v):
    """Un valor como lo leeria la persona: sin ceros de mas y "(vacío)" si no hay."""
    if v is None or v == '':
        return '(vacío)'
    if isinstance(v, float):
        return ('%.2f' % v).rstrip('0').rstrip('.').replace('.', ',')
    if v == 'si':
        return 'sí'
    return str(v)
