"""Pruebas de punta a punta del importador, con Lisp de verdad.

Son lentas (cada una arranca SBCL y carga el sistema), por eso no las
recoge el descubrimiento de unittest con test_*.py; las corre
`./ejecutar.sh --punta-a-punta`.

1. Importar los CSV de la carga docente con importar.sh, que pide el
   esquema a Lisp, da lo mismo que las pruebas rapidas con su copia del
   esquema (esquemas/carga.json), huella incluida: si la descripcion o la
   regla de lo que viaja cambian, esa copia se queda vieja y esta prueba
   lo dice.
2. Importar los CSV de la carga docente con importar.sh y generar con el
   archivo resultante da el mismo texto que generar con datos-de-carga, la
   variable de Lisp con los mismos datos. Esta necesita que generar.sh sepa
   leer un archivo de datos (portabilidad:leer-datos-neutrales); si todavia
   no sabe, se salta diciendolo.
"""

import json
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

import ayuda

SITUACIONES = ayuda.HORARIO / "tutoriales" / "situaciones"
LECCION_4 = SITUACIONES / "leccion-4.lisp"
CARGA = [ayuda.TABLAS / "carga" / "profesores.csv",
         ayuda.TABLAS / "carga" / "Asignaciones.csv"]


def correr(orden, carpeta):
    """Corre ORDEN en CARPETA; falla la prueba con su salida si falla."""
    r = subprocess.run([str(o) for o in orden], cwd=carpeta, capture_output=True, text=True)
    if r.returncode != 0:
        raise AssertionError("{} fallo:\n{}\n{}".format(orden[0], r.stdout, r.stderr))
    return r


def generar_sabe_leer_archivos():
    """Cierto si generar.sh acepta un archivo de datos como tercer argumento."""
    return "leer-datos-neutrales" in (SITUACIONES / "generar.sh").read_text(encoding="utf-8")


@unittest.skipUnless(shutil.which("sbcl"), "no hay SBCL")
class PuntaAPunta(unittest.TestCase):
    def setUp(self):
        self._carpeta = tempfile.TemporaryDirectory()
        self.carpeta = Path(self._carpeta.name)

    def tearDown(self):
        self._carpeta.cleanup()

    def test_importar_con_el_esquema_de_lisp_da_lo_esperado(self):
        correr([SITUACIONES / "importar.sh", LECCION_4, "carga"] + CARGA, self.carpeta)
        datos = json.loads((self.carpeta / "salida" / "carga-datos.json").read_text(encoding="utf-8"))
        self.assertEqual(datos, ayuda.esperado("carga"))

    @unittest.skipUnless(generar_sabe_leer_archivos(),
                         "generar.sh todavia no lee archivos de datos (falta la portabilidad)")
    def test_generar_con_lo_importado_da_lo_mismo_que_con_la_variable(self):
        importado = self.carpeta / "importado"
        variable = self.carpeta / "variable"
        importado.mkdir()
        variable.mkdir()
        correr([SITUACIONES / "importar.sh", LECCION_4, "carga"] + CARGA, importado)
        correr([SITUACIONES / "generar.sh", LECCION_4, "carga", "salida/carga-datos.json"],
               importado)
        correr([SITUACIONES / "generar.sh", LECCION_4, "carga", "datos-de-carga"], variable)
        self.assertEqual((importado / "salida" / "carga.txt").read_text(encoding="utf-8"),
                         (variable / "salida" / "carga.txt").read_text(encoding="utf-8"))


if __name__ == "__main__":
    unittest.main()
