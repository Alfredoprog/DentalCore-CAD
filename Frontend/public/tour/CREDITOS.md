# Créditos de los videos del recorrido

Los videos se grabaron con el programa sobre escaneos de dos conjuntos de datos abiertos, ninguno de pacientes de una
clínica propia. Los valores de material, disco y cotas que se ven son de banco de prueba, no clínicos, y el video lo dice.

- **3D multimodal dental dataset based on CBCT and oral scan** — Xiang Li, Figshare, 2024.
  DOI [10.6084/m9.figshare.26965903](https://doi.org/10.6084/m9.figshare.26965903). Licencia
  [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). Usado en: corona (también la estructura reducida y la cofia; el provisorio cáscara sobre el maxilar original del caso 001, antes de tallar), herramientas, carilla, puente (caso 012, pilares 14 y 16), corona telescópica (`telescopica`, caso 012: el 16 tallado por el programa, tal como queda), anclaje de bola (`anclaje`, caso 012: la misma arcada con el 16 tallado por el programa y el hueco del 15, y su arcada inferior de antagonista), llave de reducción (`llave`, caso 001: el maxilar sin tallar del banco, vuelto a su lugar, como objetivo, y el mismo maxilar con la preparación de carilla de 0,5 mm en el 11; las medidas que se tipean son de banco de prueba), cubeta individual (`cubeta`, caso 012: la arcada inferior con sus agujeros cerrados por el editor de mallas del programa; las medidas que se tipean son de banco de prueba), sonrisa removible (`sonrisa-removible`, caso 002: el encerado de 11 y 21 de la biblioteca del programa sobre la arcada superior, y la inferior de antagonista), modelo, troquel, enviar (con la
  preparación hecha en el programa sobre el escaneo), férula y encerado (caso 002), e incrustación (caso 002, pieza 16: la cavidad Clase I la talló el programa
  —`Motor/incrustacion_virtual.py`— con las medidas de Tzigeris et al., Dent J 2026;14(2):98). Las coronas del video del disco son
  las coronas naturales de esos escaneos, recortadas por el programa.
- **ProsthoObjects3D** — Zenodo, registro [18488594](https://zenodo.org/records/18488594). Licencia
  [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). Usado en: barra sobre implantes (escaneo 470, con sus
  scanbodies tal como vienen) y puente adhesivo (`encerado-maryland`, escaneo 529: le falta el 22 y en su lugar tenía
  un scanbody; **cambio**: el programa sacó el scanbody y tapó el agujero de su emergencia con un parche liso, así que
  el reborde y los dientes son los del escaneo y el círculo sobre el reborde es ese parche) y perno muñón (`perno-munon`, escaneo 18: una preparación para endocorona en el 16, tal como viene; el
  margen se marca con clics sobre el escaneo y la pieza la diseña el programa durante la grabación).

Cambios: los escaneos se cargaron tal cual; lo que se ve encima (preparaciones, coronas, férula, barra, encerado) lo
diseñó el programa durante la grabación.

Se graban con `Frontend/scripts/grabar_tour.mjs` (corona y carilla) y `Frontend/scripts/grabar_trabajos.mjs` (férula,
barra, encerado, disco, prótesis total, encía del puente, esquelético, cubeta individual, llave de reducción y el inicio).

- **Escena de prueba del scanbody** (`barra-scanbody`): encía plana con tres scanbodies en D de medida conocida, generada por el programa (`Motor/pruebas/scanbody.py`). No es un escaneo ni una pieza de un fabricante.
- **Escena de prueba de los análogos** (`barra-analogos`, también `barra-pilar`): una losa de encía maciza con tres scanbodies en D (la misma forma de `Motor/pruebas/scanbody.py`), inclinados unos grados y abierta sólo por abajo, para que salga un modelo imprimible. Generada por el programa; no es un escaneo ni una pieza de un fabricante, y las medidas del análogo y de la máscara que se tipean son de banco de prueba.
- **Escena de prueba del reborde desdentado** (`protesis-total`, `encia-puente`): una herradura con cresta gaussiana de forma conocida (alto 8 mm, ancho 4) y paladar, la misma de `Motor/pruebas/protesis_total.py`. Generada por el programa; no es un escaneo de un paciente. Los dientes son los de la biblioteca del programa y las alturas (y, en la encía del puente, cuánto cubre y la separación) que se tipean son de banco de prueba.
- **Escena de prueba de la arcada parcial** (`esqueletico`): una losa con dos pilares superelipsoides de revolución de medida conocida, la misma de `Motor/pruebas/esqueletico.py`. Generada por el programa; no es un escaneo de un paciente, y las medidas del esquelético que se tipean son de banco de prueba.
