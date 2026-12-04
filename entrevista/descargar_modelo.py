"""Descarga el modelo de la entrevista de Hugging Face, una sola vez.

Una sola responsabilidad: dejar el archivo GGUF del modelo en una carpeta
local y comprobar que llego entero, para que llama-server lo cargue de ahi.
Solo usa la biblioteca estandar de Python.

No se usa la descarga de llama-server (-hf) porque no aguanta bien los
cortes: si Hugging Face devuelve un error al reanudar, se rinde a los tres
intentos. Aqui cada corte se reanuda donde se quedo, con mas paciencia, y
al final se compara la suma sha256 con la publicada.

Uso: python3 descargar_modelo.py REPOSITORIO ARCHIVO SHA256 CARPETA
Escribe en la salida estandar la ruta del archivo descargado.
"""

import hashlib
import os
import sys
import time
import urllib.error
import urllib.request

INTENTOS = 30
TROZO = 1 << 20


def _sha256(ruta):
    h = hashlib.sha256()
    with open(ruta, 'rb') as f:
        for trozo in iter(lambda: f.read(1 << 24), b''):
            h.update(trozo)
    return h.hexdigest()


def _avisar(texto):
    print(texto, file=sys.stderr, flush=True)


def descargar(url, destino):
    """Descarga URL en DESTINO reanudando tras cada corte."""
    parcial = destino + '.parcial'
    ultimo_aviso = 0
    for intento in range(1, INTENTOS + 1):
        hecho = os.path.getsize(parcial) if os.path.exists(parcial) else 0
        peticion = urllib.request.Request(url, headers={'Range': 'bytes=%d-' % hecho} if hecho else {})
        try:
            with urllib.request.urlopen(peticion, timeout=60) as r:
                if hecho and r.status != 206:
                    hecho = 0               # el servidor no reanuda: se empieza de nuevo
                total = hecho + int(r.headers.get('Content-Length', 0))
                with open(parcial, 'ab' if hecho else 'wb') as f:
                    while True:
                        trozo = r.read(TROZO)
                        if not trozo:
                            break
                        f.write(trozo)
                        hecho += len(trozo)
                        if time.time() - ultimo_aviso > 15:
                            _avisar('  descargando el modelo: %d de %d MB' % (hecho >> 20, total >> 20))
                            ultimo_aviso = time.time()
            if total and hecho >= total:
                os.replace(parcial, destino)
                return
        except (urllib.error.URLError, OSError, TimeoutError) as e:
            _avisar('  la descarga se corto (%s); reintento %d de %d' % (e, intento, INTENTOS))
            time.sleep(min(60, 2 * intento))
    raise SystemExit('No se pudo descargar el modelo de %s' % url)


def main():
    repositorio, archivo, suma, carpeta = sys.argv[1:5]
    os.makedirs(carpeta, exist_ok=True)
    destino = os.path.join(carpeta, archivo)
    if not os.path.exists(destino):
        _avisar('Descargando el modelo (unos 2 GB, solo la primera vez)...')
        descargar('https://huggingface.co/%s/resolve/main/%s' % (repositorio, archivo), destino)
        if _sha256(destino) != suma:
            os.remove(destino)
            raise SystemExit('El modelo descargado esta danado (la suma sha256 no coincide); vuelve a probar.')
    print(destino)


if __name__ == '__main__':
    main()
