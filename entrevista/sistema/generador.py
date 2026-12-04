"""De la ficha al texto en el lenguaje.

Una sola responsabilidad: escribir la forma (defsituacion ...) de una ficha,
de manera determinista. Lo que el modelo no tiene que decidir lo decide
este modulo: la clave de cada lista (que tiene que cubrir los ejes de una
cuadricula), el dominio de lo que se escoge de otra lista, el :entrada t de
las vistas, y una vista por defecto para toda lista que no tenga.

ELEGIDAS dice que expresion lleva cada pieza: ('dato', lista, nombre) o
('aviso', nombre) -> texto, o None para omitirla (un dato calculado sin
expresion lleva "" y se mantiene; un aviso sin condicion no se escribe).
Con la opcion "confirmar", un dato calculado sin expresion se escribe como
dato que rellena el usuario: la hoja queda utilizable aunque nadie haya
confirmado como se calcula (confirmacion.py). En una lista de resumen no se
puede, porque no tiene filas que escribir, y sigue llevando "".
VISTAS, si se da, es el conjunto de indices de vista que se escriben.
"""

import ficha
import opciones

PREFERIDAS_COMO_CLAVE = ('codigo', 'id', 'numero', 'ficha', 'nombre', 'chapa', 'carne', 'clave')


def _cadena(texto):
    return '"%s"' % str(texto or '').replace('\\', '\\\\').replace('"', '\\"')


def asignar_claves(f):
    """Pone 'clave' a cada lista que no sea resumen (heuristica, sin modelo)."""
    for l in f['listas']:
        if l.get('resumen') or not l['datos']:
            l['clave'] = []
            continue
        cuadricula = next((v for v in f['vistas'] if v['lista'] == l['nombre'] and v['tipo'] == 'cuadricula'
                           and _vista_valida(l, v)), None)
        if cuadricula:
            l['clave'] = [x for x in (cuadricula['una_por'], cuadricula['filas'], cuadricula['columnas']) if x]
            continue
        fijos = [d['nombre'] for d in l['datos'] if d['rol'] == 'fijo']
        preferida = next((n for p in PREFERIDAS_COMO_CLAVE for n in fijos if n == p or n.startswith(p)), None)
        l['clave'] = [preferida or (fijos[0] if fijos else l['datos'][0]['nombre'])]


def _vista_valida(l, v):
    datos = {d['nombre'] for d in l['datos']}
    if v['tipo'] == 'cuadricula':
        ejes = [v['filas'], v['columnas'], v['muestra']]
        return all(x in datos for x in ejes) and len(set(ejes)) == 3 and \
            (not v['una_por'] or (v['una_por'] in datos and v['una_por'] not in ejes))
    if v['tipo'] == 'agrupada':
        return v['agrupar_por'] in datos
    return True


def _con_entrada(l, elegidas):
    """Cierto si en L escribe el usuario algo (tambien un calculo pendiente)."""
    return any(d['rol'] == 'entrada' or (elegidas is not None and pendiente(l, d, elegidas))
               for d in l['datos'])


def vistas_escritas(f, elegidas=None):
    """Las vistas que se escriben, en texto: las validas y una por lista sin vista.

    Con ELEGIDAS, una lista con un calculo pendiente cuenta como lista en la
    que se escribe (pendiente()).
    """
    res, con_vista, vistas_ya = [], set(), set()
    for i, v in enumerate(f['vistas']):
        l = ficha.lista(f, v['lista'])
        if not l or not l['datos'] or not _vista_valida(l, v):
            continue
        firma = (v['lista'], v['tipo'], v['agrupar_por'], v['filas'], v['columnas'], v['muestra'], v['una_por'])
        if firma in vistas_ya:
            continue
        vistas_ya.add(firma)
        entrada = _con_entrada(l, elegidas)
        texto = '(vista vista-%d :de %s :etiqueta %s' % (i + 1, l['nombre'], _cadena(v['etiqueta']))
        if entrada:
            texto += ' :entrada t'
        if v['tipo'] == 'cuadricula':
            texto += ' :filas %s :columnas %s :muestra %s' % (v['filas'], v['columnas'], v['muestra'])
        elif v['tipo'] == 'agrupada':
            texto += ' :agrupada-por %s' % v['agrupar_por']
        # Una vista por cada valor de un dato: vale para cualquier forma.
        if v['una_por'] and v['una_por'] in {d['nombre'] for d in l['datos']}:
            texto += ' :secciones %s' % v['una_por']
        res.append(texto + ')')
        con_vista.add(l['nombre'])
    for l in f['listas']:
        if l['datos'] and l['nombre'] not in con_vista:
            entrada = _con_entrada(l, elegidas)
            res.append('(vista lista-%s :de %s :etiqueta %s%s)' % (
                l['nombre'], l['nombre'], _cadena(l['etiqueta']), ' :entrada t' if entrada else ''))
    return res


# Encima de una expresion que nadie confirmo (opcion "sin-descartar" de
# piezas.py). Va en su propia linea: al final de una linea se comeria el
# parentesis que cierra la forma.
REVISAR = ';; revisar: nadie confirmo esta expresion'


def _dudosa(pieza):
    return bool(pieza and pieza.get('dudosa'))


def pendiente(l, d, elegidas):
    """Cierto si D es un calculo sin expresion que pasa a escribirlo el usuario."""
    return (d['rol'] == 'derivado' and not l.get('resumen') and opciones.activa('confirmar')
            and not elegidas.get(('dato', l['nombre'], d['nombre'])))


def _campo(f, l, d, elegidas):
    rol = d['rol'] or 'fijo'
    if l.get('resumen'):
        rol = 'derivado'
    if pendiente(l, d, elegidas):
        rol = 'entrada'
    texto = '    (campo %s :rol %s' % (d['nombre'], rol)
    if d['tipo'] and d['tipo'] != 'texto':
        texto += ' :tipo %s' % d['tipo']
    texto += ' :etiqueta %s' % _cadena(d['etiqueta'])
    dom = d.get('dominio') or {}
    if rol == 'entrada' and dom.get('valores'):
        texto += ' :dominio (uno-de %s)' % ' '.join(_cadena(v) for v in dom['valores'])
    elif rol == 'entrada' and dom.get('lista'):
        destino = ficha.lista(f, dom['lista'])
        if destino and destino.get('clave'):
            texto += ' :dominio (los %s de %s)' % (destino['clave'][0], destino['nombre'])
    if rol == 'derivado':
        expr = elegidas.get(('dato', l['nombre'], d['nombre']))
        if expr and _dudosa(d.get('calculo')):
            texto += '\n           ' + REVISAR
        texto += '\n           ' + (expr or '""')
    return texto + ')'


def lisp(f, elegidas, vistas=None):
    """El texto (defsituacion ...) de la ficha F con las expresiones ELEGIDAS."""
    partes = ['(defsituacion %s (:etiqueta %s)' % (ficha.slug(f['titulo'], 'situacion'),
                                                   _cadena(f['titulo']))]
    for k in f['constantes']:
        partes.append('  (parametro %s :tipo numero :valor %s%s :etiqueta %s)' % (
            k['nombre'], k['valor'], ' :rol entrada' if k.get('editable') else '', _cadena(k['etiqueta'])))
    for l in f['listas']:
        if not l['datos']:
            continue
        lineas = ['  (coleccion %s' % l['nombre'], '    (:etiqueta %s)' % _cadena(l['etiqueta'])]
        if l.get('resumen'):
            lineas.append('    (:una-sola-fila)')
        elif l.get('clave'):
            lineas.append('    (:clave %s)' % ' '.join(l['clave']))
        lineas += [_campo(f, l, d, elegidas) for d in l['datos']]
        partes.append('\n'.join(lineas) + ')')
    for a in f['avisos']:
        expr = elegidas.get(('aviso', a['nombre']))
        if not expr:
            continue
        revisar = REVISAR + '\n             ' if _dudosa(a.get('condicion')) else ''
        partes.append('  (marca %s\n    :en %s\n    :cuando %s%s\n    :sobre (%s)\n    :severidad %s\n'
                      '    :explica %s)' % (a['nombre'], a['lista'], revisar, expr, ' '.join(a['campos']),
                                            a['gravedad'], _cadena(a['mensaje'])))
    for i, v in enumerate(vistas_escritas(f, elegidas)):
        if vistas is None or i in vistas:
            partes.append('  ' + v)
    return '\n'.join(partes) + ')'
