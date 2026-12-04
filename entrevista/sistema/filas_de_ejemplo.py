"""Filas inventadas para ensenarle al usuario un calculo o un aviso con ejemplos.

Una sola responsabilidad: a partir de la ficha, inventar unos datos
creibles para cada lista (solo los datos que se saben o que escribe el
usuario; los calculados los pone el evaluador) y escribirlos en la forma de
Lisp que lee evaluar-ejemplos.lisp.

Reglas, todas deterministas a partir de una semilla:
- La clave de cada lista lleva valores distintos en cada fila: nombres de
  persona si el dato es de una persona ("Ana", "Luis"), o la etiqueta y una
  letra ("Producto A") si no.
- Un dato que escoge de otra lista toma los valores de la clave de esa
  lista. Tambien uno de texto que se llama como esa lista o como su clave
  ("empleado" en Jornadas, cuando hay una lista Empleados): si no, las
  cuentas y busquedas entre listas saldrian siempre vacias en el ejemplo.
- Los numeros rondan los numeros fijos de la situacion (un tope de 18 da
  17, 18 y 19), porque es ahi donde un aviso cambia de salir a no salir.
- Un dato que escribe el usuario a veces se deja vacio, para que se vea que
  hace el calculo con un hueco.
"""

import random

import ficha

FILAS = 6
PROB_VACIO = 0.15
PERSONAS = ['Ana', 'Luis', 'Marta', 'Pedro', 'Rosa', 'Julio', 'Elena', 'Carlos', 'Sara', 'Tomás']
DE_PERSONA = ('nombre', 'persona', 'profesor', 'cliente', 'estudiante', 'alumno', 'empleado',
              'responsable', 'trabajador', 'socio', 'paciente', 'usuario', 'jugador', 'medico',
              'tutor', 'docente', 'vendedor', 'conductor', 'chofer', 'miembro', 'participante')
LETRAS = 'ABCDEFGHIJ'


def _parece_de_persona(d):
    texto = ficha.slug(d['nombre'] + ' ' + (d.get('etiqueta') or ''))
    return any(p in texto for p in DE_PERSONA)


def _singular(nombre):
    for fin in ('es', 's'):
        if nombre.endswith(fin) and len(nombre) > len(fin) + 2:
            return nombre[:-len(fin)]
    return nombre


def _lista_a_la_que_apunta(f, l, d):
    """La lista de la que escoge D, por su dominio o por como se llama."""
    dom = d.get('dominio') or {}
    if dom.get('lista') and ficha.lista(f, dom['lista']):
        return dom['lista']
    if d.get('tipo', 'texto') != 'texto' or dom.get('valores'):
        return None
    nombre = ficha.slug(d['nombre'])
    etiqueta = ficha.slug(d.get('etiqueta') or '')
    for otra in f['listas']:
        if otra is l or otra.get('resumen') or not otra.get('clave'):
            continue
        clave = ficha.dato(f, otra['nombre'], otra['clave'][0])
        nombres = {otra['nombre'], _singular(otra['nombre'])}
        if nombre in nombres or (clave and etiqueta and etiqueta == ficha.slug(clave.get('etiqueta') or '')
                                 and nombre != clave['nombre']):
            return otra['nombre']
    return None


def _numeros_cerca(f):
    """Los numeros que conviene probar: los fijos de la situacion y sus vecinos."""
    res = []
    for k in f['constantes']:
        try:
            v = float(k['valor'])
        except (TypeError, ValueError):
            continue
        res += [v - 1, v, v + 1]
    return res


def _valor(d, azar, cerca, i):
    tipo = d.get('tipo') or 'texto'
    dom = d.get('dominio') or {}
    if dom.get('valores'):
        return azar.choice(dom['valores'])
    if tipo == 'entero':
        if cerca and azar.random() < 0.4:
            return int(azar.choice(cerca))
        return azar.randint(0, 20)
    if tipo == 'numero':
        if cerca and azar.random() < 0.4:
            return azar.choice(cerca)
        return azar.randint(0, 40) / 2
    if tipo == 'booleano':
        return azar.choice(['si', 'no'])
    if tipo == 'fecha':
        return '2026-%02d-%02d' % (azar.randint(1, 12), azar.randint(1, 28))
    if tipo == 'hora':
        return '%02d:%s' % (azar.randint(8, 18), azar.choice(['00', '30']))
    if _parece_de_persona(d):
        return azar.choice(PERSONAS)
    return '%s %s' % (d.get('etiqueta') or d['nombre'], LETRAS[i % len(LETRAS)])


def _claves(f, l):
    """Una fila por cada fila de L, con la clave ya puesta si es un texto suelto.

    Una clave de un solo texto lleva un valor distinto en cada fila. Las demas
    (numeros, claves de varios datos) se rellenan como cualquier dato y las
    filas repetidas se quitan al final (_sin_repetidas).
    """
    filas = []
    for i in range(FILAS):
        fila = {}
        clave = l.get('clave') or []
        d = ficha.dato(f, l['nombre'], clave[0]) if len(clave) == 1 else None
        if d and d['rol'] != 'derivado' and (d.get('tipo') or 'texto') == 'texto' and not d.get('dominio'):
            fila[d['nombre']] = PERSONAS[i] if _parece_de_persona(d) else \
                '%s %s' % (d.get('etiqueta') or d['nombre'], LETRAS[i])
        filas.append(fila)
    return filas


def _sin_repetidas(l, filas):
    """FILAS sin las que repiten la clave de L (el evaluador no las admite)."""
    clave = l.get('clave') or []
    if not clave:
        return filas
    vistas, res = set(), []
    for fila in filas:
        k = tuple(fila.get(n) for n in clave)
        if k not in vistas:
            vistas.add(k)
            res.append(fila)
    return res


def inventar(f, semilla):
    """{lista: [ {dato: valor} ]} con FILAS filas por lista normal."""
    azar = random.Random(semilla)
    cerca = _numeros_cerca(f)
    normales = [l for l in f['listas'] if not l.get('resumen') and l['datos']]
    datos = {l['nombre']: _claves(f, l) for l in normales}
    for l in normales:
        for i, fila in enumerate(datos[l['nombre']]):
            for d in l['datos']:
                if d['rol'] == 'derivado' or (d['nombre'] in fila and fila[d['nombre']] is not None):
                    continue
                destino = _lista_a_la_que_apunta(f, l, d)
                if destino and datos.get(destino):
                    opciones = [x for x in (g.get(ficha.lista(f, destino)['clave'][0]) for g in datos[destino])
                                if x is not None]
                    fila[d['nombre']] = azar.choice(opciones) if opciones else None
                elif d['rol'] == 'entrada' and d['nombre'] not in (l.get('clave') or []) \
                        and azar.random() < PROB_VACIO:
                    fila[d['nombre']] = None
                else:
                    fila[d['nombre']] = _valor(d, azar, cerca, i)
        datos[l['nombre']] = _sin_repetidas(l, datos[l['nombre']])
    return datos


def _lisp_cadena(texto):
    return '"%s"' % str(texto).replace('\\', '\\\\').replace('"', '\\"')


def _lisp_valor(v):
    if isinstance(v, bool):
        return '"si"' if v else '"no"'
    if isinstance(v, (int, float)):
        return repr(int(v)) if float(v).is_integer() else repr(float(v))
    return _lisp_cadena(v)


def como_lisp(datos):
    """DATOS en la forma (("lista" (("dato" . valor) ...) ...) ...); sin los vacios."""
    partes = []
    for lista, filas in datos.items():
        textos = []
        for fila in filas:
            pares = ' '.join('(%s . %s)' % (_lisp_cadena(k), _lisp_valor(v))
                             for k, v in fila.items() if v is not None)
            textos.append('(%s)' % pares)
        partes.append('(%s %s)' % (_lisp_cadena(lista), ' '.join(textos)))
    return '(%s)' % ' '.join(partes)
