//! Para el Motor (Python, por `ctypes`): el punto más cercano de una malla para muchos puntos, EXACTO en doble
//! precisión, con el árbol de cajas de parry para no mirar cada triángulo. Nuestro (14/12).
//!
//! Cómo: el árbol (simple precisión) elige un triángulo; su distancia exacta d0 es una cota. Todos los triángulos cuya
//! caja toca el cubo de lado 2 (d0 + ε) alrededor del punto se miden exactos en doble precisión y gana el más cercano.
//! ε cubre el redondeo de las cajas a simple precisión (coordenadas centradas de decenas de mm: ~1e-5 mm), así que
//! ningún triángulo más cercano queda afuera.
use crate::geometry::mesh::{MeshCollider, TriMeshData};
use glam::{DVec3, Vec3};
use parry3d::bounding_volume::Aabb;
use parry3d::math::Vector as PVec;

const EPS: f64 = 1e-3;

pub struct Arbol {
    col: MeshCollider,
    v: Vec<DVec3>,
    f: Vec<[u32; 3]>,
    pn: Option<Pseudonormales>,
}

/// Dónde cae el punto más cercano de un triángulo: en la cara, en un vértice (0, 1, 2) o en una arista (0-1, 0-2, 1-2).
#[derive(Clone, Copy)]
enum Region {
    Cara,
    Vertice(usize),
    Arista(usize, usize),
}

/// El punto más cercano del triángulo (a, b, c) a p, y en qué región cae: proyección al plano y recorte contra las
/// siete regiones. Ericson, «Real-Time Collision Detection», 5.1.5 (lo mismo que `distancia.punto_en_triangulo`).
fn punto_en_triangulo(p: DVec3, a: DVec3, b: DVec3, c: DVec3) -> (DVec3, Region) {
    let (ab, ac, ap) = (b - a, c - a, p - a);
    let (d1, d2) = (ab.dot(ap), ac.dot(ap));
    if d1 <= 0.0 && d2 <= 0.0 {
        return (a, Region::Vertice(0));
    }
    let bp = p - b;
    let (d3, d4) = (ab.dot(bp), ac.dot(bp));
    if d3 >= 0.0 && d4 <= d3 {
        return (b, Region::Vertice(1));
    }
    let vc = d1 * d4 - d3 * d2;
    if vc <= 0.0 && d1 >= 0.0 && d3 <= 0.0 {
        return (a + ab * (d1 / (d1 - d3)), Region::Arista(0, 1));
    }
    let cp = p - c;
    let (d5, d6) = (ab.dot(cp), ac.dot(cp));
    if d6 >= 0.0 && d5 <= d6 {
        return (c, Region::Vertice(2));
    }
    let vb = d5 * d2 - d1 * d6;
    if vb <= 0.0 && d2 >= 0.0 && d6 <= 0.0 {
        return (a + ac * (d2 / (d2 - d6)), Region::Arista(0, 2));
    }
    let va = d3 * d6 - d5 * d4;
    if va <= 0.0 && (d4 - d3) >= 0.0 && (d5 - d6) >= 0.0 {
        return (b + (c - b) * ((d4 - d3) / ((d4 - d3) + (d5 - d6))), Region::Arista(1, 2));
    }
    let den = va + vb + vc;
    let den = if den.abs() > 1e-30 { den } else { 1e-30 };
    (a + ab * (vb / den) + ac * (vc / den), Region::Cara)
}

/// Las pseudonormales ponderadas por ángulo de vértices y aristas (Bærentzen y Aanæs, «Signed distance computation
/// using the angle weighted pseudonormal», IEEE TVCG 11(3), 2005): con la malla cerrada y orientada hacia afuera, el
/// signo de (p − q)·n en el punto más cercano q, con la pseudonormal del lugar donde cae, dice si p está afuera.
struct Pseudonormales {
    cara: Vec<DVec3>,
    vertice: Vec<DVec3>,
    arista: std::collections::HashMap<(u32, u32), DVec3>,
}

fn pseudonormales(v: &[DVec3], f: &[[u32; 3]]) -> Pseudonormales {
    let mut cara = Vec::with_capacity(f.len());
    let mut vertice = vec![DVec3::ZERO; v.len()];
    let mut arista = std::collections::HashMap::with_capacity(f.len() * 3 / 2);
    for t in f {
        let p = [v[t[0] as usize], v[t[1] as usize], v[t[2] as usize]];
        let n = (p[1] - p[0]).cross(p[2] - p[0]).normalize_or_zero();
        cara.push(n);
        for k in 0..3 {
            let (u, w) = (p[(k + 1) % 3] - p[k], p[(k + 2) % 3] - p[k]);
            let ang = u.angle_between(w);
            if ang.is_finite() {
                vertice[t[k] as usize] += n * ang;
            }
            let (i, j) = (t[k], t[(k + 1) % 3]);
            *arista.entry((i.min(j), i.max(j))).or_insert(DVec3::ZERO) += n;
        }
    }
    Pseudonormales { cara, vertice, arista }
}

impl Arbol {
    fn exacto(&self, p: DVec3, t: u32) -> (DVec3, f64, Region) {
        let [i, j, k] = self.f[t as usize];
        let (q, r) = punto_en_triangulo(p, self.v[i as usize], self.v[j as usize], self.v[k as usize]);
        (q, q.distance(p), r)
    }

    /// +1 si p está adentro de la malla cerrada, −1 si afuera (0 sobre ella), por la pseudonormal de donde cae q.
    fn signo(&self, p: DVec3, q: DVec3, t: u32, r: Region) -> f64 {
        let pn = match &self.pn { Some(x) => x, None => return 0.0 };
        let tri = self.f[t as usize];
        let n = match r {
            Region::Cara => pn.cara[t as usize],
            Region::Vertice(k) => pn.vertice[tri[k] as usize],
            Region::Arista(a, b) => {
                let (i, j) = (tri[a], tri[b]);
                pn.arista.get(&(i.min(j), i.max(j))).copied().unwrap_or(pn.cara[t as usize])
            }
        };
        let s = (p - q).dot(n);
        if s < 0.0 { 1.0 } else if s > 0.0 { -1.0 } else { 0.0 }
    }

    fn mas_cercano(&self, p: DVec3) -> (DVec3, f64, u32, Region) {
        let pf = Vec3::new(p.x as f32, p.y as f32, p.z as f32);
        let t0 = self.col.triangulo_cercano(pf);
        let (mut q, mut d, mut rg) = self.exacto(p, t0);
        let mut t = t0;
        let r = (d + EPS) as f32;
        let caja = Aabb::new(PVec::new(pf.x - r, pf.y - r, pf.z - r), PVec::new(pf.x + r, pf.y + r, pf.z + r));
        for c in self.col.bvh.bvh().intersect_aabb(&caja) {
            if c == t0 {
                continue;
            }
            let (q2, d2, r2) = self.exacto(p, c);
            if d2 < d || (d2 == d && c < t) {
                q = q2;
                d = d2;
                t = c;
                rg = r2;
            }
        }
        (q, d, t, rg)
    }
}

/// Arma el árbol de una malla: `v` son `nv` vértices (x, y, z en f64, mejor centrados), `f` son `nf` triángulos
/// (índices i64). Devuelve un puntero que se libera con `dc_arbol_liberar`, o nulo si la malla no sirve.
///
/// # Safety
/// `v` tiene `3 nv` valores y `f` tiene `3 nf`, todos índices válidos de `v`.
#[no_mangle]
pub unsafe extern "C" fn dc_arbol_nuevo(v: *const f64, nv: usize, f: *const i64, nf: usize, cerrada: i32) -> *mut Arbol {
    let v = std::slice::from_raw_parts(v, 3 * nv);
    let f = std::slice::from_raw_parts(f, 3 * nf);
    let vd: Vec<DVec3> = v.chunks_exact(3).map(|c| DVec3::new(c[0], c[1], c[2])).collect();
    let ind: Vec<[u32; 3]> = f.chunks_exact(3).map(|c| [c[0] as u32, c[1] as u32, c[2] as u32]).collect();
    let pos: Vec<Vec3> = vd.iter().map(|p| p.as_vec3()).collect();
    match MeshCollider::from_mesh(&TriMeshData::new(pos, ind.clone())) {
        Some(col) => {
            let pn = if cerrada != 0 { Some(pseudonormales(&vd, &ind)) } else { None };
            Box::into_raw(Box::new(Arbol { col, v: vd, f: ind, pn }))
        }
        None => std::ptr::null_mut(),
    }
}

/// # Safety
/// `a` salió de `dc_arbol_nuevo` y no se liberó antes.
#[no_mangle]
pub unsafe extern "C" fn dc_arbol_liberar(a: *mut Arbol) {
    if !a.is_null() {
        drop(Box::from_raw(a));
    }
}

/// El punto más cercano (`q`, 3 por punto), su distancia (`d`) y su triángulo (`t`) de cada uno de los `np` puntos `p`,
/// exactos en doble precisión. Si el árbol se armó con `cerrada`, `d` sale con signo: positiva adentro (como la de
/// trimesh). En varios hilos.
///
/// # Safety
/// `a` es un árbol vivo; `p` y `q` tienen `3 np` valores, `d` y `t` lugar para `np`.
#[no_mangle]
pub unsafe extern "C" fn dc_arbol_cercanos(a: *const Arbol, p: *const f64, np: usize, q: *mut f64, d: *mut f64, t: *mut i64) {
    let a = &*a;
    let p = std::slice::from_raw_parts(p, 3 * np);
    let q = std::slice::from_raw_parts_mut(q, 3 * np);
    let d = std::slice::from_raw_parts_mut(d, np);
    let t = std::slice::from_raw_parts_mut(t, np);
    let hilos = std::thread::available_parallelism().map(|n| n.get()).unwrap_or(1).min(8);
    let tanda = np.div_ceil(hilos.max(1)).max(1);
    std::thread::scope(|s| {
        for (((pp, qq), dd), tt) in p.chunks(3 * tanda).zip(q.chunks_mut(3 * tanda)).zip(d.chunks_mut(tanda)).zip(t.chunks_mut(tanda)) {
            s.spawn(move || {
                for (i, c) in pp.chunks_exact(3).enumerate() {
                    let pi = DVec3::new(c[0], c[1], c[2]);
                    let (qi, di, ti, ri) = a.mas_cercano(pi);
                    qq[3 * i..3 * i + 3].copy_from_slice(&[qi.x, qi.y, qi.z]);
                    dd[i] = if a.pn.is_some() { di * a.signo(pi, qi, ti, ri) } else { di };
                    tt[i] = ti as i64;
                }
            });
        }
    });
}
