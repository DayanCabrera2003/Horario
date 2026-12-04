"""La entrevista: las seis etapas, siempre en el mismo orden.

Una sola responsabilidad: conducir la conversacion. No sabe nada de
prompts ni de Lisp; llama a cada etapa, le pasa al usuario lo que hay que
confirmar, y al final arma y verifica la descripcion.

  1. listas y numeros fijos       (etapa_listas)    confirma el usuario
  2. datos de cada lista           (etapa_datos)     confirma el usuario
  3. rol, tipo y valores admitidos (etapa_roles)     pregunta si duda
  4. calculos                      (etapa_calculos)  pregunta si duda
  5. avisos y sus condiciones      (etapa_avisos)    confirma; pregunta si duda
     cobertura, si esta encendida  (etapa_cobertura)   confirma el usuario
  6. vistas                        (etapa_vistas)
  y armado pieza a pieza           (verificar)
"""

import time

import contexto
import ejemplos
import etapa_avisos
import etapa_cobertura
import etapa_calculos
import etapa_datos
import etapa_listas
import etapa_roles
import etapa_vistas
import generador
import llm
import opciones
import piezas
import verificar


def entrevistar(descripcion, usuario, umbral_rol=etapa_roles.UMBRAL_ROL, umbral_pieza=piezas.UMBRAL):
    """Devuelve (texto Lisp, ficha, preguntas, detalles)."""
    del llm.CONTABILIDAD[:]
    preguntas, tiempos = [], {}
    contexto.EJEMPLOS_DEL_CASO = ejemplos.texto_de_ejemplos(descripcion) if opciones.activa('ejemplos') else ''

    def paso(nombre, funcion):
        inicio = time.time()
        funcion()
        tiempos[nombre] = round(time.time() - inicio, 1)

    f = {}

    def listas():
        f.update(etapa_listas.proponer(descripcion))
        etapa_listas.confirmar(f, usuario, preguntas)

    def datos():
        for l in f['listas']:
            etapa_datos.proponer(f, descripcion, l)
            etapa_datos.confirmar(f, l, usuario, preguntas)
        f['listas'] = [l for l in f['listas'] if l['datos']]

    def roles():
        for l in f['listas']:
            etapa_roles.clasificar(f, descripcion, l, usuario, preguntas, umbral_rol)
        generador.asignar_claves(f)

    paso('listas', listas)
    paso('datos', datos)
    paso('roles', roles)
    paso('calculos', lambda: etapa_calculos.resolver(f, descripcion, usuario, preguntas, umbral_pieza))

    def avisos():
        etapa_avisos.proponer(f, descripcion)
        etapa_avisos.confirmar(f, usuario, preguntas)
        etapa_avisos.resolver(f, descripcion, usuario, preguntas, umbral_pieza)

    paso('avisos', avisos)
    if opciones.activa('cobertura'):
        paso('cobertura', lambda: etapa_cobertura.revisar(f, descripcion, usuario, preguntas))
    paso('vistas', lambda: etapa_vistas.proponer(f, descripcion))
    resultado = {}
    paso('armado', lambda: resultado.update(zip(('texto', 'info'), verificar.armar(f))))
    detalles = dict(resultado['info'], tiempos=tiempos, llamadas=len(llm.CONTABILIDAD),
                    tokens_prompt=sum(x['tokens_prompt'] for x in llm.CONTABILIDAD),
                    tokens_salida=sum(x['tokens_salida'] for x in llm.CONTABILIDAD))
    return resultado['texto'], f, preguntas, detalles
