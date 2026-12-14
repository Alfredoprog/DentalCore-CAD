# Origen del código

`src/geometry/*.rs` y `src/core/*.rs` son copia de **Apex DentalCraft** (https://github.com/amengarci/Apex-DentalCraft,
commit `b8018bd`; desde el 09/12/2026 `core/case_manager.rs`, `core/library_manager.rs`, `geometry/margin.rs`,
`geometry/mesh.rs`, `geometry/mesh_ops.rs`, `geometry/sculpt.rs` y `geometry/smart_tools.rs` son de la **v0.6.6**, commit
`72b522d`; autor: amengarci), publicado bajo la **GNU GPL v3**. Se distribuyen bajo la misma licencia
(`LICENSE`). Los cambios que se les hagan quedan anotados acá, archivo por archivo.

## Cambios respecto del original
- Sin `geometry/gizmo.rs` (depende de egui): el CAD usa el gizmo de three.js.
- `geometry/connector.rs` (05/12/2026): `fuse_bridge_watertight` relaja en el lugar las rendijas de las costuras
  (`relax_folded_seams`: aristas con caras a más de 165°, el criterio de `inspect_cam`; Laplaciano sobre sus vértices y
  su primer anillo, hasta 24 pasadas —en 013, 16-17, con 8 quedaba una—, sin mover el intradós) antes de la auditoría final. En el original, más de 16
  aristas plegadas mandaban todo el puente a `fuse_bridge_boolean_union_preserving_intaglios`, que remalla la superficie
  externa entera por vóxeles de 0,16–0,22 mm y, medido en el banco, deja aristas no-manifold donde injerta el intradós.
- `geometry/connector.rs` (05/12/2026): en `fuse_bridge_watertight`, las aristas plegadas que queden después de
  relajar ya no mandan el ensamblado a la unión por vóxeles (el original: más de 16). Sigue exigiendo estanco, sin
  bordes abiertos, sin no-manifold, sin bobinado invertido y una sola pieza. Medido en 012 (14-15-16, conector a
  9,22 mm²): la topológica cerraba con 17 y los vóxeles devolvían un puente no estanco con el intradós movido 479 µm.
  Las rendijas junto a cada conector las cuenta el Motor (`Motor/puente.py`) y no aprueban.
- `geometry/connector.rs` (05/12/2026): `relax_folded_seams` es `pub` (lo usa `examples/relajar_stl.rs` para relajar un
  STL ya fusionado) y al terminar deja contadas en dos estáticas las aristas plegadas que quedaron, cuántas tocan un
  vértice del intradós (que no se mueve) y cuántos vecinos fijos tienen. `ULTIMA_FUSION_POR_VOXELES` registra si el último puente salió por la unión
  por vóxeles. Las tres son diagnóstico: no cambian la geometría.
- `geometry/connector.rs` (08/12/2026): `contar_plegadas`, nueva (el mismo criterio de 165°); la usa
  `Solido::reforzar_espesor` (`web.rs`), que ahora relaja con `relax_folded_seams` las plegadas que deja su empuje.
  `web.rs` (propio, 11/12/2026): `Solido::reforzar_espesor_eje` corta el tercio incisal de la carilla por el eje largo
  que manda el Motor, desde lo más cervical del margen (el corte de `medir_solido`); no toca código de Apex.
- `geometry/crown.rs` (11/12/2026), en el intradós de la corona (`build_verified_die_dome_local`): el lazo de cobertura
  6A–6C da 14 vueltas en vez de 5 (corta antes si no queda nada expuesto); el empuje 6E y el reparador de pliegues 6F
  pasan a ser funciones (`empujar_expuestos`, `reparar_pliegues`, mismo cuerpo); paso nuevo 6H antes de la auditoría
  final: empuje y reparador alternados hasta 8 veces, hasta que no quede punto del muñón afuera ni pliegue. Motivo: 6F,
  6G y la guardia cervical mueven vértices mirando sólo la distancia DEL VÉRTICE al muñón, y una cara entre dos vértices
  volvía a cortar la punta de una cúspide (015, pilar 14: 17 puntos a 78 µm; pilar 27: Apex se negaba con 3 zonas a
  0,15 mm). Medido: muñón expuesto 0 en los nueve pilares de 013 y 015 y en los de 012, rendijas del intradós 0. Probado
  y descartado: anillos el doble de densos (de 17 zonas a 77 µm pasó a 19 a 130 µm).
- `geometry/connector.rs` (11/12/2026): `colapsar_astillas_plegadas`, nueva. En `fuse_bridge_watertight`, después de
  `relax_folded_seams`, colapsa a su punto medio cada arista plegada entre dos astillas (caras de menos de 0,01 mm²)
  con los cuatro vértices en la cara externa, si los extremos comparten exactamente dos vecinos y el anillo queda sin
  plegar; si no, la deja. Saca los vértices huérfanos (`compact_unreferenced_vertices`) y descuenta las colapsadas de
  `PLEGADAS_TRAS_RELAJAR`.
- `core/case_manager.rs` + `geometry/crown.rs` (05/12/2026): `DesignParameters::lock_insertion_axis` (por defecto
  `false`, el comportamiento original). En `true`, `solve_best_die_interface` no corrige el eje por pieza (se saltea la
  búsqueda del eje óptimo y los 8 ajustes de 10°): en un puente el eje es común a todos los pilares, y medido en el banco
  (012, 14-15-16) Apex corrige el 16 aun con su propio eje, así que buscar uno que ninguno corrigiera no terminaba. Los
  socavados quedan para el bloqueo virtual y la auditoría de exposición sigue igual.
- `geometry/connector.rs` (05/12/2026): la banda fina de `fuse_bridge_boolean_union_preserving_intaglios` (la unión por
  vóxeles) se evalúa en serie en wasm32: `std::thread::scope` no tiene hilos en el navegador y entraba en pánico
  («unreachable»). Nativo sigue en paralelo, igual que el original.
- `geometry/mesh.rs` (05/12/2026): `compute_self_wall_thickness` deja NaN donde no hay dato (el rayo no encontró la otra
  pared, la normal no sirve o no se pudo armar el BVH). El original ponía 2,0 / 1,5 / 1,0 mm, y recortaba a 3 mm: un
  espesor inventado pintado igual que uno medido. Sin el recorte a 3 mm.
- `core/cad_interop.rs` (v0.6.6, 09/12/2026) **pasado a Python** en `Motor/caso_externo.py` (los lectores XML y, desde el
  09/12, el lector [MS-NRBF] de la escena binaria: dice si la lectura llegó al final o dónde se cortó —el original corta
  en silencio—, descarta los campos del paciente y de la práctica al leer, y devuelve el estado de cada pieza sin
  mezclarlo con el proyecto). Cambios en los XML: el escaneo se resuelve por nombre, por el SHA-1 que guarda el proyecto y por sufijo (el
  original sólo por nombre y, si no, carga cualquier malla de la carpeta); el margen (`PreparationMargin`, nunca
  `Margin`) se ofrece sólo si está medido sobre su escaneo, y si el proyecto nombra mal el escaneo se busca la única
  malla que lo lleva encima; no se leen datos del paciente, práctica ni técnico.
- `geometry/connector.rs` (09/12/2026): agregadas de Apex **v0.6.6** (72b522d) `perforate_implant_screw_channel_watertight`
  (la chimenea del tornillo de una corona sobre implante) y lo que usa: `repair_folds_and_razor_seams`,
  `subdivide_edges_near_cylinder`, `orient_loop_ccw_and_sample_heights`, `stitch_chimney_tunnel_band`,
  `collapse_short_cyl_boundary_edges`. Cambios: los hilos salen de `hilos_de_computo` (1 en wasm32; el original lee la
  configuración del visor OpenGL) y, con un solo hilo, la evaluación del campo de la reserva por vóxeles corre en serie
  (`std::thread::scope` entra en pánico en el navegador). `web.rs`: `Solido::chimenea`, con fuente obligatoria para el
  diámetro y rango 0,9–6 mm (el original recorta el radio en silencio). Medido sobre una esfera de radio 5: estanca, sin
  bordes ni no-manifold, quita 40,93 mm³ contra 40,99 calculados.
- **Actualización a v0.6.6 (09/12/2026), medida en el banco antes y después** (6 casos de corona, el puente 012, los
  márgenes y el espesor mínimo). Pasan a v0.6.6 `case_manager`, `library_manager`, `margin`, `mesh`, `mesh_ops`,
  `sculpt` y `smart_tools`: margen y espesor mínimo dan **idéntico**. **No** pasan `crown.rs` ni `connector.rs`:
  - `crown.rs` v0.6.6 cierra peor en el margen en los 6 casos y en todas las medidas: pared a la altura del margen,
    máximo mediano 122 → 224 µm (corona sobre el diente original) y 165 → 297 µm (biblioteca); en 002_11, 167 → 499.
    Se queda el de `b8018bd`, sólo con `vertex_colors: Vec::new()` en sus `TriMeshData` (campo nuevo de `mesh.rs`).
  - `connector.rs` v0.6.6 deja los conectores del 012 por DEBAJO del área declarada (9 mm²): 8,88 y 7,91 mm² en la
    sección más angosta, contra 10,20 y 9,07 con el actual. Se queda el actual; `hilos_de_computo` pasa a `pub(crate)`
    porque ahora lo usan los demás módulos.
  - En todos los archivos v0.6.6 los hilos salen de `hilos_de_computo` (el original: `effective_accel_threads` del visor
    OpenGL). Sus `std::thread::scope` ya corren en serie con un hilo, salvo dos de `mesh_ops::create_hollow_base_checked`
    (base hueca del modelo), que no se llaman desde wasm.
  - `mesh.rs`: el NaN de `compute_self_wall_thickness` se mantiene, también en la rama nueva sin BVH (el original vuelve a
    poner 1,0 mm). El lector OBJ nuevo no decodifica la textura PNG (Apex usa el decodificador de eframe, que acá no
    está): queda el color `Kd` del material; el color de los escaneos lo lee el Motor.
  - `web.rs` (propio) expone `CrownSculptor::apply_regional_morphing` como `Esculpidor.zonas` (09/12) con un tope de espesor
    que el original no tiene: después del modelado, ningún punto externo que se acerque al intradós queda por debajo de
    min(espesor mínimo del material, lo que tenía antes). `sculpt.rs` no cambia.
  - `crown.rs`: se agregan `compute_common_bridge_insertion_axis` y `estimate_prep_outward_hemisphere` de la v0.6.6 (09/12).
    Cambio: la función toma una malla por pilar (`prep_meshes`, en paralelo a los márgenes) en vez de una sola, porque
    los pilares pueden venir en escaneos distintos. `web.rs` la expone como `EjeComun`.
  - `crown.rs`: incrustación y onlay de la v0.6.6 (09/12): `generate_laminar_or_cavity_restoration`,
    `build_open_or_cavity_die_dome_local`, `extract_die_submesh_local_with_mode` y `compute_pole_and_harmonic_streamlines`,
    copiados tal cual. Cambios: `build_verified_die_dome_local` desvía a la cavidad SÓLO para incrustación/onlay (la carilla
    tiene su módulo y la corona sigue por el muñón de siempre); entrada nueva `generate_cavity_restoration_from_positioned_tooth`
    (el tramo de su `generate_crown_from_positioned_tooth` hasta el desvío); `build_closed_intaglio_solid` toma el fondo
    por debajo de lo más bajo del intradós, como la v0.6.6 (en la corona da lo mismo: `corona_ideal` de 011_16 y 012_14
    sale idéntica byte a byte). `web.rs` la expone como `generar_incrustacion`.
  - `connector.rs`, `crown.rs`, `sculpt.rs`, `smart_tools.rs` (11/12): sólo comentarios. Se sacan las menciones a
    programas comerciales («estilo …») para la publicación como código abierto; el código no cambia.
  - `web.rs` (12/12): `Puente.pilar_unido` (dos o más pilares contiguos que el Motor ya unió con `unir_pilares` entran
    como una sola unidad, con su `externos`) y `fusionar` acepta un puente que es sólo ese grupo (la unión es el puente).
    El código de Apex de la fusión no cambia.
  - `connector.rs` (12/12): `MOTIVO_VOXELES` guarda qué condición de la fusión topológica no se cumplió (y en qué par)
    antes de caer a la unión por vóxeles; `web.rs` lo expone como `PuenteFusionado.motivo_voxeles`. La lógica no cambia.
  - `sculpt.rs` (13/12): modo nuevo `SculptMode::Flatten` («Aplanar»): un plano pesado por la caída del pincel y cada
    vértice llevado hacia él de a `fuerza × caída`, sin pasarlo; al bajar respeta el piso del intradós como «Quitar». Los
    modos de Apex no cambian. `web.rs`: `pincel` modo 3. Prueba: `examples/aplanar_analitica.rs`.
