"""Resolver una pieza: un calculo o la condicion de un aviso.

Una sola responsabilidad: convertir "como se obtiene esto" en una expresion
del lenguaje, en este orden:

1. El modelo elige el tipo de pieza de un menu (plantillas.py).
2. Se rellena el formulario de ese tipo hueco a hueco: cada menu se elige
   por probabilidad y los valores escritos se piden en un JSON de un campo.
   La confianza de la pieza es el producto de las probabilidades elegidas.
3. Si la confianza no pasa del umbral, se le ofrecen al usuario candidatas
   en tandas de tres: la mejor; la misma con otra opcion en el hueco donde
   el modelo mas dudo; y la mejor del siguiente tipo. El usuario elige una o
   dice que ninguna; no dicta expresiones.
4. Si el usuario las rechaza todas, la pieza queda sin expresion (el
   calculo pendiente, el aviso sin escribir). Con la opcion "reintento",
   antes se pide una segunda vuelta de candidatas sorteadas (reintento.py). Hubo un ultimo recurso en el
   que el modelo escribia la expresion con una gramatica de nombres cerrados,
   pero produjo basura casi siempre ("(> 300000 000000)").
   Con la opcion "directo" vuelve, como una candidata mas para el juez y con
   un modelo entrenado para escribirla (directo.py).
5. Con la opcion "confirmar", los pasos 3 y 4 cambian: el usuario no elige
   entre frases, confirma con un ejemplo de filas inventadas, y lo que no
   confirma queda pendiente (confirmacion.py).
"""

import arbol
import confirmacion
import contexto
import directo
import ficha
import llm
import opciones as interruptores
import plantillas
import reintento
import verbalizador

UMBRAL = 0.5
UMBRAL_JUEZ = 0.5
MAX_CANDIDATAS_JUEZ = 5
POR_TANDA = 3
TANDAS = 2
MAX_HUECOS = 40         # el arbol pide una mediana de 9 huecos y como mucho 38

# Si no es None, se llama GRABADOR(clase, clave, mensajes, opciones_o_esquema,
# respuesta) en cada hueco con respuesta forzada. Lo usa el generador de
# datos de ajuste fino para guardar cada pregunta con su respuesta correcta,
# con exactamente el mismo texto que vera el modelo en la entrevista.
GRABADOR = None


def _contexto(pieza):
    if pieza['tipo'] == 'calculo':
        return ('El dato "%s" (%s) de la lista "%s" se calcula. La persona dice: "%s".'
                % (pieza['dato'], pieza['etiqueta'], pieza['lista'], pieza['cita'] or pieza['etiqueta']))
    return ('En la lista "%s" hay que avisar "%s" cuando %s.'
            % (pieza['lista'], pieza['mensaje'], pieza['cuando'] or pieza['mensaje']))


def _menu_texto(opciones):
    return '\n'.join('%s) %s' % (llm.LETRAS[i], texto) for i, (_, texto) in enumerate(opciones))


def _hasta_ahora(respuestas):
    if not respuestas:
        return ''
    return 'Ya se sabe: ' + '; '.join('%s → %s' % (p, t) for p, t in respuestas) + '.\n'


def _siguiente(ident, h, f, pieza):
    if ident == 'arbol':
        return arbol.siguiente(h, f, pieza['lista'], arbol.tipo_raiz(pieza, f), h.get('_propio'))
    return plantillas.siguiente(pieza['tipo'], ident, h, f, pieza['lista'])


def _construir(ident, h, f, pieza):
    if ident == 'arbol':
        return arbol.construir(h, f, pieza['lista'], arbol.tipo_raiz(pieza, f), h.get('_propio'))
    return plantillas.construir(pieza['tipo'], ident, h, f, pieza['lista'])


def _cabecera(ident, h, f, pieza, frase, respuestas):
    """Lo que se le dice al modelo antes de cada hueco.

    Con el arbol, en vez de la lista de respuestas se le lee la expresion a
    medio construir, con la parte que se pregunta marcada [esto].
    """
    if ident == 'arbol':
        va = verbalizador.leer(arbol.parcial(h, f, pieza['lista'], arbol.tipo_raiz(pieza, f), h.get('_propio')),
                               f, pieza['lista'])
        return ('Listas y datos:\n%s\n\n%s\nSe va escribiendo, por partes. Lo que va: %s\n'
                'Se pregunta por la parte marcada [esto].\n' % (ficha.resumen(f), _contexto(pieza), va))
    return ('Listas y datos:\n%s\n\n%s\nSe obtiene %s.\n%s'
            % (ficha.resumen(f), _contexto(pieza), frase, _hasta_ahora(respuestas)))


def formulario(f, descripcion, pieza, ident, frase, forzados=None, azar=None):
    """Rellena la plantilla IDENT. Devuelve la candidata o None si no tiene sentido.

    FORZADOS fija la respuesta de algunos huecos (para las alternativas).
    AZAR (un random.Random) sortea cada menu segun sus probabilidades en vez
    de quedarse con la mas probable, y pide los valores con temperatura: lo
    usa la segunda vuelta de reintento.py.
    """
    forzados = forzados or {}
    # '_propio' es el dato que se esta calculando: las plantillas no lo
    # ofrecen como operando de si mismo.
    h, respuestas, dudas, conf = {'_propio': pieza.get('dato')}, [], [], 1.0
    for _ in range(MAX_HUECOS):
        spec = _siguiente(ident, h, f, pieza)
        if spec is None:
            break
        clase, clave, pregunta = spec[0], spec[1], spec[2]
        cabecera = _cabecera(ident, h, f, pieza, frase, respuestas)
        if clase == 'menu':
            opciones = spec[3]
            if not opciones:
                return None
            mensajes = contexto.mensajes(descripcion, '%sPregunta: %s\n%s\nContesta con la letra.'
                                         % (cabecera, pregunta, _menu_texto(opciones)))
            if clave in forzados:
                objetivo = forzados[clave]
                if isinstance(objetivo, list):
                    # Un hueco que se repite (los datos de un choque): el
                    # siguiente de la lista que no se haya dado, y luego "fin".
                    objetivo = next((v for v in objetivo if v not in h.get('datos_iguales', [])), '_fin')
                i = next((k for k, o in enumerate(opciones) if o[0] == objetivo), 0)
                probs = [1.0 if k == i else 0.0 for k in range(len(opciones))]
                if GRABADOR and len(opciones) > 1:
                    GRABADOR('menu', clave, mensajes, opciones, i)
            elif len(opciones) == 1:
                i, probs = 0, [1.0]
            else:
                i, probs = llm.elegir(mensajes, len(opciones))
                if azar is None:
                    i = max(range(len(opciones)), key=lambda k: probs[k])
                else:
                    i = reintento.sortear(probs, azar)
            plantillas.anotar(h, clave, opciones[i][0])
            respuestas.append((pregunta.rstrip('?¿').lstrip('¿'), opciones[i][1]))
            conf *= probs[i]
            dudas.append((probs[i], clave, [o[0] for o in sorted(zip(probs, opciones), key=lambda x: -x[0])]))
        else:
            numerico = spec[3]
            esquema = {'type': 'object', 'required': ['valor'],
                       'properties': {'valor': {'type': 'number'} if numerico
                                      else {'type': 'string', 'maxLength': 40}}}
            mensajes = contexto.mensajes(descripcion, '%sPregunta: %s Responde en JSON.' % (cabecera, pregunta))
            if clave in forzados:
                r = {'valor': forzados[clave]}
                if GRABADOR:
                    GRABADOR('valor', clave, mensajes, esquema, r)
            elif azar is not None:
                r = llm.rellenar(mensajes, esquema, 60, temperatura=reintento.TEMPERATURA,
                                 semilla=azar.randrange(1 << 30)) or {}
            else:
                r = llm.rellenar(mensajes, esquema, 60) or {}
            plantillas.anotar(h, clave, r.get('valor', ''))
            respuestas.append((pregunta.rstrip('?¿').lstrip('¿'), str(r.get('valor', ''))))
    try:
        expr = _construir(ident, h, f, pieza)
    except (KeyError, TypeError, ValueError):
        return None
    return {'plantilla': ident, 'expr': expr, 'conf': conf, 'huecos': h, 'dudas': dudas,
            'forzados': dict(forzados)}


def _alternativas(f, descripcion, pieza, base, ya):
    """Variantes de BASE cambiando el hueco mas dudoso (luego el segundo)."""
    res = []
    posicion = {id(d): k for k, d in enumerate(base['dudas'])}
    for duda in sorted(base['dudas'], key=lambda x: x[0]):
        prob, clave, orden = duda
        if clave == '_choque':
            continue
        anteriores = {c: o[0] for _, c, o in base['dudas'][:posicion[id(duda)]] if c != '_choque'}
        for alternativa in orden[1:3]:
            forzados = dict(base['forzados'], **anteriores, **{clave: alternativa})
            c = formulario(f, descripcion, pieza, base['plantilla'],
                           dict(plantillas.menu(pieza['tipo'])).get(base['plantilla'], ''), forzados)
            if c and c['expr'] not in ya:
                c['conf'] = base['conf'] * (1 - prob)
                res.append(c)
                ya.add(c['expr'])
            if len(res) >= 2:
                return res
    return res


def _que_pide(pieza):
    if pieza['tipo'] == 'calculo':
        return 'el dato "%s" (%s) de "%s": %s' % (pieza['dato'], pieza['etiqueta'], pieza['lista'],
                                                  pieza['cita'] or pieza['etiqueta'])
    return 'avisar "%s" en "%s" cuando %s' % (pieza['mensaje'], pieza['lista'], pieza['cuando'] or pieza['mensaje'])


def juzgar(f, descripcion, pieza, candidatas):
    """Ordena CANDIDATAS por lo que el modelo cree que dicen lo que se pide.

    Cada candidata se lee en espanol (verbalizador.py) y el modelo elige en un
    menu cual describe lo que pide la persona. Devuelve [(probabilidad,
    candidata)] de mayor a menor; la opcion "ninguna" no cuenta.
    """
    frases = [verbalizador.leer(c['expr'], f, pieza['lista']) for c in candidatas]
    mensajes, n = pregunta_de_juez(f, descripcion, pieza, frases)
    _, probs = llm.elegir(mensajes, n)
    for c, t in zip(candidatas, frases):
        c['frase'] = t
    return sorted(zip(probs[:-1], candidatas), key=lambda x: -x[0])


def pregunta_de_tipo(f, descripcion, pieza):
    """Los mensajes de "¿como se obtiene?" (que tipo de pieza es) y su menu."""
    opciones_ = plantillas.menu(pieza['tipo'])
    pregunta = ('Listas y datos:\n%s\n\n%s\nPregunta: ¿cómo se obtiene?\n%s\nContesta con la letra.'
                % (ficha.resumen(f), _contexto(pieza), _menu_texto(opciones_)))
    return contexto.mensajes(descripcion, pregunta), opciones_


def pregunta_de_juez(f, descripcion, pieza, frases):
    """Los mensajes del juez para unas candidatas ya leidas en espanol."""
    menu = frases + ['ninguna de estas']
    pregunta = ('Listas y datos:\n%s\n\nSe busca %s.\nPregunta: ¿cuál de estas frases describe exactamente '
                'lo que pide la persona?\n%s\nContesta con la letra.'
                % (ficha.resumen(f), _que_pide(pieza),
                   '\n'.join('%s) %s' % (llm.LETRAS[i], t) for i, t in enumerate(menu))))
    return contexto.mensajes(descripcion, pregunta), len(menu)


def resolver_con_juez(f, descripcion, pieza, usuario, preguntas, umbral=UMBRAL_JUEZ):
    """Como RESOLVER, pero la eleccion la hace el juez sobre varias candidatas."""
    mensajes, opciones_ = pregunta_de_tipo(f, descripcion, pieza)
    _, probs = llm.elegir(mensajes, len(opciones_))
    tipos = [i for i in sorted(range(len(opciones_)), key=lambda i: -probs[i])
             if opciones_[i][0] != 'otra' and probs[i] >= 0.01]
    candidatas, ya = [], set()
    for i in tipos[:3]:
        base = formulario(f, descripcion, pieza, opciones_[i][0], opciones_[i][1])
        if not base or base['expr'] in ya:
            continue
        candidatas.append(base)
        ya.add(base['expr'])
        candidatas += _alternativas(f, descripcion, pieza, base, ya)
        if len(candidatas) >= MAX_CANDIDATAS_JUEZ - 1:
            break
    candidatas += _escrita(f, descripcion, pieza, ya)
    return _decidir(f, descripcion, pieza, candidatas, usuario, preguntas, umbral)


def resolver_con_arbol(f, descripcion, pieza, usuario, preguntas, umbral=UMBRAL_JUEZ):
    """La pieza con el constructor recursivo: la mejor, sus variantes y el juez.

    Si el modelo dice que la pieza no se puede escribir con las opciones
    ("de otra forma"), queda pendiente: mejor eso que forzar candidatas que
    no pueden ser buenas.
    """
    base = formulario(f, descripcion, pieza, 'arbol', '')
    if base is None:
        # "De otra forma": la escrita de una vez es justo para esto.
        nuevas = _escrita(f, descripcion, pieza, set())
        nuevas += _segunda_vuelta(f, descripcion, pieza, 'arbol', '', {c['expr'] for c in nuevas})
        if not nuevas:
            return {'plantilla': 'otra', 'expr': None, 'conf': 0.0, 'candidatas': []}
        return _decidir(f, descripcion, pieza, nuevas, usuario, preguntas, umbral, reintentar=False)
    candidatas, ya = [base], {base['expr']}
    candidatas += _alternativas(f, descripcion, pieza, base, ya)
    candidatas += _escrita(f, descripcion, pieza, ya)
    return _decidir(f, descripcion, pieza, candidatas, usuario, preguntas, umbral)


def _escrita(f, descripcion, pieza, ya):
    """[la candidata escrita de una vez] si la opcion "directo" esta encendida y es nueva; si no, []."""
    if not interruptores.activa('directo'):
        return []
    c = directo.candidata(f, descripcion, pieza)
    if not c or c['expr'] in ya:
        return []
    ya.add(c['expr'])
    return [c]


def _segunda_vuelta(f, descripcion, pieza, ident, frase, ya):
    """Candidatas sorteadas si la opcion "reintento" esta encendida; si no, ninguna."""
    if not interruptores.activa('reintento'):
        return []
    return reintento.candidatas(formulario, f, descripcion, pieza, ident, frase, ya)


def _ofrecer(pieza, ordenadas, usuario, preguntas, segunda=False):
    """El usuario elige entre las candidatas ORDENADAS, en tandas. None si ninguna."""
    for k in range(0, len(ordenadas), POR_TANDA):
        tanda = [c for _, c in ordenadas[k:k + POR_TANDA]]
        r = usuario.elegir_expresion(pieza, [c['expr'] for c in tanda],
                                         [c.get('frase') or c['expr'] for c in tanda])
        pregunta = {'etapa': pieza['tipo'], 'lista': pieza['lista'],
                    'pieza': pieza.get('dato') or pieza.get('nombre'), 'respuesta': r,
                    'frases': [c['frase'] for c in tanda]}
        if segunda:
            pregunta['reintento'] = True
        preguntas.append(pregunta)
        if r != 'ninguna':
            return tanda[r]
    return None


def _decidir(f, descripcion, pieza, candidatas, usuario, preguntas, umbral, reintentar=True):
    """El juez ordena las candidatas; si duda, el usuario elige entre ellas.

    Si las rechaza todas y REINTENTAR, se le ofrece una segunda vuelta de
    candidatas sorteadas (solo con la opcion "reintento"). Si aun asi no
    acepta ninguna, con la opcion "sin-descartar" la pieza no se tira: se
    queda con todas las candidatas en orden, marcada "dudosa", y el armado
    pone la primera que compile con un ";; revisar" encima.
    """
    candidatas = candidatas[:MAX_CANDIDATAS_JUEZ]
    if not candidatas:
        return {'plantilla': 'ninguna', 'expr': None, 'conf': 0.0, 'candidatas': []}
    ordenadas = juzgar(f, descripcion, pieza, candidatas)
    if interruptores.activa('confirmar') and usuario.contesta:
        return _confirmar(f, pieza, ordenadas, usuario, preguntas)
    conf, elegida = ordenadas[0]
    vistas = [c for _, c in ordenadas]
    if conf < umbral and usuario.contesta:
        elegida = _ofrecer(pieza, ordenadas, usuario, preguntas)
        if elegida is None and reintentar:
            ident = candidatas[0]['plantilla']
            frase = '' if ident == 'arbol' else dict(plantillas.menu(pieza['tipo'])).get(ident, '')
            nuevas = _segunda_vuelta(f, descripcion, pieza, ident, frase, {c['expr'] for c in candidatas})
            if nuevas:
                ordenadas = juzgar(f, descripcion, pieza, nuevas[:MAX_CANDIDATAS_JUEZ])
                conf = ordenadas[0][0]
                vistas += [c for _, c in ordenadas]
                elegida = _ofrecer(pieza, ordenadas, usuario, preguntas, segunda=True)
        if elegida is None and interruptores.activa('sin-descartar'):
            return {'plantilla': vistas[0]['plantilla'], 'expr': vistas[0]['expr'], 'conf': 0.0,
                    'frase': vistas[0]['frase'], 'candidatas': [c['expr'] for c in vistas], 'dudosa': True}
        if elegida is None:
            return {'plantilla': 'rechazada', 'expr': None, 'conf': 0.0, 'candidatas': []}
    resto = [c['expr'] for _, c in ordenadas if c is not elegida]
    return {'plantilla': elegida['plantilla'], 'expr': elegida['expr'], 'conf': conf,
            'frase': elegida['frase'], 'candidatas': [elegida['expr']] + resto}


def _confirmar(f, pieza, ordenadas, usuario, preguntas):
    """Con la opcion "confirmar": el usuario confirma con un ejemplo o la pieza queda pendiente.

    La pieza confirmada lleva solo su expresion como candidata: el armado no
    puede cambiarla por otra que el usuario no vio (confirmacion.py).
    """
    elegida = confirmacion.confirmar(f, pieza, [c for _, c in ordenadas], usuario, preguntas)
    if elegida is None:
        return {'plantilla': 'pendiente', 'expr': None, 'conf': 0.0, 'candidatas': [], 'pendiente': True}
    conf = next(p for p, c in ordenadas if c is elegida)
    return {'plantilla': elegida['plantilla'], 'expr': elegida['expr'], 'conf': conf,
            'frase': elegida.get('frase'), 'candidatas': [elegida['expr']], 'confirmada': True}


def resolver(f, descripcion, pieza, usuario, preguntas, umbral=UMBRAL):
    """La expresion de PIEZA ({'tipo': 'calculo'|'condicion', ...}) y sus candidatas."""
    import dagger  # aqui y no arriba: dagger importa este modulo
    if dagger.activo() and getattr(usuario, 'contesta', False):
        dagger.grabar_pieza(f, descripcion, pieza, usuario)
    if interruptores.activa('hibrido'):
        # Primero las plantillas (pocos huecos, cubren la mayoria); el arbol
        # solo si con ellas la pieza se iba a perder.
        r = resolver_con_juez(f, descripcion, pieza, usuario, preguntas)
        if r['plantilla'] in ('rechazada', 'ninguna'):
            r = resolver_con_arbol(f, descripcion, pieza, usuario, preguntas)
            r['via'] = 'arbol'
        return r
    if interruptores.activa('arbol'):
        return resolver_con_arbol(f, descripcion, pieza, usuario, preguntas)
    if interruptores.activa('juez'):
        return resolver_con_juez(f, descripcion, pieza, usuario, preguntas)
    mensajes, opciones = pregunta_de_tipo(f, descripcion, pieza)
    _, probs = llm.elegir(mensajes, len(opciones))
    tipos = [i for i in sorted(range(len(opciones)), key=lambda i: -probs[i])
             if opciones[i][0] != 'otra' and probs[i] >= 0.01]

    def mejor_de_siguiente_tipo():
        while tipos:
            i = tipos.pop(0)
            c = formulario(f, descripcion, pieza, opciones[i][0], opciones[i][1])
            if c:
                c['conf'] *= probs[i]
                return c
        return None

    candidatas = []
    primera = mejor_de_siguiente_tipo()
    if primera:
        candidatas.append(primera)
    elegida = primera
    r = None
    if (primera is None or primera['conf'] < umbral) and usuario.contesta:
        elegida, ya, vistas = None, {c['expr'] for c in candidatas}, 0
        for _ in range(TANDAS):
            # Se completa la tanda: variantes de las candidatas y otro tipo.
            for base in list(candidatas):
                if len(candidatas) >= vistas + POR_TANDA:
                    break
                candidatas += _alternativas(f, descripcion, pieza, base, ya)[:vistas + POR_TANDA - len(candidatas)]
            while len(candidatas) < vistas + POR_TANDA:
                c = mejor_de_siguiente_tipo()
                if c is None:
                    break
                if c['expr'] not in ya:
                    candidatas.append(c)
                    ya.add(c['expr'])
            tanda = candidatas[vistas:vistas + POR_TANDA]
            if not tanda:
                break
            r = usuario.elegir_expresion(pieza, [c['expr'] for c in tanda],
                                             [c.get('frase') or c['expr'] for c in tanda])
            if r is None:
                elegida = candidatas[0]
                break
            preguntas.append({'etapa': pieza['tipo'], 'lista': pieza['lista'],
                              'pieza': pieza.get('dato') or pieza.get('nombre'), 'respuesta': r})
            if r != 'ninguna':
                elegida = tanda[r]
                break
            vistas += len(tanda)
        if elegida is None and candidatas and r != 'ninguna':
            elegida = candidatas[0]
    if elegida is None:
        return {'plantilla': 'rechazada' if candidatas else 'ninguna', 'expr': None, 'conf': 0.0,
                'candidatas': []}
    resto = [c['expr'] for c in candidatas if c is not elegida]
    return {'plantilla': elegida['plantilla'], 'expr': elegida['expr'], 'conf': elegida['conf'],
            'huecos': {k: v for k, v in elegida['huecos'].items() if not k.startswith('_')},
            'candidatas': [elegida['expr']] + resto}
