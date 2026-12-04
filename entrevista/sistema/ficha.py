"""La ficha: lo que el sistema va entendiendo de la situacion.

Una sola responsabilidad: la estructura de datos que las etapas van
rellenando y el generador convierte en Lisp, con sus utilidades (nombres
validos, busquedas, el resumen en texto que se le ensena al modelo).

Forma:
  {'titulo': str,
   'constantes': [{'nombre', 'etiqueta', 'valor', 'editable'}],
   'listas': [{'nombre', 'etiqueta', 'resumen': bool, 'cita',
               'datos': [{'nombre', 'etiqueta', 'cita',
                          'rol': 'fijo'|'entrada'|'derivado', 'tipo',
                          'dominio': None | {'valores': [...]} | {'lista': nombre},
                          'calculo': None | {'plantilla', 'huecos', 'expr', 'candidatas'}}]}],
   'avisos': [{'nombre', 'lista', 'cuando', 'campos', 'gravedad', 'mensaje',
               'condicion': None | {...como calculo...}}],
   'vistas': [{'lista', 'tipo': 'lista'|'agrupada'|'cuadricula', 'etiqueta',
               'agrupar_por', 'filas', 'columnas', 'muestra', 'una_por'}]}
"""

import re
import unicodedata

TIPOS = ['texto', 'entero', 'numero', 'fecha', 'hora', 'booleano']
NUMERICOS = {'entero', 'numero'}
PROHIBIDAS = {'aviso', 'avisos', 'alerta', 'alertas', 'marca', 'marcas', 'vista', 'vistas',
              'hoja', 'hojas', 'pantalla', 'pantallas'}


def slug(texto, defecto='x'):
    """Un nombre valido del lenguaje: minusculas, sin tildes, con guiones."""
    s = unicodedata.normalize('NFKD', str(texto or '')).encode('ascii', 'ignore').decode().lower()
    s = re.sub(r'[^a-z0-9]+', '-', s).strip('-')
    if not s or not s[0].isalpha():
        s = defecto + ('-' + s if s else '')
    return s[:40]


def nueva(titulo=''):
    return {'titulo': titulo, 'constantes': [], 'listas': [], 'avisos': [], 'vistas': []}


def lista(f, nombre):
    return next((l for l in f['listas'] if l['nombre'] == nombre), None)


def dato(f, nombre_lista, nombre):
    l = lista(f, nombre_lista)
    return next((d for d in l['datos'] if d['nombre'] == nombre), None) if l else None


def unico(nombre, usados):
    """NOMBRE, o NOMBRE-2, -3... si ya esta en USADOS."""
    base, n = nombre, 2
    while nombre in usados:
        nombre = '%s-%d' % (base, n)
        n += 1
    return nombre


def describir_dato(d):
    partes = []
    if d.get('tipo') and d['tipo'] != 'texto':
        partes.append({'entero': 'número entero', 'numero': 'número', 'fecha': 'fecha',
                       'hora': 'hora', 'booleano': 'sí o no'}[d['tipo']])
    if d.get('rol'):
        partes.append({'fijo': 'se sabe', 'entrada': 'lo escribe el usuario',
                       'derivado': 'se calcula'}[d['rol']])
    if d.get('dominio') and d['dominio'].get('valores'):
        partes.append('/'.join(str(v) for v in d['dominio']['valores']))
    return '%s (%s)' % (d['nombre'], ', '.join(partes)) if partes else d['nombre']


def resumen(f, con_datos=True):
    """Lo entendido hasta ahora, en pocas lineas, para ponerlo en un prompt."""
    lineas = []
    for l in f['listas']:
        if con_datos and l['datos']:
            lineas.append('- %s%s: %s' % (l['nombre'], ' (resumen general)' if l.get('resumen') else '',
                                          ', '.join(describir_dato(d) for d in l['datos'])))
        else:
            lineas.append('- %s%s' % (l['nombre'], ' (resumen general)' if l.get('resumen') else ''))
    if f['constantes']:
        lineas.append('Números fijos: ' + ', '.join('%s = %s' % (k['nombre'], k['valor'])
                                                   for k in f['constantes']))
    return '\n'.join(lineas)
