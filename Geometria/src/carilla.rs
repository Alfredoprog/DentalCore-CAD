//! LA CÁSCARA DE LA CARILLA (código propio del CAD, GPL-3.0).
//!
//! Apex no trae flujo de carilla: su cáscara es la de una corona (la anatomía hasta el ecuador y la falda que vuelve al
//! margen). Con el margen alrededor de una ventana vestibular, el «ecuador» visto por el eje de inserción es el
//! contorno del diente, que queda AFUERA del margen: medido en el banco (`Motor/carilla_virtual.py`, 001_11) deja un ala
//! de hasta 1,2 mm más allá del margen y 52 mm² de cáscara fuera de la carilla. Una carilla es la pieza anatómica
//! RECORTADA en el margen, al ras del diente sin tallar.
//!
//! Cómo se arma, en el marco del eje de inserción `a` (vestibular) con origen en el centro del margen:
//!   · el margen visto por `a` tiene que ser estrellado desde su centro (si no, el eje no es el de esta carilla);
//!   · una grilla polar: del centro a cada punto del margen, `N_R` anillos, más apretados junto al margen (el chaflán);
//!   · por cada punto, un rayo por `-a` da la preparación (primer impacto sobre la arcada) y la pieza (primer impacto
//!     sobre la pieza colocada);
//!   · el intradós es la preparación corrida por su normal el hueco del cemento: `espacio_margen` en el margen,
//!     `espaciador` a `rampa` de él (suave);
//!   · afuera, la superficie de la pieza. Si la pieza no pasa justo por el margen, cerca de él se corre por `a` lo que
//!     le falta para llegar (todo en el margen, nada a `rampa`): termina al ras del diente sin tallar;
//!   · el anillo del margen es común a las dos caras: la carilla cierra en el margen.
//! El espesor no se fuerza acá: lo mide y lo juzga «Sólido» (`medir_solido`), igual que con la corona.
use crate::geometry::mesh::{MeshCollider, TriMeshData};
use glam::{Vec2, Vec3};

const N_THETA: usize = 144;
const N_R: usize = 32;
const ALTO: f32 = 30.0;
const PARED_MINIMA_MM: f32 = 0.002;

pub struct ParamCarilla {
    pub espaciador_mm: f32,
    pub espacio_margen_mm: f32,
    pub rampa_mm: f32,
}

pub struct Carilla {
    pub malla: TriMeshData,
    /// el espesor (por `a`) más chico a más de `rampa` del margen, y cuántos puntos de la grilla quedan ahí
    pub espesor_min_mm: f32,
    pub puntos_lejos_del_margen: usize,
    /// lo más que se corrió la pieza para llegar al margen
    pub correccion_margen_max_mm: f32,
    /// puntos junto al margen donde el chaflán no alcanzaba para el cemento (ahí la pared queda de 2 µm)
    pub cemento_comido: usize,
}

fn suave(x: f32) -> f32 {
    let t = x.clamp(0.0, 1.0);
    t * t * (3.0 - 2.0 * t)
}

/// `n` puntos repartidos por longitud sobre la poligonal cerrada `p`.
fn remuestrear(p: &[Vec3], n: usize) -> Vec<Vec3> {
    let m = p.len();
    let mut acum = vec![0.0f32; m + 1];
    for i in 0..m {
        acum[i + 1] = acum[i] + p[i].distance(p[(i + 1) % m]);
    }
    let total = acum[m];
    let mut out = Vec::with_capacity(n);
    let mut k = 0;
    for j in 0..n {
        let s = total * j as f32 / n as f32;
        while k + 1 < m && acum[k + 1] < s {
            k += 1;
        }
        let largo = (acum[k + 1] - acum[k]).max(1e-9);
        out.push(p[k].lerp(p[(k + 1) % m], (s - acum[k]) / largo));
    }
    out
}

/// Un rayo que pasa justo por una arista o un vértice se puede escapar entre los triángulos: si no pega, se reintenta
/// corrido 0,1 µm para cada lado.
fn rayo(col: &MeshCollider, o: Vec3, d: Vec3, largo: f32) -> Option<(Vec3, Vec3)> {
    let (u, v) = d.any_orthonormal_pair();
    for k in [Vec3::ZERO, u, -u, v, -v] {
        if let Some((_, h, n)) = col.cast_ray_with_normal(o + k * 1e-4, d, largo) {
            return Some((h, n));
        }
    }
    None
}

fn distancia_a_poligono(q: Vec2, poly: &[Vec2]) -> f32 {
    let mut d = f32::MAX;
    for i in 0..poly.len() {
        let (a, b) = (poly[i], poly[(i + 1) % poly.len()]);
        let ab = b - a;
        let t = ((q - a).dot(ab) / ab.length_squared().max(1e-12)).clamp(0.0, 1.0);
        d = d.min(q.distance(a + ab * t));
    }
    d
}

pub fn generar(arcada: &TriMeshData, margen: &[Vec3], pieza: &TriMeshData, eje: Vec3, p: &ParamCarilla) -> Result<Carilla, String> {
    if margen.len() < 8 {
        return Err("Falta el margen de la carilla.".into());
    }
    let a = eje.normalize_or_zero();
    if a == Vec3::ZERO {
        return Err("El eje de inserción no puede ser nulo.".into());
    }
    let e1 = if a.x.abs() < 0.9 { Vec3::X } else { Vec3::Y };
    let e1 = (e1 - a * e1.dot(a)).normalize();
    let e2 = a.cross(e1);
    let m = remuestrear(margen, N_THETA);
    let o = m.iter().copied().sum::<Vec3>() / m.len() as f32;
    let a2 = |x: Vec3| Vec2::new((x - o).dot(e1), (x - o).dot(e2));
    let m2: Vec<Vec2> = m.iter().map(|&x| a2(x)).collect();
    let c2 = m2.iter().copied().sum::<Vec2>() / m2.len() as f32;

    // estrellado: el ángulo alrededor del centro avanza siempre para el mismo lado
    let ang: Vec<f32> = m2.iter().map(|q| (q.y - c2.y).atan2(q.x - c2.x)).collect();
    let paso = |i: usize| {
        let mut d = ang[(i + 1) % N_THETA] - ang[i];
        if d > std::f32::consts::PI { d -= 2.0 * std::f32::consts::PI; }
        if d < -std::f32::consts::PI { d += 2.0 * std::f32::consts::PI; }
        d
    };
    let sentido = (0..N_THETA).map(paso).sum::<f32>().signum();
    if (0..N_THETA).any(|i| paso(i) * sentido <= 0.0) {
        return Err("El margen visto por el eje de inserción no es estrellado desde su centro: el eje no es el de esta carilla (o el margen se cruza).".into());
    }

    let col_arcada = MeshCollider::from_mesh(arcada).ok_or("La arcada no trae malla.")?;
    let col_pieza = MeshCollider::from_mesh(pieza).ok_or("La pieza no trae malla.")?;
    let punto = |q: Vec2| o + e1 * q.x + e2 * q.y + a * ALTO;

    // lo que le falta a la pieza para pasar por cada punto del margen, medido por `a`
    let mut delta = vec![0.0f32; N_THETA];
    for j in 0..N_THETA {
        let (h, _) = rayo(&col_pieza, punto(m2[j]), -a, 2.0 * ALTO)
            .ok_or("La pieza colocada no cubre el margen: hay que acercarla a la ventana.")?;
        delta[j] = (m[j] - h).dot(a);
    }

    // grilla: anillo 0 = centro (un vértice), anillos 1..N_R-1, anillo N_R = el margen (común a las dos caras)
    let mut afuera: Vec<Vec3> = Vec::new();
    let mut adentro: Vec<Vec3> = Vec::new();
    let (mut esp_min, mut lejos, mut corr_max) = (f32::MAX, 0usize, delta.iter().fold(0.0f32, |x, &d| x.max(d.abs())));
    let mut cemento_comido = 0usize;
    let comido = &mut cemento_comido;
    let mut uno = |q: Vec2, d_j: f32| -> Result<(Vec3, Vec3), String> {
        let s = distancia_a_poligono(q, &m2);
        let (hd, nd) = rayo(&col_arcada, punto(q), -a, 2.0 * ALTO)
            .ok_or("Un rayo por el eje no encontró la preparación: la ventana tiene que verse entera desde vestibular.")?;
        // la normal del impacto viene contra el rayo (`-a`): ya apunta hacia `a`, afuera de la preparación
        if nd.dot(a) < 0.1 {
            return Err("La preparación tiene un socavado respecto del eje de inserción de la carilla.".into());
        }
        let (ht, _) = rayo(&col_pieza, punto(q), -a, 2.0 * ALTO)
            .ok_or("La pieza colocada no cubre toda la ventana: hay que acercarla.")?;
        let w = suave(s / p.rampa_mm.max(1e-3));
        let gap = p.espacio_margen_mm + (p.espaciador_mm - p.espacio_margen_mm) * w;
        let ext = ht + a * d_j * (1.0 - w);
        let mut int = hd + nd * gap;
        // junto al margen el chaflán todavía no tiene la hondura del cemento: el intradós quedaría por fuera de la cara
        // de afuera (espesor negativo). Ahí el cemento se come y queda una pared de 2 µm: con 0 las dos caras
        // comparten vértices y, soldadas, las aristas quedan de a cuatro caras (medido: 012_11 y 013_11)
        if (ext - int).dot(a) < PARED_MINIMA_MM {
            int = ext - a * PARED_MINIMA_MM;
            *comido += 1;
        }
        if s >= p.rampa_mm {
            esp_min = esp_min.min((ext - int).dot(a));
            lejos += 1;
        }
        corr_max = corr_max.max((d_j * (1.0 - w)).abs());
        Ok((ext, int))
    };
    let (e, i) = uno(c2, delta.iter().sum::<f32>() / N_THETA as f32)?;
    afuera.push(e);
    adentro.push(i);
    for r in 1..N_R {
        // más apretados junto al margen, donde está el chaflán: 1 − (1 − u)^1,5
        let t = 1.0 - (1.0 - r as f32 / N_R as f32).powf(1.5);
        for j in 0..N_THETA {
            let (e, i) = uno(c2 + (m2[j] - c2) * t, delta[j])?;
            afuera.push(e);
            adentro.push(i);
        }
    }
    // índices: [afuera (1 + (N_R-1)·N_THETA)] [adentro (igual)] [margen N_THETA]
    let n_cara = afuera.len();
    let base_margen = 2 * n_cara;
    let id = |cara: usize, r: usize, j: usize| -> u32 {
        let j = j % N_THETA;
        if r == N_R { (base_margen + j) as u32 } else if r == 0 { (cara * n_cara) as u32 } else { (cara * n_cara + 1 + (r - 1) * N_THETA + j) as u32 }
    };
    let mut caras: Vec<[u32; 3]> = Vec::new();
    for cara in 0..2 {
        let mut tri = |x: u32, y: u32, z: u32| if cara == 0 { caras.push([x, y, z]) } else { caras.push([x, z, y]) };
        for j in 0..N_THETA {
            tri(id(cara, 0, 0), id(cara, 1, j), id(cara, 1, j + 1));
        }
        for r in 1..N_R {
            for j in 0..N_THETA {
                let (p00, p01, p10, p11) = (id(cara, r, j), id(cara, r, j + 1), id(cara, r + 1, j), id(cara, r + 1, j + 1));
                tri(p00, p10, p11);
                tri(p00, p11, p01);
            }
        }
    }
    let mut pos = afuera;
    pos.extend(adentro);
    pos.extend(m.iter().copied());
    let mut malla = TriMeshData::new(pos, caras);
    // afuera tiene que mirar a `a`: si la grilla giró al revés, se dan vuelta todas
    malla.compute_normals();
    let normal_centro = {
        let [x, y, z] = malla.indices[0];
        let (px, py, pz) = (malla.positions[x as usize], malla.positions[y as usize], malla.positions[z as usize]);
        (py - px).cross(pz - px)
    };
    if normal_centro.dot(a) < 0.0 {
        for t in malla.indices.iter_mut() {
            t.swap(1, 2);
        }
        malla.compute_normals();
    }
    let mut ext = vec![false; malla.positions.len()];
    for x in ext.iter_mut().take(n_cara) {
        *x = true;
    }
    malla.is_external = ext;
    Ok(Carilla { malla, espesor_min_mm: if lejos > 0 { esp_min } else { 0.0 }, puntos_lejos_del_margen: lejos, correccion_margen_max_mm: corr_max, cemento_comido })
}

/// El eje de inserción que se propone para la carilla: la normal del margen (Newell: la suma de los productos
/// cruzados alrededor de su centro), orientada hacia afuera del diente, y corregida con lo que se ve de la ventana
/// desde ahí (la media de las normales donde pegan los rayos por adentro del margen). En el banco de carillas el eje
/// verdadero es la media de las normales de la ventana: esto es lo mismo sin saber dónde está la ventana.
pub fn eje_propuesto(arcada: &TriMeshData, margen: &[Vec3]) -> Result<Vec3, String> {
    if margen.len() < 8 {
        return Err("Falta el margen de la carilla.".into());
    }
    let m = remuestrear(margen, N_THETA);
    let o = m.iter().copied().sum::<Vec3>() / m.len() as f32;
    let mut n = Vec3::ZERO;
    for j in 0..N_THETA {
        n += (m[j] - o).cross(m[(j + 1) % N_THETA] - o);
    }
    let mut n = n.normalize_or_zero();
    if n == Vec3::ZERO {
        return Err("El margen no encierra nada.".into());
    }
    let col = MeshCollider::from_mesh(arcada).ok_or("La arcada no trae malla.")?;
    // hacia afuera: del lado donde está la superficie (un rayo desde lejos por cada lado, el que pega más cerca del
    // centro del margen viene de afuera; desde adentro se cruza primero la cara palatina)
    let pega = |d: Vec3| rayo(&col, o + d * ALTO, -d, 2.0 * ALTO).map(|(h, _)| h.distance(o)).unwrap_or(f32::MAX);
    if pega(-n) < pega(n) {
        n = -n;
    }
    for _ in 0..2 {
        let e1 = if n.x.abs() < 0.9 { Vec3::X } else { Vec3::Y };
        let e1 = (e1 - n * e1.dot(n)).normalize();
        let e2 = n.cross(e1);
        let mut suma = Vec3::ZERO;
        for j in (0..N_THETA).step_by(4) {
            let r = m[j] - o;
            for t in [0.2f32, 0.45, 0.7] {
                let q = o + e1 * (r.dot(e1) * t) + e2 * (r.dot(e2) * t);
                if let Some((_, nh)) = rayo(&col, q + n * ALTO, -n, 2.0 * ALTO) {
                    suma += nh;
                }
            }
        }
        let nueva = suma.normalize_or_zero();
        if nueva == Vec3::ZERO {
            return Err("Ningún rayo por el eje encontró la ventana.".into());
        }
        n = nueva;
    }
    Ok(n)
}
