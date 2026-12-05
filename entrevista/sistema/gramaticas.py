"""Gramatica GBNF de una expresion suelta del lenguaje.

Una sola responsabilidad: la gramatica del ultimo recurso, cuando ninguna
plantilla sirve y el modelo escribe la expresion. Cierra los nombres: solo
pueden ser campos, tablas y parametros que ya existen (la idea de
"Decode-Time Grammars", 2026).
"""


def _alternativas(nombres):
    return ' | '.join('"%s"' % n for n in sorted(set(nombres), key=len, reverse=True))





def gramatica_de_expresion(campos, tablas, parametros, solo_compuestas=False):
    """GBNF de una expresion cuyos nombres son solo los que existen.

    Hay dos niveles con las mismas reglas: E (fuera de todo :donde, los
    campos se nombran con (de fila x)) y D (dentro de un :donde, donde un
    nombre suelto es un campo de la otra tabla).
    """
    # Con SOLO_COMPUESTAS la expresion no puede ser un numero o una cadena
    # suelta: el ultimo recurso escribia "-1" (prueba de humo).
    reglas = ['root ::= raiz' if solo_compuestas else 'root ::= e']
    for n, dentro in (('e', False), ('d', True)):
        alternativas = [
            'numero', 'cadena', '"(de fila " campo ")"',
            '"(" binop " " %s " " %s ")"' % (n, n),
            '"(" nop (" " %s)+ ")"' % n,
            '"(no " %s ")"' % n,
            '"(si " %s " " %s " " %s ")"' % (n, n, n),
            '"(vacio? " %s ")"' % n,
            '"(texto" (" " %s)+ ")"' % n,
            '"(redondear " %s " " [0-9] ")"' % n,
            '"(plural " %s " " cadena " " cadena ")"' % n,
            '"(suma " campo " de " tabla (" :donde " d)? ")"',
            '"(cuantas " tabla (" :donde " d)? ")"',
            '"(" ("maximo" | "minimo") " " campo " de " tabla (" :donde " d)? ")"',
            '"(cuantas-distintas " campo " de " tabla (" :donde " d)? ")"',
            '"(el " campo " de (la-fila-de " tabla " :donde " d ") :si-no " (numero | cadena) ")"',
            '"(existe " variable " :en " tabla (" :distinta-de fila")? " :donde " d ")"',
            '"(las-filas-de " tabla " :donde " d ")"',
            '"(de (anterior fila :mismo " campo ") " campo ")"',
        ]
        if parametros:
            alternativas.append('"(parametro " param ")"')
        if dentro:
            alternativas.append('campo')
        reglas.append('%s ::= %s' % (n, ' | '.join(alternativas)))
        if n == 'e':
            # La raiz sin literales sueltos: el ultimo recurso escribia "-1"
            # (prueba de humo del 2026-10-25).
            reglas.append('raiz ::= ' + ' | '.join(alternativas[3:]))
    reglas += [
        'binop ::= "/" | "=" | "/=" | "<=" | ">=" | "<" | ">"',
        # La resta admite varios terminos: (- total danados prestados).
        'nop ::= "+" | "-" | "*" | "y" | "o"',
        'campo ::= ' + _alternativas(campos),
        'tabla ::= ' + _alternativas(tablas),
        'cadena ::= "\\"" [^"\\\\\\n]{0,60} "\\""',
        'numero ::= "-"? [0-9]{1,6} ("." [0-9]{1,4})?',
        # El nombre de la fila de la otra lista en un "existe" (otra, p, x...).
        'variable ::= [a-z] [a-z0-9-]{0,11}',
    ]
    if parametros:
        reglas.append('param ::= ' + _alternativas(parametros))
    return '\n'.join(reglas) + '\n'
