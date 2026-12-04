"""Una candidata mas para una pieza: la expresion entera, escrita de una vez.

Una sola responsabilidad: pedirle al modelo que escriba el calculo o la
condicion completos, restringido por la gramatica de gramaticas.py (solo
formas del lenguaje y solo nombres que existen en la ficha), y devolverla
como una candidata mas para el juez, junto a las del arbol o las
plantillas. Si no se puede leer o compara algo consigo mismo, se tira; si
no compila, la tira el armado (verificar.py), como a cualquier otra.

El arbol pregunta hueco a hueco y nunca
sale de sus formas; escribir de una vez puede llegar a lo que el arbol no
cubre ("de otra forma"), a cambio de equivocarse mas. Se enciende con la
opcion "directo" (opciones.py). El modelo tiene que estar entrenado con las
preguntas de grabar3.py (etapas directo-calculo y directo-condicion).
"""

import contexto
import ficha
import gramaticas
import llm
import sexp
import verificar

MAX_FICHAS = 200

PREGUNTA = ('Listas y datos:\n%s\n\n%s\nPregunta: escribe %s como una expresión del lenguaje de la hoja. '
            '(de fila x) es el dato x de esta fila; dentro de :donde, un nombre suelto es un dato de la fila '
            'de la otra lista. Contesta solo con la expresión.')


def texto(x):
    """Una expresion leida (sexp.py) escrita con un espacio entre partes."""
    if isinstance(x, list):
        return '(' + ' '.join(texto(e) for e in x) + ')'
    if isinstance(x, sexp.Cadena):
        return '"%s"' % x.replace('\\', '\\\\').replace('"', '\\"')
    if isinstance(x, float):
        return str(int(x)) if x == int(x) else repr(x)
    return str(x)


def _que(pieza):
    if pieza['tipo'] == 'calculo':
        return 'el cálculo del dato "%s"' % pieza['dato']
    return 'la condición del aviso'


def _situacion(pieza):
    if pieza['tipo'] == 'calculo':
        return ('El dato "%s" (%s) de la lista "%s" se calcula. La persona dice: "%s".'
                % (pieza['dato'], pieza['etiqueta'], pieza['lista'], pieza.get('cita') or pieza['etiqueta']))
    return ('En la lista "%s" hay que avisar "%s" cuando %s.'
            % (pieza['lista'], pieza['mensaje'], pieza.get('cuando') or pieza['mensaje']))


def pregunta(f, descripcion, pieza):
    """Los mensajes de la pregunta "escribe la expresion"."""
    return contexto.mensajes(descripcion, PREGUNTA % (ficha.resumen(f), _situacion(pieza), _que(pieza)))


def gramatica(f):
    """La GBNF con los nombres de la ficha: datos de todas las listas, listas y numeros fijos."""
    campos = [d['nombre'] for l in f['listas'] for d in l['datos']]
    tablas = [l['nombre'] for l in f['listas']]
    parametros = [k['nombre'] for k in f['constantes']]
    return gramaticas.gramatica_de_expresion(campos or ['x'], tablas or ['x'], parametros, solo_compuestas=True)


def candidata(f, descripcion, pieza):
    """La candidata escrita de una vez, o None si no sirve."""
    expr = llm.escribir(pregunta(f, descripcion, pieza), gramatica(f), MAX_FICHAS)
    try:
        formas = sexp.leer_todas(expr)
    except sexp.ErrorDeLectura:
        return None
    if len(formas) != 1 or verificar.tautologica(expr):
        return None
    return {'plantilla': 'directo', 'expr': expr, 'conf': 1.0, 'frase': ''}
