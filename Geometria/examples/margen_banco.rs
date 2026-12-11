//! EL MARGEN DE APEX CONTRA EL BANCO (código propio del CAD, GPL-3.0). Fase 1 de `docs/general-apex.md`.
//!
//!   cargo run --release --example margen_banco -- <banco/casos> <salida.json> [--solo 011_16,012_21]
//!
//! Por caso, en el MARCO DE LA PIEZA (Z = eje de inserción, igual que `Motor/medir_banco.py`), sobre la arcada preparada:
//!   iman8      8 clics tomados del margen verdadero, con el imán de Apex (`add_control_point(.., true, ..)`)
//!   sin_iman8  los mismos 8 clics sin imán (sólo su spline proyectada a la superficie)
//!   auto       la detección de 1 clic de Apex desde el punto más alto del muñón, eje Z, 16 nodos, 6,2 mm
//!              (los mismos parámetros que su interfaz, `ui/margin_panel.rs`)
//! Deja las curvas: la distancia a la verdad la calcula `Motor/medir_margen_apex.py` con la función del banco.
use dentalcore_cad_geometria::geometry::margin::MarginLineController;
use dentalcore_cad_geometria::geometry::mesh::TriMeshData;
use glam::{Mat4, Vec3, Vec4};
use std::path::Path;
use std::time::Instant;

fn en_marco(m: &Mat4, p: Vec3) -> Vec3 {
    (*m * Vec4::new(p.x, p.y, p.z, 1.0)).truncate()
}

fn malla_en_marco(ruta: &Path, m: &Mat4) -> Result<TriMeshData, String> {
    let mut t = TriMeshData::load_stl(ruta)?;
    for p in t.positions.iter_mut() {
        *p = en_marco(m, *p);
    }
    t.compute_normals();
    Ok(t)
}

fn arr(v: &[Vec3]) -> serde_json::Value {
    serde_json::Value::Array(v.iter().map(|p| serde_json::json!([p.x, p.y, p.z])).collect())
}

fn main() {
    let args: Vec<String> = std::env::args().collect();
    let (casos, salida) = (Path::new(&args[1]), &args[2]);
    let solo: Option<Vec<String>> = args.iter().position(|a| a == "--solo").map(|i| args[i + 1].split(',').map(String::from).collect());
    let mut nombres: Vec<String> = std::fs::read_dir(casos).unwrap().filter_map(|e| e.ok()).map(|e| e.file_name().to_string_lossy().into_owned())
        .filter(|n| casos.join(n).join("verdad.json").exists()).collect();
    nombres.sort();
    if let Some(s) = &solo { nombres.retain(|n| s.contains(n)); }

    let mut out = serde_json::Map::new();
    for n in &nombres {
        let dir = casos.join(n);
        let v: serde_json::Value = serde_json::from_str(&std::fs::read_to_string(dir.join("verdad.json")).unwrap()).unwrap();
        // `marco_mundo_a_pieza` va por filas, como lo aplica `a_marco` (p @ M[:3,:3].T + M[:3,3]).
        let f: Vec<f32> = v["marco_mundo_a_pieza"].as_array().unwrap().iter().flat_map(|r| r.as_array().unwrap().iter().map(|x| x.as_f64().unwrap() as f32)).collect();
        let m = Mat4::from_cols_array(&[f[0], f[4], f[8], f[12], f[1], f[5], f[9], f[13], f[2], f[6], f[10], f[14], f[3], f[7], f[11], f[15]]);
        let verdad: Vec<Vec3> = v["margen_mm"].as_array().unwrap().iter().map(|p| {
            let a = p.as_array().unwrap();
            en_marco(&m, Vec3::new(a[0].as_f64().unwrap() as f32, a[1].as_f64().unwrap() as f32, a[2].as_f64().unwrap() as f32))
        }).collect();
        let (arcada, prep) = match (malla_en_marco(&dir.join("arcada_preparada.stl"), &m), malla_en_marco(&dir.join("preparacion.stl"), &m)) {
            (Ok(a), Ok(p)) => (a, p),
            (Err(e), _) | (_, Err(e)) => { out.insert(n.clone(), serde_json::json!({"error": e})); continue; }
        };
        let t0 = Instant::now();
        let mut c = MarginLineController::default();
        c.set_target_mesh(arcada);
        let prep_seg = t0.elapsed().as_secs_f32();
        // Los 8 clics: los mismos índices que el banco (`np.linspace(0, len, 8, endpoint=False).astype(int)`).
        let anclas: Vec<Vec3> = (0..8).map(|k| verdad[(k * verdad.len()) / 8]).collect();
        let mut caso = serde_json::Map::new();
        for (clave, iman) in [("iman8", true), ("sin_iman8", false)] {
            let t = Instant::now();
            c.clear();
            for &p in &anclas { c.add_control_point(p, iman, false); }
            caso.insert(clave.into(), serde_json::json!({"curva": arr(&c.curve_points), "seg": t.elapsed().as_secs_f32()}));
        }
        let semilla = prep.positions.iter().copied().max_by(|a, b| a.z.partial_cmp(&b.z).unwrap()).unwrap_or(Vec3::ZERO);
        let t = Instant::now();
        c.clear();
        c.auto_detect_margin_from_stump_top(semilla, Vec3::Z, 16, 6.2);
        caso.insert("auto".into(), serde_json::json!({"curva": arr(&c.curve_points), "seg": t.elapsed().as_secs_f32()}));
        // La misma detección sobre la PREPARACIÓN SOLA (en su interfaz se usa sobre el muñón, no sobre la arcada).
        let mut cm = MarginLineController::default();
        cm.set_target_mesh(prep.clone());
        let t = Instant::now();
        cm.auto_detect_margin_from_stump_top(semilla, Vec3::Z, 16, 6.2);
        caso.insert("auto_munon".into(), serde_json::json!({"curva": arr(&cm.curve_points), "seg": t.elapsed().as_secs_f32()}));
        cm.clear();
        for &p in &anclas { cm.add_control_point(p, true, false); }
        caso.insert("iman8_munon".into(), serde_json::json!({"curva": arr(&cm.curve_points), "seg": 0.0}));
        // Semilla CENTRADA: sobre el centro del muñón (promedio XY de la preparación), proyectada desde arriba. La de Apex
        // (el vértice más alto) en un molar cae en una cúspide, corrida del centro, y los perfiles radiales salen chuecos.
        let n_p = prep.positions.len().max(1) as f32;
        let cxy = prep.positions.iter().fold(Vec3::ZERO, |s, p| s + Vec3::new(p.x, p.y, 0.0)) / n_p;
        let zmax = prep.positions.iter().map(|p| p.z).fold(f32::MIN, f32::max);
        let centrada = cm.project_to_surface(Vec3::new(cxy.x, cxy.y, zmax + 1.0));
        cm.clear();
        let t = Instant::now();
        cm.auto_detect_margin_from_stump_top(centrada, Vec3::Z, 16, 6.2);
        caso.insert("auto_centrada".into(), serde_json::json!({"curva": arr(&cm.curve_points), "seg": t.elapsed().as_secs_f32()}));
        caso.insert("verdad".into(), arr(&verdad));
        caso.insert("preparar_seg".into(), serde_json::json!(prep_seg));
        eprintln!("{n}: listo ({:.2} s)", t0.elapsed().as_secs_f32());
        out.insert(n.clone(), serde_json::Value::Object(caso));
    }
    std::fs::write(salida, serde_json::to_string(&serde_json::Value::Object(out)).unwrap()).unwrap();
}
