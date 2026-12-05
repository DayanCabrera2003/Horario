"""Etapa 3: de donde sale cada dato, su tipo y que valores admite.

Una sola responsabilidad: clasificar los datos de cada lista. Son preguntas
de menu (una letra por dato, en una sola llamada por lista), asi que se lee
la probabilidad de cada opcion: si la ganadora no pasa del umbral, se le
pregunta al usuario. Los datos de un resumen general siempre se calculan.
"""

import contexto
import ficha
import llm

ROLES = [('fijo', 'se sabe de antemano'), ('entrada', 'lo escribe el usuario en la hoja'),
         ('derivado', 'se calcula a partir de otros datos')]
TIPOS = [('texto', 'texto'), ('entero', 'número entero'), ('numero', 'número con decimales'),
         ('fecha', 'fecha'), ('hora', 'hora'), ('booleano', 'sí o no')]
DOMINIOS = [('libre', 'cualquier valor'), ('valores', 'solo unos valores fijos que dice la persona'),
            ('lista', 'uno de los que hay en otra lista')]

UMBRAL_ROL = 0.6

ESQUEMA_VALORES = {'type': 'object', 'required': ['valores'], 'properties': {
    'valores': {'type': 'array', 'minItems': 2, 'maxItems': 8,
                'items': {'type': 'string', 'maxLength': 30}}}}


def _menu(opciones):
    return '\n'.join('%s) %s' % (llm.LETRAS[i], o[1]) for i, o in enumerate(opciones))


def _clasificar(f, descripcion, l, datos, pregunta, opciones):
    texto = ('Listas y datos:\n%s\n\nPregunta: %s\n%s\nContesta una línea por dato de "%s", '
             'con su letra.' % (ficha.resumen(f), pregunta, _menu(opciones), l['nombre']))
    return llm.elegir_varios(contexto.mensajes(descripcion, texto),
                             [d['nombre'] for d in datos], len(opciones))


def clasificar(f, descripcion, l, usuario, preguntas, umbral=UMBRAL_ROL):
    """Rol, tipo y dominio de los datos de la lista L."""
    if not l['datos']:
        return
    if l.get('resumen'):
        for d in l['datos']:
            d['rol'], d['conf_rol'] = 'derivado', 1.0
    else:
        res = _clasificar(f, descripcion, l, l['datos'], '¿de dónde sale cada dato?', ROLES)
        for d, (i, probs) in zip(l['datos'], res):
            # Si la etapa 2 lo encontro preguntando por calculados, se
            # desempata a favor de "se calcula".
            if d.get('sugerido') == 'derivado' and probs[2] >= 0.25:
                i = 2
            d['rol'], d['conf_rol'] = ROLES[i][0], probs[i]
            if probs[i] < umbral:
                r = usuario.rol(l['nombre'], d['nombre'], [o[0] for o in ROLES])
                if r is not None:
                    preguntas.append({'etapa': 'rol', 'lista': l['nombre'], 'dato': d['nombre'],
                                      'respuesta': r})
                    if r == 'sobra':
                        d['quitar'] = True
                    else:
                        d['rol'] = r
        l['datos'] = [d for d in l['datos'] if not d.get('quitar')]
    res = _clasificar(f, descripcion, l, l['datos'], '¿de qué tipo es cada dato?', TIPOS)
    for d, (i, probs) in zip(l['datos'], res):
        d['tipo'] = TIPOS[i][0]
    entrada = [d for d in l['datos'] if d['rol'] == 'entrada']
    if not entrada:
        return
    otras = [x['nombre'] for x in f['listas'] if x['nombre'] != l['nombre'] and not x.get('resumen')]
    res = _clasificar(f, descripcion, l, entrada, '¿qué valores admite cada dato que escribe el usuario?',
                      DOMINIOS if otras else DOMINIOS[:2])
    for d, (i, _) in zip(entrada, res):
        if DOMINIOS[i][0] == 'valores':
            r = llm.rellenar(contexto.mensajes(descripcion, 'Pregunta: ¿qué valores admite el dato "%s" '
                                               'de la lista "%s"? Responde en JSON.'
                                               % (d['nombre'], l['nombre'])), ESQUEMA_VALORES, 200)
            valores = [v for v in (r or {}).get('valores', []) if str(v).strip()]
            if len(valores) >= 2:
                d['dominio'] = {'valores': valores}
        elif DOMINIOS[i][0] == 'lista':
            j, _ = llm.elegir(contexto.mensajes(descripcion, 'Pregunta: el dato "%s" de "%s" se escoge '
                                                'de otra lista. ¿De cuál?\n%s\nContesta con la letra.'
                                                % (d['nombre'], l['nombre'],
                                                   '\n'.join('%s) %s' % (llm.LETRAS[k], o)
                                                             for k, o in enumerate(otras)))),
                              len(otras))
            d['dominio'] = {'lista': otras[j]}
