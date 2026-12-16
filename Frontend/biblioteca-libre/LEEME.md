# Biblioteca libre de coronas: forma «Natural»

La biblioteca que trae DentalCore CAD por defecto: 28 coronas permanentes (sin terceros molares), una forma.

## De dónde sale

Las anatomías son de la **University of Dundee, School of Dentistry**, colección de dientes permanentes publicada en
[sketchfab.com/DundeeDental](https://sketchfab.com/DundeeDental) bajo licencia
[Creative Commons Attribution 4.0 (CC BY 4.0)](https://creativecommons.org/licenses/by/4.0/). Licencia verificada modelo
por modelo el 16/12/2026 (todos «CC Attribution», que en Sketchfab es CC BY 4.0, uso comercial permitido):

| Original | Modelo |
|---|---|
| Maxillary Left Central Incisor | https://sketchfab.com/3d-models/none-c8a7c2d9280d4c92bc651cfa1459866a |
| Maxillary Lateral Incisor | https://sketchfab.com/3d-models/none-5e89ddbfc6454e2e8e09c645574b8932 |
| Maxillary Canine | https://sketchfab.com/3d-models/none-bd930c9b9da14f2a9a8c9b130b0e08a2 |
| Maxillary First Premolar | https://sketchfab.com/3d-models/none-f9b48a29d34f4923b683433f030c5c70 |
| Maxillary Second Premolar | https://sketchfab.com/3d-models/none-69f3142830064588b000b04bea0ee09f |
| Maxillary First Molar | https://sketchfab.com/3d-models/none-e719a474ef7e4bd7abec508f85f1e984 |
| Maxillary Second Molar | https://sketchfab.com/3d-models/none-e035713849d1438791306e25235ac452 |
| Mandibular Left Lateral Incisor | https://sketchfab.com/3d-models/none-00fa4f74e10b4769830bf60469c65e27 |
| Mandibular Left Central Incisor | https://sketchfab.com/3d-models/none-90dcbf474e5a4d97b8783b7eb2b9c4b7 |
| Mandibular Left Canine | https://sketchfab.com/3d-models/none-1082011ab5aa46bb96b2af6a02a4ec0c |
| Mandibular First Premolar | https://sketchfab.com/3d-models/none-935637a703dc49eb9eeec9b15a8a5c4c |
| Mandibular Left Second Premolar | https://sketchfab.com/3d-models/none-fe59fe04725446479bc1115bb12d0ad8 |
| Mandibular First Molar | https://sketchfab.com/3d-models/none-e1c919d6603846eca873154eeededdd6 |
| Mandibular Second Molar | https://sketchfab.com/3d-models/none-b77dcbc5052e4740b87cdb1964649742 |

## Qué se modificó (CC BY pide decirlo)

Modificado por DentalCore con `Motor/biblioteca_coronas.py` (`corona_natural`, `construir_natural`):

- la corona separada de la raíz con un corte perpendicular al eje del **propio diente** (los originales vienen
  montados en su arcada, inclinados 15–21°), y la pared que deja el corte cerrada;
- escalada para que el ancho mesiodistal y el alto de corona sean los de la tabla de Wheeler (Nelson SJ, Ash MM.
  *Wheeler's Dental Anatomy, Physiology, and Occlusion*, 9.ª ed., 2010);
- el lado derecho es el espejo del izquierdo;
- simplificada a 10.000 triángulos y guardada en Draco.

Las medidas de cada corona (largo del original, escala, inclinación) están en `coronas.json`.

Como la licencia lo permite, estas coronas modificadas se distribuyen también bajo **CC BY 4.0**: se pueden usar,
cambiar y redistribuir, también con fines comerciales, dando el crédito de arriba («Anatomía: University of Dundee,
School of Dentistry, CC BY 4.0, modificada por DentalCore»). El CAD lo muestra al lado de la forma elegida.

Son formas de partida para el diseño, no coronas listas para fabricar: el CAD las adapta al margen, a los vecinos y al
antagonista de cada caso.

## Cómo la usa el CAD

El CAD busca su biblioteca en `Frontend/public/coronas/` (en la app instalada, la carpeta `coronas` de los recursos;
o la que diga `DENTALCORE_BIBLIOTECA`). Para trabajar desde el código:

```bash
cp -R Frontend/biblioteca-libre Frontend/public/coronas
```

Los instaladores de GitHub la copian solos (`.github/workflows/instaladores.yml`).
