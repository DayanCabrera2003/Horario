"""Confirmar una pieza con un ejemplo, o dejarla pendiente.

Una sola responsabilidad: decidir que expresion lleva una pieza (un calculo
o la condicion de un aviso) preguntandole al usuario por un ejemplo, nunca
por la formula. Es la regla "ante la duda, quitar en vez de inventar":

  1. Se le ensenan unas filas inventadas y lo que saldria con la mejor
     candidata: "para Ana saldria 14, para Luis 20... ¿es asi?".
  2. Si dice que si, esa es la pieza, y solo esa: el armado no puede
     cambiarla luego por otra que nadie vio.
  3. Si dice que no, se pasa a la siguiente candidata que de algo distinto
     en esas filas (las que darian lo mismo quedan descartadas con ella).
  4. Si dice que no sabe, o rechaza MAX_PREGUNTAS ejemplos, o ninguna
     candidata se puede evaluar, la pieza queda pendiente: el calculo se
     convierte en una columna que el usuario rellena a mano y el aviso no se
     pone. Lo que entra en la hoja es solo lo que el usuario vio funcionar.

Se pregunta siempre, aunque el modelo este seguro: la seguridad del modelo
no es una garantia para el usuario; el ejemplo si.
"""

import ejemplo_de_pieza

MAX_PREGUNTAS = 3


def confirmar(f, pieza, candidatas, usuario, preguntas):
    """La candidata que el usuario confirma, o None si la pieza queda pendiente."""
    ejemplo, validas = ejemplo_de_pieza.preparar(f, pieza, candidatas)
    if ejemplo is None:
        # Ninguna candidata se puede evaluar: no hay nada que ensenar, y
        # tampoco nada que poner sin que nadie lo haya visto.
        return None
    rechazadas = set()
    hechas = 0
    for c, salida, cruda in zip(validas, ejemplo['salidas'], ejemplo['crudas']):
        salida = tuple(salida)
        if salida in rechazadas:
            continue
        if hechas == MAX_PREGUNTAS:
            break
        hechas += 1
        r = usuario.confirmar_ejemplo(pieza, dict(ejemplo, resultado=cruda, comparable=list(salida),
                                                  expr=c['expr']))
        preguntas.append({'etapa': pieza['tipo'], 'lista': pieza['lista'], 'ejemplo': True,
                          'pieza': pieza.get('dato') or pieza.get('nombre'),
                          'respuesta': {True: 'si', False: 'no', None: 'no-se'}[r]})
        if r is True:
            return c
        if r is None:
            return None
        rechazadas.add(salida)
    return None
