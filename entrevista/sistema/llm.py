"""Cliente del servidor de llama.cpp.

Una sola responsabilidad: hablar con llama-server por su API compatible con
OpenAI. Tres formas de preguntar, las tres con decodificacion voraz:

- elegir: el modelo contesta una letra de un menu y se devuelven las
  probabilidades de todas las letras (antes de la gramatica), que dicen
  cuanto duda;
- rellenar: el modelo contesta un JSON que cumple un JSON Schema;
- escribir: texto restringido por una gramatica GBNF.

Cada llamada queda anotada en CONTABILIDAD (tokens y tiempos).
"""

import json
import math
import os
import time
import urllib.request

BASE = os.environ.get('NLBENCH_LLM', 'http://llm:8080')
LETRAS = 'ABCDEFGHIJKLMNOPQRSTUVWXYZ'
CONTABILIDAD = []


def _pedir(cuerpo, timeout=900):
    cuerpo = dict({'temperature': 0}, **cuerpo)
    cuerpo.update(cache_prompt=True, chat_template_kwargs={'enable_thinking': False})
    peticion = urllib.request.Request(
        BASE + '/v1/chat/completions', data=json.dumps(cuerpo).encode('utf-8'),
        headers={'Content-Type': 'application/json'})
    inicio = time.time()
    with urllib.request.urlopen(peticion, timeout=timeout) as r:
        datos = json.loads(r.read().decode('utf-8'))
    t = datos.get('timings', {})
    CONTABILIDAD.append({'tokens_prompt': t.get('prompt_n', 0), 'tokens_cache': t.get('cache_n', 0),
                         'tokens_salida': t.get('predicted_n', 0), 'ms_prompt': t.get('prompt_ms', 0.0),
                         'ms_salida': t.get('predicted_ms', 0.0), 'segundos': time.time() - inicio})
    return datos['choices'][0]


def elegir(mensajes, n):
    """Indice de la opcion elegida entre N letras, y la probabilidad de cada una.

    Las probabilidades son las del modelo antes de la gramatica,
    renormalizadas entre las N letras validas.
    """
    letras = LETRAS[:n]
    gramatica = 'root ::= ' + ' | '.join('"%s"' % x for x in letras) + '\n'
    eleccion = _pedir({'messages': mensajes, 'max_tokens': 1, 'grammar': gramatica,
                       'logprobs': True, 'top_logprobs': 20})
    probs = dict.fromkeys(letras, 0.0)
    contenido = (eleccion.get('logprobs') or {}).get('content') or []
    if contenido:
        for alt in contenido[0].get('top_logprobs', []):
            tok = alt['token'].strip()
            if tok in probs:
                probs[tok] = max(probs[tok], math.exp(alt['logprob']))
    total = sum(probs.values())
    elegida = (eleccion['message'].get('content') or letras[0]).strip()[:1] or letras[0]
    if total <= 0:
        return letras.index(elegida), [1.0 if x == elegida else 0.0 for x in letras]
    lista = [probs[x] / total for x in letras]
    return letras.index(elegida), lista


def elegir_varios(mensajes, claves, n):
    """Como ELEGIR, pero una letra por cada clave, en una sola llamada.

    El modelo escribe "clave: LETRA" en una linea por clave, en el orden de
    CLAVES (lo fuerza la gramatica). Devuelve, por clave, (indice, probs).
    """
    letras = LETRAS[:n]
    lineas = ' '.join('"%s: " letra "\\n"' % c.replace('"', '') for c in claves)
    gramatica = 'root ::= %s\nletra ::= %s\n' % (lineas, ' | '.join('"%s"' % x for x in letras))
    eleccion = _pedir({'messages': mensajes, 'max_tokens': 12 * len(claves) + 20,
                       'grammar': gramatica, 'logprobs': True, 'top_logprobs': 20})
    contenido = (eleccion.get('logprobs') or {}).get('content') or []
    texto, resultados = '', []
    for t in contenido:
        # La ficha de la letra puede traer pegado el espacio (" B").
        tras_dos_puntos = texto.endswith(': ') or (texto.endswith(':') and t['token'].startswith(' '))
        if tras_dos_puntos and t['token'].strip() in letras and len(resultados) < len(claves):
            probs = dict.fromkeys(letras, 0.0)
            for alt in t.get('top_logprobs', []):
                tok = alt['token'].strip()
                if tok in probs:
                    probs[tok] = max(probs[tok], math.exp(alt['logprob']))
            total = sum(probs.values()) or 1.0
            elegida = letras.index(t['token'].strip())
            lista = [probs[x] / total for x in letras] if sum(probs.values()) else \
                [1.0 if i == elegida else 0.0 for i in range(n)]
            resultados.append((elegida, lista))
        texto += t['token']
    # Si algo fallo al leer las probabilidades, se lee el texto.
    if len(resultados) < len(claves):
        resultados = []
        for linea in (eleccion['message'].get('content') or '').splitlines():
            x = linea.rsplit(':', 1)[-1].strip()[:1]
            i = letras.index(x) if x in letras else 0
            resultados.append((i, [1.0 if j == i else 0.0 for j in range(n)]))
        resultados += [(0, [1.0] + [0.0] * (n - 1))] * (len(claves) - len(resultados))
    return resultados


def cerrar_json(texto):
    """Lee un JSON que se corto por el tope de fichas (ver banco anterior)."""
    for fin in range(len(texto), 0, -1):
        if texto[fin - 1] not in '}]"0123456789el':
            continue
        trozo = texto[:fin]
        pila, en_cadena, escape = [], False, False
        for c in trozo:
            if en_cadena:
                if escape:
                    escape = False
                elif c == '\\':
                    escape = True
                elif c == '"':
                    en_cadena = False
            elif c == '"':
                en_cadena = True
            elif c in '{[':
                pila.append(c)
            elif c in '}]' and pila:
                pila.pop()
        if en_cadena:
            continue
        try:
            return json.loads(trozo + ''.join('}' if c == '{' else ']' for c in reversed(pila)))
        except json.JSONDecodeError:
            continue
    return None


def rellenar(mensajes, esquema, max_tokens=800, temperatura=0, semilla=None):
    """El JSON que contesta el modelo, forzado por ESQUEMA, ya leido.

    Con TEMPERATURA > 0 (y una SEMILLA, para que sea reproducible) sirve para
    pedir varias respuestas distintas y votar.
    """
    cuerpo = {'messages': mensajes, 'max_tokens': max_tokens, 'temperature': temperatura,
              'response_format': {'type': 'json_object', 'schema': esquema}}
    if semilla is not None:
        cuerpo['seed'] = semilla
    eleccion = _pedir(cuerpo)
    texto = eleccion['message'].get('content') or ''
    try:
        return json.loads(texto)
    except json.JSONDecodeError:
        return cerrar_json(texto)


def escribir(mensajes, gramatica, max_tokens=160):
    """Texto libre restringido por una gramatica GBNF."""
    eleccion = _pedir({'messages': mensajes, 'max_tokens': max_tokens, 'grammar': gramatica})
    return (eleccion['message'].get('content') or '').strip()


def esperar_servidor(intentos=120):
    for _ in range(intentos):
        try:
            with urllib.request.urlopen(BASE + '/health', timeout=5) as r:
                if json.loads(r.read().decode()).get('status') == 'ok':
                    return True
        except Exception:
            pass
        time.sleep(2)
    return False
