"""Una entrevista con una persona de verdad contestando en la terminal.

Una sola responsabilidad: leer la descripcion de una persona, entrevistarla
con humano.py, validar el programa que sale y guardarlo todo para
revisarlo despues: el programa, las preguntas con sus respuestas y lo que
tardo cada una. No puntua: no hay solucion de referencia.

Uso: python3 entrevista_humana.py DESCRIPCION.txt CARPETA-DE-SALIDA
  (con el servidor del modelo en NLBENCH_LLM, el validador en
  NLBENCH_VALIDADOR y las opciones en NLBENCH_OPCIONES; lo prepara todo
  probar-con-persona.sh)
"""

import json
import os
import sys
import time
import traceback

import entrevista
import humano
import llm
from validar import validar


def main():
    ruta, carpeta = sys.argv[1], sys.argv[2]
    descripcion = open(ruta, encoding='utf-8').read().strip()
    os.makedirs(carpeta, exist_ok=True)
    nombre = os.path.splitext(os.path.basename(ruta))[0]
    if not llm.esperar_servidor():
        sys.exit('El servidor del modelo no responde')
    print('Lo que contaste:\n\n%s\n' % descripcion)
    print('Ahora te haré unas preguntas. Enter sin escribir nada = está bien así (o "no sé").')
    persona = humano.Humano()
    inicio = time.time()
    texto, ficha, preguntas, detalles, error = None, None, [], {}, None
    try:
        texto, ficha, preguntas, detalles = entrevista.entrevistar(descripcion, persona)
    except Exception:
        error = traceback.format_exc()[-2000:]
    veredicto = validar(texto) if texto else {'etapa': 'sin-salida', 'mensajes': [], 'avisos': []}
    registro = {'descripcion': descripcion, 'opciones': sorted(os.environ.get('NLBENCH_OPCIONES', '').split(',')),
                'texto': texto, 'ficha': ficha, 'preguntas': preguntas, 'conversacion': persona.registro,
                'veredicto': veredicto, 'segundos': round(time.time() - inicio, 1), 'detalles': detalles,
                'error': error}
    with open(os.path.join(carpeta, nombre + '.json'), 'w', encoding='utf-8') as f:
        json.dump(registro, f, ensure_ascii=False, indent=1)
    if texto:
        with open(os.path.join(carpeta, nombre + '.lisp'), 'w', encoding='utf-8') as f:
            f.write(texto)
    print('\nListo en %.0f minutos. La hoja %s.' % (
        registro['segundos'] / 60, 'se puede abrir' if veredicto['etapa'] == 'ok' else
        'NO se pudo generar bien (%s)' % veredicto['etapa']))
    contar_pendientes(detalles.get('pendientes') or [])
    print('Guardado en %s/%s.*' % (carpeta, nombre))


def contar_pendientes(pendientes):
    """Le dice a la persona, en sus palabras, lo que la hoja no hace sola."""
    if not pendientes:
        return
    print('\nLo que la hoja no hace sola, porque no quedó confirmado:')
    for p in pendientes:
        if p['tipo'] == 'aviso':
            print('  - No avisa «%s» en «%s».' % (p['mensaje'], p['lista']))
        elif p.get('a_mano'):
            print('  - «%s» en «%s» no se calcula: es una columna para que la rellenes tú.'
                  % (p['dato'], p['lista']))
        else:
            print('  - «%s» en «%s» queda vacío.' % (p['dato'], p['lista']))


if __name__ == '__main__':
    main()
