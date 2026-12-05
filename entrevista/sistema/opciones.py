"""Que mejoras de la tuberia estan encendidas en esta corrida.

Una sola responsabilidad: leer de NLBENCH_OPCIONES (lista separada por
comas) que ideas se prueban, para medir cada una por separado sobre los
mismos casos:

  juez       el modelo reconoce cual de varias candidatas, leidas en
             espanol, dice lo que pide la persona (en vez de quedarse con la
             que salio de rellenar huecos)
  cobertura  se parte la descripcion en frases y se busca lo que ninguna
             pieza de la ficha cubre
  ejemplos   dos casos de entrenamiento parecidos, ya resueltos, como
             ejemplo en todas las preguntas
  votacion   la ficha de listas y datos se pide tres veces y se queda lo que
             sale en la mayoria
  arbol      calculos y condiciones con el constructor recursivo (arbol.py)
             en vez del catalogo fijo de plantillas
  corto      instrucciones sin el ejemplo resuelto: para el modelo ajustado,
             que ya no lo necesita y con el que copiaba nombres del ejemplo
  reintento  si el usuario rechaza todas las candidatas de una pieza (o el
             arbol no construye ninguna), segunda vuelta con candidatas
             sorteadas antes de descartarla (reintento.py)
  sin-descartar  si aun asi nadie acepta ninguna, la pieza se queda con sus
             candidatas, marcada dudosa, y se escribe la primera que compile
             con ";; revisar" encima (en vez de tirar el aviso o dejar el
             calculo pendiente)
  hibrido    cada pieza primero con plantillas y juez; si se iba a perder
             (rechazada o sin candidatas), con el arbol. Pensado para un
             adaptador que haya visto los dos prompts
  directo    una candidata mas por pieza: la expresion entera escrita de una
             vez con gramatica (directo.py); si el arbol dice "de otra
             forma", es la unica. Necesita un adaptador entrenado con las
             preguntas directo-*
  confirmar  toda pieza se confirma con un ejemplo de filas inventadas
             ("para Ana saldria 14, ¿es asi?"), aunque el modelo este
             seguro; si el usuario dice que no a todo o que no sabe, la pieza
             queda pendiente: el calculo pasa a ser una columna que se
             rellena a mano y el aviso no se pone (confirmacion.py). Con
             esto, lo que entra en la hoja es solo lo que el usuario vio
             funcionar
"""

import os

ACTIVAS = {x.strip() for x in os.environ.get('NLBENCH_OPCIONES', '').split(',') if x.strip()}


def activa(nombre):
    return nombre in ACTIVAS
