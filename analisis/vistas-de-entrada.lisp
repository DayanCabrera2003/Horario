;;;; Las vistas cruzadas declaradas de entrada.
;;;;
;;;; Una sola responsabilidad: avisar cuando una rejilla dice :entrada t y no
;;;; va a poder escribirse, y decir que falta.
;;;;
;;;; En una rejilla se escribe en la casilla, y la casilla es el campo de
;;;; :muestra. Si falta :muestra, o el campo no es :rol entrada, no hay donde
;;;; escribir. Hasta el 2026-12-08 la rejilla salia de solo lectura y solo
;;;; el informe de la hoja de calculo lo decia, entre las capacidades; la
;;;; pagina no decia nada. Al tutor le paso con una rejilla sin :muestra.

(in-package #:situacion.analisis)

(defun campos-de-entrada (coleccion)
  "Los nombres de los campos :ROL ENTRADA de COLECCION."
  (nombres-de (remove-if-not (lambda (c) (eq (nucleo:rol c) :entrada))
                             (nucleo:campos coleccion))))

(defun como-poner-la-muestra (coleccion)
  "La frase que dice que poner en :muestra: con un campo de entrada de
   COLECCION si lo hay, o que hace falta uno si no."
  (let ((de-entrada (campos-de-entrada coleccion)))
    (if de-entrada
        (format nil "Pon en :muestra el campo que se escribe en cada casilla, uno de~@
                     los de entrada de ~(~a~): ~(~{~a~^, ~}~). Por ejemplo, :muestra ~(~a~)."
                (nucleo:nombre coleccion) de-entrada (first de-entrada))
        (format nil "~(~a~) no tiene ningun campo :rol entrada: declara uno y ponlo~@
                     en :muestra."
                (nucleo:nombre coleccion)))))

(defun pista-de-rejilla-sin-muestra (vista coleccion)
  "Lo que se anade al error de una tabla cruzada a medias cuando VISTA es
   de entrada y le falta :muestra: que la casilla es donde se escribe y que
   poner. La cadena vacia en otro caso."
  (if (and (nucleo:es-entrada vista) (null (nucleo:lo-que-se-muestra vista)))
      (format nil "~%Con :entrada t, :muestra dice que campo se escribe en cada casilla;~@
                   sin el, la rejilla no tiene donde escribir.~%~a"
              (como-poner-la-muestra coleccion))
      ""))

(defun comprobar-vista-de-entrada (vista coleccion)
  "Avisa si VISTA, una tabla cruzada de COLECCION declarada :entrada t,
   muestra en la casilla un campo que no es de entrada: la rejilla saldra
   de solo lectura."
  (let ((campo (and (nucleo:cruzada-p vista)
                    (nucleo:campo-llamado coleccion (nucleo:lo-que-se-muestra vista)))))
    (when (and (nucleo:es-entrada vista) campo (not (eq (nucleo:rol campo) :entrada)))
      (anotar :aviso "La vista ~(~a~) es :entrada t, pero lo que muestra cada casilla,~@
                      ~(~a~), es :rol ~(~a~): en la rejilla no se podra escribir y saldra~@
                      de solo lectura.~%~a~%O quita :entrada t si la rejilla es solo para mirar."
              (nucleo:nombre vista) (nucleo:nombre campo) (nucleo:rol campo)
              (como-poner-la-muestra coleccion)))))
