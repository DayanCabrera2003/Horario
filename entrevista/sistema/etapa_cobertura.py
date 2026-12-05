"""Etapa de cobertura: ¿quedo algo de la descripcion sin recoger?

Una sola responsabilidad: el "comparar e iterar" de la propuesta de
Fernando, hecho frase a frase. Se parte la descripcion en frases, se lee en
espanol lo que la ficha ya tiene (verbalizador.py), y el modelo dice, para
cada frase, si ya esta en la hoja o si pide un dato, un calculo o un aviso
que falta. Lo que falta se propone, el usuario lo confirma como en las demas
etapas, y se resuelve igual que el resto.

Es una sola vuelta: lo que se anade aqui no se vuelve a comprobar.
"""

import re

import contexto
import etapa_avisos
import etapa_roles
import ficha
import llm
import piezas
import verbalizador

QUE_PIDE = [('cubierta', 'ya está en la hoja'), ('dato', 'pide un dato que falta en la hoja'),
            ('calculo', 'pide un cálculo que falta en la hoja'), ('aviso', 'pide un aviso que falta en la hoja'),
            ('nada', 'no pide nada para la hoja (un saludo, un comentario, un título)')]
MAX_FRASES = 30
MAX_ANADIDOS = 4


def frases(descripcion):
    """La descripcion partida en frases de al menos cuatro palabras."""
    trozos = re.split(r'(?<=[.!?;:])\s+|\n+', descripcion)
    return [t.strip() for t in trozos if len(t.split()) >= 4][:MAX_FRASES]


def leer_ficha(f):
    """Lo que la ficha tiene, en espanol, una linea por pieza."""
    lineas = []
    for l in f['listas']:
        partes = []
        for d in l['datos']:
            if d['rol'] == 'derivado' and (d.get('calculo') or {}).get('expr'):
                partes.append('«%s» (se calcula: %s)' % (d['etiqueta'],
                                                         verbalizador.leer(d['calculo']['expr'], f, l['nombre'])))
            else:
                partes.append('«%s» (%s)' % (d['etiqueta'], {'fijo': 'se sabe', 'entrada': 'lo escribe el usuario',
                                                            'derivado': 'se calcula'}.get(d['rol'], '')))
        lineas.append('Lista «%s»: %s.' % (l['etiqueta'], ', '.join(partes)))
    for a in f['avisos']:
        if (a.get('condicion') or {}).get('expr'):
            lineas.append('Aviso en «%s»: "%s", cuando %s.' % (
                ficha.lista(f, a['lista'])['etiqueta'], a['mensaje'],
                verbalizador.leer(a['condicion']['expr'], f, a['lista'])))
    for k in f['constantes']:
        lineas.append('Número fijo «%s» = %s.' % (k['etiqueta'], k['valor']))
    return '\n'.join(lineas)


_ESQUEMA_DATO = lambda f: {'type': 'object', 'required': ['lista', 'nombre', 'etiqueta'], 'properties': {
    'lista': {'enum': [l['nombre'] for l in f['listas']]},
    'nombre': {'type': 'string', 'maxLength': 30}, 'etiqueta': {'type': 'string', 'maxLength': 50}}}


def revisar(f, descripcion, usuario, preguntas):
    if not f['listas']:
        return
    lista_frases = frases(descripcion)
    if not lista_frases:
        return
    menu = '\n'.join('%s) %s' % (llm.LETRAS[i], t) for i, (_, t) in enumerate(QUE_PIDE))
    pregunta = ('Esto es lo que ya tiene la hoja:\n%s\n\nFrases de la persona:\n%s\n\nPregunta: para cada frase, '
                '¿qué pasa con ella?\n%s\nContesta una línea por frase, con su letra.'
                % (leer_ficha(f), '\n'.join('frase %d: %s' % (i + 1, t) for i, t in enumerate(lista_frases)), menu))
    res = llm.elegir_varios(contexto.mensajes(descripcion, pregunta),
                            ['frase %d' % (i + 1) for i in range(len(lista_frases))], len(QUE_PIDE))
    faltan = [(lista_frases[i], QUE_PIDE[k][0]) for i, (k, _) in enumerate(res)
              if QUE_PIDE[k][0] in ('dato', 'calculo', 'aviso')][:MAX_ANADIDOS]
    anadido = {'frases': len(lista_frases), 'faltan': [(t[:80], q) for t, q in faltan]}
    preguntas.append({'etapa': 'cobertura-revision', 'respuesta': anadido, 'sin_usuario': True})
    for frase, que in faltan:
        if que == 'aviso':
            _anadir_aviso(f, descripcion, frase, usuario, preguntas)
        else:
            _anadir_dato(f, descripcion, frase, que, usuario, preguntas)


def _anadir_dato(f, descripcion, frase, que, usuario, preguntas):
    r = llm.rellenar(contexto.mensajes(descripcion, 'Listas y datos:\n%s\n\nLa persona dice: "%s"\nPregunta: ¿qué '
                                       'dato falta y en qué lista va? Responde en JSON.' % (ficha.resumen(f), frase)),
                     _ESQUEMA_DATO(f), 120) or {}
    l = ficha.lista(f, r.get('lista'))
    if not l:
        return
    nombre = ficha.slug(r.get('nombre') or r.get('etiqueta'), 'dato')
    if nombre in {d['nombre'] for d in l['datos']}:
        return
    d = {'nombre': nombre, 'etiqueta': r.get('etiqueta') or nombre, 'cita': frase, 'rol': None,
         'tipo': 'texto', 'dominio': None, 'calculo': None}
    l['datos'].append(d)
    respuesta = usuario.confirmar_datos(l['nombre'], [(x['nombre'], x['etiqueta']) for x in l['datos']])
    if respuesta is not None:
        preguntas.append({'etapa': 'cobertura', 'lista': l['nombre'], 'respuesta': respuesta})
        if nombre in respuesta.get('quitar', []):
            l['datos'].remove(d)
            return
    if que == 'calculo' or l.get('resumen'):
        d['rol'] = 'derivado'
    else:
        i, probs = llm.elegir(contexto.mensajes(descripcion, 'Listas y datos:\n%s\n\nPregunta: el dato "%s" de "%s", '
                                                '¿de dónde sale?\n%s\nContesta con la letra.'
                                                % (ficha.resumen(f), nombre, l['nombre'],
                                                   '\n'.join('%s) %s' % (llm.LETRAS[k], o[1])
                                                             for k, o in enumerate(etapa_roles.ROLES)))), 3)
        d['rol'] = etapa_roles.ROLES[i][0]
    if d['rol'] == 'derivado':
        d['calculo'] = piezas.resolver(f, descripcion, {'tipo': 'calculo', 'lista': l['nombre'], 'dato': nombre,
                                                         'etiqueta': d['etiqueta'], 'cita': frase},
                                       usuario, preguntas)


def _anadir_aviso(f, descripcion, frase, usuario, preguntas):
    esquema = etapa_avisos._esquema(f)
    uno = {'type': 'object', 'required': ['aviso'], 'properties': {'aviso': esquema['properties']['avisos']['items']}}
    r = llm.rellenar(contexto.mensajes(descripcion, 'Listas y datos:\n%s\n\nLa persona dice: "%s"\nPregunta: ¿qué '
                                       'aviso pide? Responde en JSON.' % (ficha.resumen(f), frase)), uno, 300) or {}
    a = r.get('aviso') or {}
    if not ficha.lista(f, a.get('lista')):
        return
    nuevo = etapa_avisos._nuevo(f, a['lista'], a.get('cuando', ''), a.get('datos', []), a.get('gravedad'),
                                a.get('mensaje', ''), frase)
    # Varias frases suelen pedir el mismo aviso: no se vuelve a proponer uno
    # que ya esta en la hoja ni uno que el usuario ya rechazo.
    vistos = [x for x in f['avisos'] if x['lista'] == nuevo['lista']] + \
        [x for x in f.setdefault('avisos_rechazados', []) if x['lista'] == nuevo['lista']]
    if any(_repetido(nuevo, x) for x in vistos):
        return
    f['avisos'].append(nuevo)
    respuesta = usuario.confirmar_avisos([(x['nombre'], x['lista'], x['mensaje']) for x in f['avisos']])
    if respuesta is not None:
        preguntas.append({'etapa': 'cobertura', 'respuesta': respuesta})
        if nuevo['nombre'] in respuesta.get('quitar', []):
            f['avisos'].remove(nuevo)
            f['avisos_rechazados'].append({'lista': nuevo['lista'], 'nombre': nuevo['nombre'],
                                           'mensaje': nuevo['mensaje'], 'cuando': nuevo['cuando']})
            return
    nuevo['condicion'] = piezas.resolver(f, descripcion, {'tipo': 'condicion', 'lista': nuevo['lista'],
                                                           'nombre': nuevo['nombre'], 'mensaje': nuevo['mensaje'],
                                                           'cuando': nuevo['cuando'], 'cita': frase},
                                         usuario, preguntas)


def _palabras(aviso):
    texto = '%s %s' % (aviso.get('mensaje') or '', aviso.get('cuando') or '')
    return {ficha.slug(w) for w in re.findall(r'\w+', texto) if len(w) > 3}


def _repetido(nuevo, otro):
    """Si NUEVO es el mismo aviso que OTRO: mismo nombre o la mitad de las palabras."""
    if nuevo['nombre'] == otro['nombre']:
        return True
    a, b = _palabras(nuevo), _palabras(otro)
    return bool(a and b) and len(a & b) >= 0.5 * min(len(a), len(b))
