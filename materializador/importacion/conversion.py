"""De unas tablas en bruto y el esquema de una situacion, al formato neutral.

El esquema (lo escribe la demostracion, demostracion/esquema.lisp) dice que
colecciones y campos viajan, con su etiqueta y su tipo, la clave de cada
coleccion, los parametros de entrada y la huella. Aqui se decide, tabla por
tabla:

  - a que coleccion corresponde (por su nombre o su etiqueta); una tabla
    llamada "parametros" trae los valores de los parametros de entrada;
  - a que campo corresponde cada columna; las de campos calculados se
    saltan con un aviso, las que no son nada son un error;
  - el valor de cada celda, convertido al tipo del campo;
  - que cada fila tenga su clave y que no se repita.

Todos los errores se reunen en el Informe y se dicen juntos. Si no hay
ninguno, sale el arbol del formato neutral, listo para escribirse en JSON.
"""

from .nombres import buscar, como_se_llama, normalizar
from .tabla import vacio
from .valores import convertir

NOMBRE_DE_PARAMETROS = "parametros"


def lista_de_nombres(elementos):
    """Para un mensaje: por que nombres se reconoce cada uno de ELEMENTOS."""
    return ", ".join(como_se_llama(e) for e in elementos) or "(ninguno)"


def repartir_tablas(esquema, tablas, informe):
    """Que tabla es de que coleccion, y cual trae los parametros.

    Devuelve (dict nombre de coleccion -> Tabla, Tabla de parametros o None)."""
    colecciones = esquema["colecciones"]
    por_coleccion = {}
    de_parametros = None
    for tabla in tablas:
        encontradas = buscar(tabla.nombre, colecciones)
        if len(encontradas) > 1:
            informe.error(tabla.lugar, '"{}" puede ser {}; llamela por el nombre de la coleccion'
                          .format(tabla.nombre, lista_de_nombres(encontradas)))
        elif encontradas:
            nombre = encontradas[0]["nombre"]
            if nombre in por_coleccion:
                informe.error(tabla.lugar, 'la coleccion "{}" ya venia en {}'
                              .format(nombre, por_coleccion[nombre].lugar))
            else:
                por_coleccion[nombre] = tabla
        elif normalizar(tabla.nombre) == NOMBRE_DE_PARAMETROS:
            if de_parametros is not None:
                informe.error(tabla.lugar, "los parametros ya venian en {}"
                              .format(de_parametros.lugar))
            else:
                de_parametros = tabla
        else:
            informe.error(tabla.lugar, 'no hay ninguna coleccion que se llame "{}". '
                          'Las colecciones son: {}; y "parametros" para los parametros'
                          .format(tabla.nombre, lista_de_nombres(colecciones)))
    return por_coleccion, de_parametros


def anchura(tabla):
    """Cuantas columnas tiene TABLA, contando las filas mas largas que la
    de cabeceras."""
    return max([len(tabla.cabeceras)] + [len(celdas) for _, celdas in tabla.filas])


def celda_en(celdas, i):
    """La celda I de una fila, o None si la fila es mas corta."""
    return celdas[i] if i < len(celdas) else None


def columnas_de(tabla, coleccion, informe):
    """A que campo corresponde cada columna de TABLA.

    Devuelve una lista de (indice de columna, campo, cabecera escrita) con
    las columnas de campos que viajan."""
    campos = coleccion["campos"]
    candidatos = campos + coleccion["derivados"]
    derivados = {id(d) for d in coleccion["derivados"]}
    columnas = []
    vistos = {}
    for i in range(anchura(tabla)):
        cabecera = celda_en(tabla.cabeceras, i)
        texto = None if cabecera is None or vacio(cabecera.valor) else str(cabecera.valor).strip()
        if texto is None:
            con_datos = next((celdas[i] for _, celdas in tabla.filas
                              if celda_en(celdas, i) is not None and not vacio(celdas[i].valor)),
                             None)
            if con_datos is not None:
                informe.error(con_datos.lugar, "hay datos en una columna sin cabecera")
            continue
        lugar = cabecera.lugar.en_columna(cabecera.lugar.columna, texto)
        encontrados = buscar(texto, candidatos)
        if not encontrados:
            informe.error(lugar, 'columna desconocida en "{}". Las columnas que se '
                          'reconocen son: {}'.format(coleccion["nombre"], lista_de_nombres(campos)))
        elif len(encontrados) > 1:
            informe.error(lugar, "la cabecera puede ser {}; ponga el nombre del campo"
                          .format(lista_de_nombres(encontrados)))
        elif id(encontrados[0]) in derivados:
            informe.aviso(lugar, 'se salta: "{}" es un campo calculado, no un dato'
                          .format(encontrados[0]["nombre"]))
        else:
            campo = encontrados[0]
            if campo["nombre"] in vistos:
                informe.error(lugar, 'el campo "{}" ya tenia columna ({})'
                              .format(campo["nombre"], vistos[campo["nombre"]]))
            else:
                vistos[campo["nombre"]] = lugar
                columnas.append((i, campo, texto))
    for campo in campos:
        if campo["nombre"] in vistos:
            continue
        if campo["nombre"] in coleccion["clave"]:
            informe.error(tabla.lugar, 'falta la columna de la clave {}'
                          .format(como_se_llama(campo)))
        else:
            informe.aviso(tabla.lugar, "no hay columna para {}: queda vacio"
                          .format(como_se_llama(campo)))
    return columnas


def forma_de_clave(valor):
    """Como se compara un valor de clave: los textos sin distinguir
    mayusculas ni espacios en los extremos, que es como busca el nucleo."""
    return valor.strip().casefold() if isinstance(valor, str) else valor


def filas_de(tabla, coleccion, informe):
    """Las filas de COLECCION leidas de TABLA, como dicts campo -> valor con
    todos los campos que viajan, en el orden de la tabla."""
    columnas = columnas_de(tabla, coleccion, informe)
    clave = coleccion["clave"]
    filas = []
    claves_vistas = {}
    for numero, celdas in tabla.filas:
        fila = {campo["nombre"]: None for campo in coleccion["campos"]}
        con_error = False
        for i, campo, cabecera in columnas:
            celda = celda_en(celdas, i)
            if celda is None:
                continue
            try:
                fila[campo["nombre"]] = convertir(celda.valor, campo["tipo"])
            except ValueError as e:
                con_error = True
                informe.error(celda.lugar.en_columna(celda.lugar.columna, cabecera),
                              '"{}": {}'.format(celda.valor, e))
        # Una fila sin nada en las columnas que viajan es una fila en blanco
        # (quiza con solo un total calculado): no cuenta. Una con un valor
        # que no encaja no esta en blanco, aunque no haya salido ninguno.
        if not con_error and all(v is None for v in fila.values()):
            continue
        faltan = [c for c in clave if fila.get(c) is None]
        for c in faltan:
            informe.error(tabla.lugar.en_fila(numero),
                          'falta la clave: "{}" esta vacio'.format(c))
        if clave and not faltan:
            valor = tuple(forma_de_clave(fila[c]) for c in clave)
            if valor in claves_vistas:
                informe.error(tabla.lugar.en_fila(numero),
                              "clave repetida ({}): ya estaba en la fila {}"
                              .format(", ".join(str(fila[c]) for c in clave),
                                      claves_vistas[valor]))
            else:
                claves_vistas[valor] = numero
        filas.append(fila)
    return filas


def parametros_de(esquema, tabla, informe):
    """Los valores de los parametros de entrada: los de la descripcion,
    cambiados por los que traiga TABLA (si la hay).

    En la tabla de parametros, la primera columna es el parametro (por su
    nombre o su etiqueta) y la segunda su valor; la primera fila son las
    cabeceras, y lo que digan da igual."""
    parametros = esquema["parametros"]
    valores = {p["nombre"]: p.get("valor") for p in parametros}
    if tabla is None:
        return valores
    vistos = {}
    for numero, celdas in tabla.filas:
        quien = celda_en(celdas, 0)
        if quien is None or vacio(quien.valor):
            informe.error(tabla.lugar.en_fila(numero), "falta el nombre del parametro")
            continue
        encontrados = buscar(str(quien.valor), parametros)
        if len(encontrados) != 1:
            informe.error(quien.lugar, 'no hay un parametro de entrada que se llame "{}". '
                          "Los que se pueden dar son: {}"
                          .format(quien.valor, lista_de_nombres(parametros)))
            continue
        parametro = encontrados[0]
        if parametro["nombre"] in vistos:
            informe.error(quien.lugar, 'el parametro "{}" ya venia en la fila {}'
                          .format(parametro["nombre"], vistos[parametro["nombre"]]))
            continue
        vistos[parametro["nombre"]] = numero
        celda = celda_en(celdas, 1)
        try:
            valores[parametro["nombre"]] = convertir(None if celda is None else celda.valor,
                                                     parametro["tipo"])
        except ValueError as e:
            informe.error(celda.lugar, '"{}": {}'.format(celda.valor, e))
    return valores


def a_formato_neutral(esquema, tablas, informe):
    """El arbol del formato neutral con los datos de TABLAS.

    Lanza ErrorDeImportacion con todos los problemas si hay alguno."""
    por_coleccion, de_parametros = repartir_tablas(esquema, tablas, informe)
    colecciones = {}
    for coleccion in esquema["colecciones"]:
        tabla = por_coleccion.get(coleccion["nombre"])
        if tabla is None:
            informe.error("(ninguna tabla)", "falta la coleccion {}: ponga un CSV o una hoja "
                          "con ese nombre (puede estar vacia, con solo las cabeceras)"
                          .format(como_se_llama(coleccion)))
            continue
        colecciones[coleccion["nombre"]] = filas_de(tabla, coleccion, informe)
    parametros = parametros_de(esquema, de_parametros, informe)
    informe.comprobar()
    return {
        "formato": esquema["formato"],
        "version": esquema["version"],
        "situacion": esquema["situacion"],
        "huella": esquema["huella"],
        "parametros": parametros,
        "colecciones": colecciones,
    }
