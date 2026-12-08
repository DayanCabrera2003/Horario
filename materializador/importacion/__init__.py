"""Importar los datos de una situacion desde hojas de calculo o CSV.

De unas tablas que alguien ya tiene (un .xlsx con una hoja por coleccion,
o un .csv por coleccion) al formato neutral de los datos de una situacion,
el mismo que devuelven el Excel y la pagina. Con ese archivo se genera
todo como siempre.

Cada modulo tiene una sola responsabilidad:

    problemas.py   donde esta un dato (archivo, hoja, fila, columna) y los
                   errores que se reunen para decirlos todos a la vez.
    tabla.py       la tabla leida: cabeceras y filas de celdas en bruto.
    tabla_csv.py   leer un CSV (UTF-8 con o sin BOM, separador , ; o tab).
    tabla_xlsx.py  leer las hojas visibles de un .xlsx.
    nombres.py     reconocer una coleccion, un campo o un parametro por su
                   nombre o por su etiqueta.
    valores.py     convertir una celda al tipo que declara el campo.
    conversion.py  de las tablas y el esquema al formato neutral.

El programa que se llama desde la terminal es materializador/importar_tabla.py.
"""
