"""De una forma defsituacion leida a una estructura comparable.

Una sola responsabilidad: recorrer la lista que devuelve sexp.leer_todas y
quedarse con lo que se compara entre la salida de un modelo y la solucion de
referencia: colecciones, campos (rol, tipo, expresion), parametros, marcas y
vistas. Es tolerante: lo que no entiende lo ignora, porque tambien se usa
sobre salidas que el compilador rechaza.
"""


def _plist(elementos):
    """Pares :clave valor de una lista plana. Lo que no es par se devuelve aparte."""
    opciones, sueltos = {}, []
    i = 0
    while i < len(elementos):
        e = elementos[i]
        # Una palabra clave es un simbolo (no una Cadena) que empieza por ":".
        if type(e) is str and e.startswith(':') and i + 1 < len(elementos):
            opciones[e[1:]] = elementos[i + 1]
            i += 2
        else:
            sueltos.append(e)
            i += 1
    return opciones, sueltos


def _es_simbolo(x):
    return type(x) is str


def _campo(forma):
    nombre = forma[1] if len(forma) > 1 else None
    resto = forma[2:]
    opciones, sueltos = _plist(resto)
    expresion = sueltos[-1] if sueltos else None
    return {
        'nombre': nombre if _es_simbolo(nombre) else str(nombre),
        'rol': str(opciones.get('rol', '')),
        'tipo': str(opciones.get('tipo', 'texto')),
        'etiqueta': str(opciones.get('etiqueta', '')),
        'dominio': opciones.get('dominio'),
        'expresion': expresion,
    }


def _coleccion(forma):
    col = {'nombre': forma[1] if len(forma) > 1 else None, 'etiqueta': '',
           'clave': [], 'crece': False, 'derivada': False, 'campos': []}
    for e in forma[2:]:
        if not isinstance(e, list) or not e:
            continue
        cabeza = e[0]
        if cabeza == 'campo':
            col['campos'].append(_campo(e))
        elif cabeza == ':etiqueta' and len(e) > 1:
            col['etiqueta'] = str(e[1])
        elif cabeza == ':clave':
            col['clave'] = [x for x in e[1:] if _es_simbolo(x)]
        elif cabeza == ':crece':
            col['crece'] = True
        elif cabeza in (':una-sola-fila', ':una-fila-por'):
            col['derivada'] = True
    return col


def _cadenas(x):
    """Las cadenas literales que aparecen en X, unidas por espacios."""
    if isinstance(x, list):
        return ' '.join(t for t in (_cadenas(y) for y in x) if t)
    return str(x) if type(x) is not str and isinstance(x, str) else ''


def _marca(forma):
    opciones, _ = _plist(forma[2:])
    sobre = opciones.get('sobre', [])
    return {
        'explica_texto': (_cadenas(opciones.get('leyenda')) or _cadenas(opciones.get('explica'))).strip(),
        'nombre': forma[1] if len(forma) > 1 else None,
        'en': opciones.get('en'),
        'cuando': opciones.get('cuando'),
        'sobre': [x for x in sobre if _es_simbolo(x)] if isinstance(sobre, list) else [],
        'severidad': str(opciones.get('severidad', 'advertencia')),
    }


def _vista(forma):
    opciones, _ = _plist(forma[2:])
    return {
        'nombre': forma[1] if len(forma) > 1 else None,
        'de': opciones.get('de'),
        'cruzada': 'filas' in opciones,
        'agrupada': opciones.get('agrupada-por'),
        'entrada': opciones.get('entrada') == 't',
    }


def _parametro(forma):
    opciones, _ = _plist(forma[2:])
    return {'nombre': forma[1] if len(forma) > 1 else None,
            'valor': opciones.get('valor'), 'rol': str(opciones.get('rol', 'fijo'))}


def estructura(forma):
    """La estructura comparable de una forma (defsituacion ...) ya leida."""
    s = {'colecciones': [], 'marcas': [], 'vistas': [], 'parametros': []}
    if not isinstance(forma, list) or not forma or forma[0] != 'defsituacion':
        return s
    for e in forma[2:]:
        if not isinstance(e, list) or not e:
            continue
        if e[0] == 'coleccion':
            s['colecciones'].append(_coleccion(e))
        elif e[0] == 'marca':
            s['marcas'].append(_marca(e))
        elif e[0] == 'vista':
            s['vistas'].append(_vista(e))
        elif e[0] == 'parametro':
            s['parametros'].append(_parametro(e))
    # Una marca sin :en es de la coleccion que tenga los campos de :sobre.
    for m in s['marcas']:
        if m['en'] is None:
            for c in s['colecciones']:
                nombres = {f['nombre'] for f in c['campos']}
                if m['sobre'] and set(m['sobre']) <= nombres:
                    m['en'] = c['nombre']
                    break
    return s
