//! Las herramientas de esculpido del 14/12 contra formas de valor conocido.
//! 1. PUNTA DE CUCHILLO en una losa plana z = 0 (8 × 8 mm, paso 0,05): 5 toques de 0,1 mm con radio 1 en el centro
//!    tallan un surco de 0,5 mm de hondo con fondo en V: a 0,1 mm del centro ya bajó el 19 % de la profundidad
//!    ((1 − 0,1)² = 0,81). Contraprueba: «Quitar» (Wendland C², fondo redondo) baja ahí sólo el 8 % (0,9⁴·1,4 = 0,92).
//!    Fuera del radio no se mueve nada.
//! 2. LO FIJO, en un sólido de revolución de valor conocido: costado de radio 4 + 0,6·sen(πz/6) (ecuador en z = 3,
//!    radio 4,6) y tapa z = 6 + Σ e^(−d²/(2·0,7²)) con cuatro cúspides de 1 mm en radio 2,2, a 45° + k·90°.
//!    `puntos_para_fijar` encuentra las 4 puntas (a un paso de grilla de su centro) y un ecuador en z = 3 con radio 4,6.
//!    Con las cúspides fijas, «Agregar» sobre una punta no la mueve y sí mueve lo que está a 1,5 mm; sin fijar, la punta
//!    sube.
//! 3. RELLENAR en la losa con un hoyuelo gaussiano de 0,6 mm (σ 0,5): sube el fondo hasta el plano del borde sano sin
//!    pasarlo.
//! 4. PINTAR Y TIRAR en la losa plana: pintado «se mueve» el disco r ≤ 1, banda elástica de 1 mm, tirón de +0,5 en z.
//!    El disco sube 0,5 exacto; a 1,5 mm (mitad de la banda) sube 0,25 (1 − smoothstep(0, 1, 0,5) = 0,5); desde 2 mm
//!    no se mueve. Un vértice pintado «quieto» dentro de la banda no se mueve. Con una curva de margen que pasa por el
//!    centro (margen 1 mm), lo que está sobre ella no se mueve.
//! 5. EL TOPE DEL ESPESOR (`frenar_espesor`), con una cáscara analítica: dos losas paralelas, la de abajo intradós (z = 0)
//!    y la de arriba externa (z = 1); bajar la de arriba 0,8 la deja a 0,2, y con mínimo 0,5 vuelve a 0,5 exacto.
//! 6. ABRASIÓN 0,3 en la pieza de las cuatro cúspides (puntas en z = 7,0): lo más alto queda en 6,7 en cada cúspide,
//!    el centro de la fosa (z = 6,03) y el costado no se mueven; con 0 queda igual.
//! 7. BANDA PINTADA A MANO en la losa: se mueve el disco r ≤ 1 y se pinta elástico el anillo 1 < r ≤ 3 sólo del lado
//!    x > 0. A r = 2 de ese lado el peso es 1 − smoothstep(0, 2, 1) = 0,5; del lado x < 0 (sin pintar) es 0: la banda
//!    automática no actúa cuando hay una pintada. En el borde de afuera (r = 3) se apaga.
//! 8. ABRASIÓN INCISAL 0,3 en la pieza: lo más alto (7,0) queda en 6,7 y todo lo que estaba por debajo de 6,7 queda igual.
//! 9. SUBDIVIDIR una losa gruesa (grilla de 0,5 mm, arriba externa en z = 1, abajo intradós en z = 0) en una bola de
//!    radio 1,5 en el centro: los vértices de antes no se mueven, los nuevos van todos arriba, el área de arriba no
//!    cambia, no queda ninguna arista suelta nueva (cada una entre dos triángulos, como antes) y lejos de la bola nada
//!    cambia. Pasando el pincel, las aristas de la bola llegan a ≤ 0,2 en pocas pasadas y ahí para (el piso de 0,1).
//! 10. RECORTAR contra lo de al lado, en la cáscara de dos losas (intradós z = 0, afuera z = 1, espesor mínimo 0,5):
//!    una placa (el vecino) mirando hacia abajo en z = 0,8 sobre x > 2: con holgura 0,05 esa parte baja a 0,75 y el resto
//!    no se mueve; una placa en z = 0,3 sobre x < −2: bajar a 0,25 rompería el mínimo, así que queda en 0,5 (el tope) y
//!    se cuenta como que sigue cerca. Junto al margen (una curva en y = 0) no se toca nada. Una placa más allá del borde
//!    (no enfrente) no mueve nada.
//! 11. DISCO DE CORTE en la cáscara de dos losas: plano en z = 0,8 (normal +z), disco de radio 2 en el centro: lo de
//!    arriba a menos de 2 del eje baja a 0,8, lo de afuera no se mueve, el intradós tampoco; con el plano en 0,3 manda
//!    el mínimo (0,5). Inclinado 20° (normal girada sobre x) el corte sigue al plano: z = 0,8 − y·tan 20°. La normal
//!    media de la cara de arriba es +z.
//! `cargo run --release --example esculpir_herramientas_analitica`
use dentalcore_cad_geometria::geometry::mesh::{MeshCollider, TriMeshData};
use dentalcore_cad_geometria::geometry::sculpt::{cortar_disco, normal_media, recortar_contra, siguen_cerca, subdividir_en_bola, abrasion, abrasion_incisal, frenar_espesor, pesos_fijos, pesos_tirar, pesos_tirar_con, puntos_para_fijar, respetar_fijos, CrownSculptor, SculptMode};
use glam::Vec3;
use std::f32::consts::PI;

fn losa(f: impl Fn(f32, f32) -> f32) -> TriMeshData {
    let n = 161usize;
    let paso = 0.05f32;
    let mut p = Vec::with_capacity(n * n);
    for i in 0..n {
        for j in 0..n {
            let x = -4.0 + i as f32 * paso;
            let y = -4.0 + j as f32 * paso;
            p.push(Vec3::new(x, y, f(x, y)));
        }
    }
    let mut t = Vec::new();
    for i in 0..n - 1 {
        for j in 0..n - 1 {
            let a = (i * n + j) as u32;
            let b = a + n as u32;
            t.push([a, b, b + 1]);
            t.push([a, b + 1, a + 1]);
        }
    }
    let mut m = TriMeshData::new(p, t);
    m.compute_normals();
    m
}

fn toques(m: &mut TriMeshData, c: Vec3, modo: SculptMode, radio: f32, fuerza: f32, veces: usize) {
    for _ in 0..veces {
        let cache = CrownSculptor::prepare_sculpt_cache(m);
        CrownSculptor::apply_brush_stroke_cached(m, c, modo, radio, fuerza, 0.5, &cache);
        m.compute_normals();
    }
}

/// Como en la app: cada toque cae SOBRE la superficie (el rayo del mouse), no en un punto fijo del espacio: se toma el
/// vértice más cercano en planta al (x, y) pedido.
fn toques_sobre(m: &mut TriMeshData, x: f32, y: f32, modo: SculptMode, radio: f32, fuerza: f32, veces: usize) {
    for _ in 0..veces {
        let c = *m.positions.iter().min_by(|a, b| (a.x - x).hypot(a.y - y).partial_cmp(&(b.x - x).hypot(b.y - y)).unwrap()).unwrap();
        toques(m, c, modo, radio, fuerza, 1);
    }
}

const CUSPIDES_R: f32 = 2.2;
fn tapa(x: f32, y: f32) -> f32 {
    6.0 + (0..4)
        .map(|k| {
            let a = PI / 4.0 + k as f32 * PI / 2.0;
            let d2 = (x - CUSPIDES_R * a.cos()).powi(2) + (y - CUSPIDES_R * a.sin()).powi(2);
            (-d2 / (2.0 * 0.7 * 0.7)).exp()
        })
        .sum::<f32>()
}

/// El sólido de revolución con las cuatro cúspides: anillos del costado (z de 0 a 6) y de la tapa (radio de 4 a 0).
fn pieza() -> TriMeshData {
    let nt = 240usize;
    let mut filas: Vec<Vec<Vec3>> = Vec::new();
    for k in 0..=60 {
        let z = 6.0 * k as f32 / 60.0;
        let r = 4.0 + 0.6 * (PI * z / 6.0).sin();
        filas.push((0..nt).map(|j| {
            let t = 2.0 * PI * j as f32 / nt as f32;
            let (x, y) = (r * t.cos(), r * t.sin());
            Vec3::new(x, y, if k == 60 { tapa(x, y) } else { z })
        }).collect());
    }
    for k in 1..80 {
        let r = 4.0 * (1.0 - k as f32 / 80.0);
        filas.push((0..nt).map(|j| {
            let t = 2.0 * PI * j as f32 / nt as f32;
            let (x, y) = (r * t.cos(), r * t.sin());
            Vec3::new(x, y, tapa(x, y))
        }).collect());
    }
    let mut p: Vec<Vec3> = filas.iter().flatten().copied().collect();
    let mut t = Vec::new();
    for f in 0..filas.len() - 1 {
        for j in 0..nt {
            let a = (f * nt + j) as u32;
            let b = (f * nt + (j + 1) % nt) as u32;
            t.push([a, b, b + nt as u32]);
            t.push([a, b + nt as u32, a + nt as u32]);
        }
    }
    let c = p.len() as u32;
    p.push(Vec3::new(0.0, 0.0, tapa(0.0, 0.0)));
    let ult = ((filas.len() - 1) * nt) as u32;
    for j in 0..nt as u32 {
        t.push([ult + j, ult + (j + 1) % nt as u32, c]);
    }
    let mut m = TriMeshData::new(p, t);
    m.compute_normals();
    m
}

fn main() {
    let mut fallos = 0;
    let mut ok = |c: bool, que: &str, det: String| {
        println!("{} {}  → {}", if c { "OK   " } else { "FALLA" }, que, det);
        if !c { fallos += 1; }
    };

    // ══ 1. EL CUCHILLO ══
    let plano = losa(|_, _| 0.0);
    let hondo = |m: &TriMeshData, d: f32| -> f32 {
        // la profundidad media de los vértices a distancia d (± media celda) del centro
        let v: Vec<f32> = m.positions.iter().filter(|p| (p.x.hypot(p.y) - d).abs() < 0.026).map(|p| -p.z).collect();
        v.iter().sum::<f32>() / v.len().max(1) as f32
    };
    let mut m = plano.clone();
    toques_sobre(&mut m, 0.0, 0.0, SculptMode::Knife, 1.0, 0.1, 5);
    let (h0, h1) = (hondo(&m, 0.0), hondo(&m, 0.1));
    ok((h0 - 0.5).abs() < 0.02, "cuchillo: 5 toques de 0,1 tallan 0,5 mm en el centro", format!("{h0:.4}"));
    ok(1.0 - h1 / h0 > 0.15, "cuchillo: fondo en V, a 0,1 mm ya subió más del 15 % (teórico 19 %)",
       format!("{:.1} %", 100.0 * (1.0 - h1 / h0)));
    let fuera = m.positions.iter().zip(&plano.positions).filter(|(_, q)| q.x.hypot(q.y) > 1.0 + 0.05)
        .map(|(p, q)| p.distance(*q)).fold(0.0f32, f32::max);
    ok(fuera < 1e-6, "cuchillo: fuera del radio no se mueve nada", format!("{fuera:.2e} mm"));
    let mut q = plano.clone();
    toques_sobre(&mut q, 0.0, 0.0, SculptMode::Remove, 1.0, 0.1, 5);
    let (g0, g1) = (hondo(&q, 0.0), hondo(&q, 0.1));
    ok(1.0 - g1 / g0 < 0.10, "contraprueba: «Quitar» tiene fondo redondo, a 0,1 mm sube menos del 10 % (teórico 8 %)",
       format!("{:.1} %", 100.0 * (1.0 - g1 / g0)));

    // ══ 2. LO FIJO ══
    let p0 = pieza();
    let (puntas, ecu) = puntos_para_fijar(&p0, Vec3::ZERO, Vec3::Z, 1.5, 0.3);
    let esperadas: Vec<Vec3> = (0..4).map(|k| {
        let a = PI / 4.0 + k as f32 * PI / 2.0;
        Vec3::new(CUSPIDES_R * a.cos(), CUSPIDES_R * a.sin(), 0.0)
    }).collect();
    let lejos = esperadas.iter().map(|e| puntas.iter().map(|p| Vec3::new(p.x, p.y, 0.0).distance(*e))
        .fold(f32::MAX, f32::min)).fold(0.0f32, f32::max);
    ok(puntas.len() == 4 && lejos < 0.12, "las 4 puntas de cúspide, cada una a menos de un paso de grilla (0,12) de su centro",
       format!("{} puntas, la más lejos a {lejos:.3}", puntas.len()));
    let (ez0, ez1) = ecu.iter().fold((f32::MAX, f32::MIN), |(a, b), p| (a.min(p.z), b.max(p.z)));
    let er = ecu.iter().map(|p| (p.x.hypot(p.y) - 4.6).abs()).fold(0.0f32, f32::max);
    ok(ecu.len() == 72 && ez0 > 3.0 - 0.11 && ez1 < 3.0 + 0.11 && er < 0.01,
       "el ecuador: 72 sectores, en z = 3 (a un anillo, 0,1) y radio 4,6", format!("{} puntos, z {ez0:.3}–{ez1:.3}, radio ±{er:.4}", ecu.len()));
    let punta = puntas.iter().copied().max_by(|a, b| a.x.partial_cmp(&b.x).unwrap()).unwrap();
    let i_punta = p0.positions.iter().enumerate().min_by(|a, b| a.1.distance(punta).partial_cmp(&b.1.distance(punta)).unwrap()).unwrap().0;
    let vecino = |m: &TriMeshData| m.positions.iter().enumerate()
        .filter(|(_, p)| ((**p - punta).length() - 1.2).abs() < 0.08).map(|(i, _)| i).collect::<Vec<_>>();
    let anillo = vecino(&p0);
    let peso = pesos_fijos(&p0, &puntas, 1.0);
    let mut libre = p0.clone();
    toques(&mut libre, punta, SculptMode::Add, 2.0, 0.1, 3);
    let mut fija = p0.clone();
    for _ in 0..3 {
        let antes = fija.positions.clone();
        toques(&mut fija, punta, SculptMode::Add, 2.0, 0.1, 1);
        respetar_fijos(&mut fija.positions, &antes, &peso);
        fija.compute_normals();
    }
    let mov = |m: &TriMeshData, i: usize| m.positions[i].distance(p0.positions[i]);
    // a 1,2 mm de la punta el peso fijo ya es 0 (se apaga en 1 mm): ahí se mueve como sin fijar (el pincel de radio 2
    // toca los dos igual; queda una diferencia chica porque la punta fija cambia las normales de los toques siguientes)
    let anillo_fijo = anillo.iter().map(|&i| mov(&fija, i)).sum::<f32>() / anillo.len() as f32;
    let anillo_libre = anillo.iter().map(|&i| mov(&libre, i)).sum::<f32>() / anillo.len() as f32;
    ok(mov(&fija, i_punta) < 1e-6 && anillo_fijo > 0.02 && (anillo_fijo / anillo_libre - 1.0).abs() < 0.1,
       "con las cúspides fijas, «Agregar» no mueve la punta, y a 1,2 mm mueve como sin fijar (±10 %)",
       format!("punta {:.2e} · a 1,2 mm {anillo_fijo:.4} contra {anillo_libre:.4}", mov(&fija, i_punta)));
    ok(mov(&libre, i_punta) > 0.1, "contraprueba: sin fijar, la punta sube", format!("{:.3}", mov(&libre, i_punta)));

    // ══ 3. RELLENAR ══
    let hoyo = losa(|x, y| -0.6 * (-(x * x + y * y) / (2.0 * 0.25)).exp());
    let mut r = hoyo.clone();
    toques(&mut r, Vec3::new(0.0, 0.0, -0.3), SculptMode::FillCavity, 2.0, 0.1, 30);
    let fondo = r.positions.iter().filter(|p| p.x.hypot(p.y) < 0.05).map(|p| p.z).fold(f32::MAX, f32::min);
    let tope = r.positions.iter().map(|p| p.z).fold(f32::MIN, f32::max);
    ok(fondo > -0.1, "rellenar: el fondo del hoyuelo de 0,6 mm sube al plano del borde sano", format!("fondo {fondo:.3}"));
    ok(tope < 0.02, "rellenar: nada pasa el plano del borde", format!("lo más alto {tope:.4}"));

    // ══ 4. PINTAR Y TIRAR ══
    let n = plano.positions.len();
    let movil: Vec<bool> = plano.positions.iter().map(|p| p.x.hypot(p.y) <= 1.0 + 1e-4).collect();
    let mut quieto = vec![false; n];
    let iq = plano.positions.iter().enumerate().filter(|(_, p)| (p.x - 1.5).abs() < 0.026 && p.y.abs() < 0.026).map(|(i, _)| i).next().unwrap();
    let w = pesos_tirar(&plano, &movil, &quieto, 1.0, &[], 0.0);
    let tirado = |w: &[f32]| -> Vec<Vec3> { plano.positions.iter().zip(w).map(|(p, &x)| *p + Vec3::Z * 0.5 * x).collect() };
    let t = tirado(&w);
    let alto_en = |t: &[Vec3], d: f32| { let v: Vec<f32> = plano.positions.iter().zip(t).filter(|(p, _)| (p.x.hypot(p.y) - d).abs() < 0.026).map(|(_, q)| q.z).collect(); (v.iter().cloned().fold(f32::MAX, f32::min), v.iter().cloned().fold(f32::MIN, f32::max)) };
    let (a0, a1) = alto_en(&t, 0.5);
    let (b0, b1) = alto_en(&t, 1.5);
    let lejos = plano.positions.iter().zip(&t).filter(|(p, _)| p.x.hypot(p.y) >= 2.0).map(|(_, q)| q.z.abs()).fold(0.0f32, f32::max);
    ok((a0 - 0.5).abs() < 1e-6 && (a1 - 0.5).abs() < 1e-6, "tirar: lo pintado sube 0,5 exacto", format!("{a0:.4}–{a1:.4}"));
    // el anillo medido va de 1,474 a 1,526 y el borde del disco pintado cae en la grilla (hasta 0,036 adentro): con la
    // pendiente de smoothstep en el medio (1,5), ±0,5·1,5·(0,026 + 0,036) = ±0,047
    ok((b0 - 0.25).abs() < 0.05 && (b1 - 0.25).abs() < 0.05, "tirar: a mitad de la banda (1,5 mm) sube 0,25 (±0,047 de la grilla)", format!("{b0:.4}–{b1:.4}"));
    ok(lejos < 1e-6, "tirar: desde 2 mm no se mueve nada", format!("{lejos:.2e}"));
    quieto[iq] = true;
    let wq = pesos_tirar(&plano, &movil, &quieto, 1.0, &[], 0.0);
    ok(wq[iq] == 0.0 && w[iq] > 0.4, "tirar: un vértice pintado «quieto» en la banda no se mueve", format!("peso {} (sin pintarlo {:.3})", wq[iq], w[iq]));
    let curva: Vec<Vec3> = (0..161).map(|k| Vec3::new(-4.0 + 0.05 * k as f32, 0.0, 0.0)).collect();   // sobre los vértices
    let wc = pesos_tirar(&plano, &movil, &vec![false; n], 1.0, &curva, 1.0);
    let sobre = plano.positions.iter().zip(&wc).filter(|(p, _)| p.y.abs() < 1e-4).map(|(_, &x)| x).fold(0.0f32, f32::max);
    let medio = plano.positions.iter().zip(&wc).filter(|(p, _)| (p.y.abs() - 0.5).abs() < 0.026 && p.x.abs() < 0.1).map(|(_, &x)| x).fold(0.0f32, f32::max);
    ok(sobre == 0.0 && (medio - 0.5).abs() < 0.08, "tirar: sobre la curva del margen no se mueve, a 0,5 mm de ella la mitad",
       format!("sobre {sobre} · a 0,5 mm {medio:.3}"));

    // ══ 5. EL TOPE DEL ESPESOR ══
    let mut cascara = losa(|_, _| 0.0);
    let k = cascara.positions.len();
    let arriba: Vec<Vec3> = cascara.positions.iter().map(|p| *p + Vec3::Z).collect();
    cascara.positions.extend(arriba);
    let tri: Vec<[u32; 3]> = cascara.indices.iter().map(|t| [t[0] + k as u32, t[2] + k as u32, t[1] + k as u32]).collect();
    cascara.indices.extend(tri);
    cascara.is_external = (0..2 * k).map(|i| i >= k).collect();
    cascara.compute_normals();
    let mut baja = cascara.clone();
    for i in k..2 * k { if baja.positions[i].x.hypot(baja.positions[i].y) < 1.0 { baja.positions[i].z -= 0.8; } }
    let fr = frenar_espesor(&cascara, &mut baja, 0.5);
    let zc = baja.positions[k..].iter().filter(|p| p.x.hypot(p.y) < 0.5).map(|p| p.z).fold(f32::MAX, f32::min);
    let intra_mov = (0..k).map(|i| baja.positions[i].distance(cascara.positions[i])).fold(0.0f32, f32::max);
    ok((zc - 0.5).abs() < 1e-4 && fr > 0 && intra_mov == 0.0, "el tope: bajar 0,8 la cara de 1 mm vuelve a 0,5 (el mínimo), sin tocar el intradós",
       format!("z {zc:.4} · frenó {fr} · intradós {intra_mov}"));

    // ══ 6. ABRASIÓN ══
    let ab = abrasion(&p0, Vec3::ZERO, Vec3::Z, &puntas, 0.3, 2.5);
    let tope_ab = ab.positions.iter().map(|p| p.z).fold(f32::MIN, f32::max);
    let alto_punta = puntas.iter().map(|p| p.z).fold(f32::MIN, f32::max);
    let por_cuspide: Vec<f32> = esperadas.iter().map(|e| ab.positions.iter().filter(|p| Vec3::new(p.x, p.y, 0.0).distance(*e) < 0.6)
        .map(|p| p.z).fold(f32::MIN, f32::max)).collect();
    let centro = ab.positions.iter().zip(&p0.positions).filter(|(_, q)| q.x.hypot(q.y) < 0.3).map(|(p, q)| p.distance(*q)).fold(0.0f32, f32::max);
    let costado = ab.positions.iter().zip(&p0.positions).filter(|(_, q)| q.z < 5.9).map(|(p, q)| p.distance(*q)).fold(0.0f32, f32::max);
    ok((tope_ab - (alto_punta - 0.3)).abs() < 1e-4 && por_cuspide.iter().all(|z| (z - (alto_punta - 0.3)).abs() < 0.01) && centro == 0.0 && costado == 0.0,
       "abrasión 0,3: cada cúspide queda 0,3 más baja (faceta), la fosa y el costado no se mueven",
       format!("punta {alto_punta:.3} → {tope_ab:.3} · por cúspide {:?} · fosa {centro} · costado {costado}", por_cuspide.iter().map(|z| (z * 1000.0).round() / 1000.0).collect::<Vec<_>>()));
    let ab0 = abrasion(&p0, Vec3::ZERO, Vec3::Z, &puntas, 0.0, 2.5);
    ok(ab0.positions == p0.positions, "contraprueba: abrasión 0 deja la pieza igual", String::new());

    // ══ 7. BANDA PINTADA A MANO ══
    let el: Vec<bool> = plano.positions.iter().map(|p| { let r = p.x.hypot(p.y); r > 1.0 + 1e-4 && r <= 3.0 + 1e-4 && p.x > 0.0 }).collect();
    let we = pesos_tirar_con(&plano, &movil, &vec![false; n], &el, 1.5, &[], 0.0);
    let en = |pred: &dyn Fn(&Vec3) -> bool| { let v: Vec<f32> = plano.positions.iter().zip(&we).filter(|(p, _)| pred(p)).map(|(_, &w)| w).collect(); (v.iter().cloned().fold(f32::MAX, f32::min), v.iter().cloned().fold(f32::MIN, f32::max)) };
    let (m0, m1) = en(&|p| (p.x.hypot(p.y) - 2.0).abs() < 0.026 && p.x > 0.5);
    let (_, o1) = en(&|p| p.x < -1.1);
    let (_, f1) = en(&|p| (p.x.hypot(p.y) - 3.0).abs() < 0.026 && p.x > 0.5);
    ok((m0 - 0.5).abs() < 0.05 && (m1 - 0.5).abs() < 0.05, "banda pintada: a r = 2 del lado pintado, la mitad (±0,05 de la grilla)", format!("{m0:.3}–{m1:.3}"));
    ok(o1 == 0.0, "banda pintada: del lado sin pintar no se mueve nada (la automática no actúa)", format!("{o1}"));
    ok(f1 < 0.01, "banda pintada: en su borde de afuera (r = 3) se apaga", format!("{f1:.4}"));

    // ══ 8. ABRASIÓN INCISAL ══
    let ai = abrasion_incisal(&p0, Vec3::ZERO, Vec3::Z, 0.3);
    let top_i = ai.positions.iter().map(|p| p.z).fold(f32::MIN, f32::max);
    // lo más alto de la pieza es 7,0001 (las cuatro gaussianas se suman un poco): la faceta va 0,3 por debajo de ESO
    let top0 = p0.positions.iter().map(|p| p.z).fold(f32::MIN, f32::max);
    let abajo = ai.positions.iter().zip(&p0.positions).filter(|(_, q)| q.z <= top0 - 0.3).map(|(p, q)| p.distance(*q)).fold(0.0f32, f32::max);
    ok((top_i - (top0 - 0.3)).abs() < 1e-5 && abajo == 0.0, "abrasión incisal 0,3: lo más alto queda 0,3 más abajo y lo de abajo igual",
       format!("{top0:.4} → {top_i:.4} · abajo {abajo}"));

    // ══ 9. SUBDIVIDIR ══
    let g = 21usize;
    let mut sv = Vec::new();
    for z in [0.0f32, 1.0] { for j in 0..g { for i in 0..g { sv.push(Vec3::new(-5.0 + 0.5 * i as f32, -5.0 + 0.5 * j as f32, z)); } } }
    let mut st: Vec<[u32; 3]> = Vec::new();
    for (capa, abajo) in [(0usize, true), (1, false)] {
        let o = (capa * g * g) as u32;
        for j in 0..g - 1 { for i in 0..g - 1 {
            let (a, b, c, d) = (o + (j * g + i) as u32, o + (j * g + i + 1) as u32, o + ((j + 1) * g + i + 1) as u32, o + ((j + 1) * g + i) as u32);
            if abajo { st.push([a, c, b]); st.push([a, d, c]); } else { st.push([a, b, c]); st.push([a, c, d]); }
        } }
    }
    let mut losa2 = TriMeshData::new(sv, st);
    losa2.is_external = (0..2 * g * g).map(|i| i >= g * g).collect();
    losa2.compute_normals();
    let area_arriba = |m: &TriMeshData| m.indices.iter().filter(|t| t.iter().all(|&v| m.is_external[v as usize])).map(|t| {
        let (a, b, c) = (m.positions[t[0] as usize], m.positions[t[1] as usize], m.positions[t[2] as usize]); 0.5 * (b - a).cross(c - a).length() }).sum::<f32>();
    let sueltas = |m: &TriMeshData| { let mut h: std::collections::HashMap<(u32, u32), u32> = Default::default();
        for t in &m.indices { for (a, b) in [(t[0], t[1]), (t[1], t[2]), (t[2], t[0])] { *h.entry(if a < b { (a, b) } else { (b, a) }).or_default() += 1; } }
        (h.values().filter(|&&c| c == 1).count(), h.values().filter(|&&c| c > 2).count()) };
    let c9 = Vec3::new(0.0, 0.0, 1.0);
    let (s1, k1) = subdividir_en_bola(&losa2, c9, 1.5, 0.1);
    let n9 = losa2.positions.len();
    let quietos = s1.positions[..n9] == losa2.positions[..];
    let arriba_nuevos = s1.positions[n9..].iter().all(|p| (p.z - 1.0).abs() < 1e-6) && s1.is_external[n9..].iter().all(|&e| e);
    let da = (area_arriba(&s1) - area_arriba(&losa2)).abs() / area_arriba(&losa2);
    let lejos = |m: &TriMeshData| m.indices.iter().filter(|t| t.iter().all(|&v| m.positions[v as usize].truncate().length() > 2.6)).count();
    ok(k1 > 0 && quietos && arriba_nuevos, "subdividir: lo de antes no se mueve y lo nuevo va todo arriba (no en el intradós)", format!("{k1} vértices nuevos"));
    ok(da < 1e-5 && sueltas(&s1) == sueltas(&losa2) && lejos(&s1) == lejos(&losa2),
       "la forma no cambia: mismo área arriba, ninguna arista suelta nueva, lejos de la bola igual",
       format!("Δárea {da:.1e} · sueltas {:?} contra {:?} · lejos {} contra {}", sueltas(&s1), sueltas(&losa2), lejos(&s1), lejos(&losa2)));
    let (mut s2, mut pasadas) = (s1.clone(), 1);
    loop { let (m, k) = subdividir_en_bola(&s2, c9, 1.5, 0.1); if k == 0 || pasadas > 12 { break; } s2 = m; pasadas += 1; }
    let largo_max = s2.indices.iter().flat_map(|t| [(t[0], t[1]), (t[1], t[2]), (t[2], t[0])]).filter(|&(a, b)| s2.is_external[a as usize] && s2.is_external[b as usize])
        .filter(|&(a, b)| (0.5 * (s2.positions[a as usize] + s2.positions[b as usize])).distance(c9) < 1.5)
        .map(|(a, b)| s2.positions[a as usize].distance(s2.positions[b as usize])).fold(0.0f32, f32::max);
    let (_, k3) = subdividir_en_bola(&s2, c9, 1.5, 0.1);
    ok(largo_max <= 0.2 + 1e-5 && k3 == 0 && pasadas <= 6, "pasando el pincel, las aristas de la bola llegan a ≤ 0,2 y ahí para (el piso de 0,1)",
       format!("{largo_max:.3} en {pasadas} pasadas · una más parte {k3}"));
    ok(da < 1e-5 && (area_arriba(&s2) - area_arriba(&losa2)).abs() / area_arriba(&losa2) < 1e-5 && sueltas(&s2) == sueltas(&losa2),
       "y después de todas las pasadas la forma sigue igual", format!("{:?}", sueltas(&s2)));

    // ══ 10. RECORTAR CONTRA LO DE AL LADO ══
    let placa = |x0: f32, x1: f32, z: f32| -> MeshCollider {
        let v = vec![Vec3::new(x0, -6.0, z), Vec3::new(x1, -6.0, z), Vec3::new(x1, 6.0, z), Vec3::new(x0, 6.0, z)];
        // mirando hacia abajo (−z): hacia la corona
        MeshCollider::from_mesh(&TriMeshData::new(v, vec![[0, 2, 1], [0, 3, 2]])).unwrap()
    };
    let k10 = g * g;
    let mut c10 = losa2.clone();
    let base10 = c10.clone();
    let v_arriba = placa(2.0, 6.0, 0.8);
    let mov = recortar_contra(&mut c10, &v_arriba, 0.05, &[], 0.0);
    let z_der = c10.positions[k10..].iter().filter(|p| p.x > 2.01).map(|p| p.z).fold(f32::MIN, f32::max);
    let z_der_min = c10.positions[k10..].iter().filter(|p| p.x > 2.01).map(|p| p.z).fold(f32::MAX, f32::min);
    let resto = c10.positions.iter().zip(&base10.positions).filter(|(q, _)| q.x < 1.99).map(|(a, b)| a.distance(*b)).fold(0.0f32, f32::max);
    ok(mov > 0 && (z_der - 0.75).abs() < 1e-5 && (z_der_min - 0.75).abs() < 1e-5 && resto == 0.0,
       "recortar: frente al vecino en 0,8, con holgura 0,05 la cara baja a 0,75; el resto no se mueve", format!("{mov} · {z_der_min:.4}–{z_der:.4} · resto {resto}"));
    let mut c11 = losa2.clone();
    let v_bajo = placa(-6.0, -2.0, 0.3);
    recortar_contra(&mut c11, &v_bajo, 0.05, &[], 0.0);
    let fr11 = frenar_espesor(&losa2, &mut c11, 0.5);
    let z_izq = c11.positions[k10..].iter().filter(|p| p.x < -2.01).map(|p| p.z).fold(f32::MAX, f32::min);
    let sig = siguen_cerca(&c11, &v_bajo, 0.05, 0.01, &[], 0.0);
    let esperan = c11.positions[k10..].iter().filter(|p| p.x < -1.99).count() as u32;  // la placa llega hasta x = −2 incluido
    ok(fr11 > 0 && (z_izq - 0.5).abs() < 1e-4 && sig == esperan, "si el recorte rompe el espesor mínimo, manda el mínimo (0,5) y se cuenta lo que sigue cerca",
       format!("z {z_izq:.4} · siguen {sig} de {esperan}"));
    let mut c12 = losa2.clone();
    let curva12: Vec<Vec3> = (0..=40).map(|i| Vec3::new(-5.0 + 0.25 * i as f32, 0.0, 1.0)).collect();
    recortar_contra(&mut c12, &v_arriba, 0.05, &curva12, 1.0);
    let junto = c12.positions[k10..].iter().zip(&losa2.positions[k10..]).filter(|(q, _)| q.y.abs() < 0.99).map(|(a, b)| a.distance(*b)).fold(0.0f32, f32::max);
    let lejos12 = c12.positions[k10..].iter().filter(|p| p.x > 2.01 && p.y.abs() > 1.01).map(|p| p.z).fold(f32::MIN, f32::max);
    ok(junto == 0.0 && (lejos12 - 0.75).abs() < 1e-5, "junto al margen (a menos de 1 mm de la curva) no se toca; lejos sí", format!("junto {junto} · lejos {lejos12:.4}"));
    let mut c13 = losa2.clone();
    // una placa a 0,02 por encima de la cara pero más allá de su borde (x de 5,5 a 8): lo más cercano de la placa es su
    // borde, al costado; con holgura 0,05 un recorte ciego bajaría el borde de la losa 0,03
    let costado = placa(5.5, 8.0, 1.02);
    let m13 = recortar_contra(&mut c13, &costado, 0.05, &[], 0.0);
    ok(c13.positions == losa2.positions, "contraprueba: una placa que no está enfrente (su borde queda al costado) no mueve nada", format!("{m13}"));

    // ══ 11. DISCO DE CORTE ══
    let (d1, nd1) = cortar_disco(&losa2, Vec3::new(0.0, 0.0, 0.8), Vec3::Z, 2.0);
    let adentro = d1.positions[k10..].iter().filter(|p| p.x.hypot(p.y) < 1.99).map(|p| (p.z - 0.8).abs()).fold(0.0f32, f32::max);
    let afuera = d1.positions.iter().zip(&losa2.positions).filter(|(_, q)| q.x.hypot(q.y) > 2.01 || q.z < 0.5).map(|(a, b)| a.distance(*b)).fold(0.0f32, f32::max);
    ok(nd1 > 0 && adentro < 1e-6 && afuera == 0.0, "disco: dentro del radio la cara baja al plano (0,8); afuera y el intradós no se mueven",
       format!("{nd1} cortados · |z − 0,8| {adentro:.1e} · afuera {afuera}"));
    let (mut d2, _) = cortar_disco(&losa2, Vec3::new(0.0, 0.0, 0.3), Vec3::Z, 2.0);
    frenar_espesor(&losa2, &mut d2, 0.5);
    let z2 = d2.positions[k10..].iter().filter(|p| p.x.hypot(p.y) < 1.5).map(|p| p.z).fold(f32::MAX, f32::min);
    ok((z2 - 0.5).abs() < 1e-4, "con el plano en 0,3 manda el espesor mínimo (0,5)", format!("{z2:.4}"));
    let ang = 20f32.to_radians();
    let nt = Vec3::new(0.0, ang.sin(), ang.cos());
    let (d3, _) = cortar_disco(&losa2, Vec3::new(0.0, 0.0, 0.8), nt, 2.0);
    let err3 = d3.positions[k10..].iter().zip(&losa2.positions[k10..]).filter(|(_, q)| q.x.hypot(q.y) < 1.0)
        .map(|(p, _)| (p - Vec3::new(0.0, 0.0, 0.8)).dot(nt).abs()).fold(0.0f32, f32::max);
    ok(err3 < 1e-5, "inclinado 20°, lo cortado queda sobre el plano inclinado", format!("{err3:.1e}"));
    let nm = normal_media(&losa2, Vec3::new(0.0, 0.0, 1.0), 1.0);
    ok(nm.distance(Vec3::Z) < 1e-4, "la normal media de la cara de arriba es +z", format!("{nm:?}"));

    println!("{}", if fallos == 0 { "TODO OK".to_string() } else { format!("{} FALLAS", fallos) });
    std::process::exit(if fallos == 0 { 0 } else { 1 });
}
