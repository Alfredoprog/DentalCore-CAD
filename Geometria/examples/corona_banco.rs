//! LA CORONA DE APEX CONTRA EL BANCO (código propio del CAD, GPL-3.0). Fase 2 de `docs/general-apex.md`.
//!
//!   cargo run --release --example corona_banco -- <banco/casos> <salida/> [--solo 011_16,012_21]
//!
//! Por caso, en el MARCO DE LA PIEZA (Z = eje de inserción), con el MARGEN VERDADERO (como el arnés: el error del
//! margen no se le carga a la corona) y los parámetros por defecto de Apex (sólo para medir; en el CAD cada cota va con
//! su fuente):
//!   biblioteca  su flujo entero: la pieza FDI de su biblioteca colocada (`place_library_tooth_world`, con muñón y
//!               antagonista) y la corona (`generate_crown_from_positioned_tooth`)
//!   ideal       la corona sobre el DIENTE ORIGINAL (`corona_ideal.stl`) como pieza posicionada: mide su cáscara
//!               (cemento, cierre en el margen, cobertura del muñón) sin la biblioteca de por medio
//! Deja por caso `<caso>/{colocada,corona_biblioteca,corona_ideal}.stl` y `resumen.json` con la auditoría de Apex
//! (cobertura del muñón, penetración, eje corregido) y los tiempos. Lo mide `Motor/medir_corona_apex.py`.
use dentalcore_cad_geometria::core::case_manager::DesignParameters;
use dentalcore_cad_geometria::core::library_manager::ToothLibraryManager;
use dentalcore_cad_geometria::geometry::crown::{CrownDesigner, DieInterfaceAudit};
use dentalcore_cad_geometria::geometry::mesh::TriMeshData;
use glam::{Mat4, Vec3, Vec4};
use std::path::Path;
use std::time::Instant;

fn marco(v: &serde_json::Value) -> Mat4 {
    let f: Vec<f32> = v["marco_mundo_a_pieza"].as_array().unwrap().iter()
        .flat_map(|r| r.as_array().unwrap().iter().map(|x| x.as_f64().unwrap() as f32)).collect();
    Mat4::from_cols_array(&[f[0], f[4], f[8], f[12], f[1], f[5], f[9], f[13], f[2], f[6], f[10], f[14], f[3], f[7], f[11], f[15]])
}
fn en_marco(m: &Mat4, p: Vec3) -> Vec3 { (*m * Vec4::new(p.x, p.y, p.z, 1.0)).truncate() }
fn malla(ruta: &Path, m: &Mat4) -> Result<TriMeshData, String> {
    let mut t = TriMeshData::load_stl(ruta)?;
    for p in t.positions.iter_mut() { *p = en_marco(m, *p); }
    t.compute_normals();
    Ok(t)
}
fn auditoria(a: &DieInterfaceAudit) -> serde_json::Value {
    serde_json::json!({"valida_para_produccion": a.valid_for_production, "margen_se_cruza": a.margin_self_intersecting,
        "puntos_muñon_expuestos": a.exposed_die_points, "penetracion_max_mm": a.max_penetration_mm,
        "voladizo_margen": a.overhang_margin_count, "eje_corregido": a.auto_adjusted_axis,
        "eje_efectivo": [a.effective_axis.x, a.effective_axis.y, a.effective_axis.z], "bloqueo_virtual": a.blockout_applied,
        "aviso": a.warning_message})
}

fn main() {
    let args: Vec<String> = std::env::args().collect();
    let (casos, salida) = (Path::new(&args[1]), Path::new(&args[2]));
    let solo: Option<Vec<String>> = args.iter().position(|a| a == "--solo").map(|i| args[i + 1].split(',').map(String::from).collect());
    let mut nombres: Vec<String> = std::fs::read_dir(casos).unwrap().filter_map(|e| e.ok()).map(|e| e.file_name().to_string_lossy().into_owned())
        .filter(|n| casos.join(n).join("verdad.json").exists()).collect();
    nombres.sort();
    if let Some(s) = &solo { nombres.retain(|n| s.contains(n)); }
    let params = DesignParameters::default();
    let mut resumen = serde_json::Map::new();
    for n in &nombres {
        let dir = casos.join(n);
        let out = salida.join(n);
        std::fs::create_dir_all(&out).unwrap();
        let v: serde_json::Value = serde_json::from_str(&std::fs::read_to_string(dir.join("verdad.json")).unwrap()).unwrap();
        let m = marco(&v);
        let fdi: i32 = n.rsplit('_').next().unwrap().parse().unwrap();
        let margen: Vec<Vec3> = v["margen_mm"].as_array().unwrap().iter().map(|p| {
            let a = p.as_array().unwrap();
            en_marco(&m, Vec3::new(a[0].as_f64().unwrap() as f32, a[1].as_f64().unwrap() as f32, a[2].as_f64().unwrap() as f32))
        }).collect();
        let (prep, ant, ideal) = match (malla(&dir.join("preparacion.stl"), &m), malla(&dir.join("antagonista.stl"), &m), malla(&dir.join("corona_ideal.stl"), &m)) {
            (Ok(a), Ok(b), Ok(c)) => (a, b, c),
            _ => { resumen.insert(n.clone(), serde_json::json!({"error": "no se pudieron leer las mallas"})); continue; }
        };
        let mut caso = serde_json::Map::new();
        // biblioteca: colocar + corona
        let t = Instant::now();
        let lib = ToothLibraryManager::generate_procedural_tooth_crown(fdi);
        let colocada = CrownDesigner::place_library_tooth_world(&lib, &margen, Vec3::Z, &params, Some(&prep), Some(&ant));
        let t_col = t.elapsed().as_secs_f32();
        let _ = colocada.save_stl_binary(&out.join("colocada.stl"));
        match CrownDesigner::generate_crown_from_positioned_tooth(&prep, &margen, &colocada, Vec3::Z, &params, Some(&ant)) {
            Ok((c, a)) => {
                let _ = c.save_stl_binary(&out.join("corona_biblioteca.stl"));
                caso.insert("biblioteca".into(), serde_json::json!({"auditoria": auditoria(&a), "seg_colocar": t_col, "seg_total": t.elapsed().as_secs_f32()}));
            }
            Err(e) => { caso.insert("biblioteca".into(), serde_json::json!({"error": e})); }
        }
        // ideal: la cáscara sobre el diente original
        let t = Instant::now();
        match CrownDesigner::generate_crown_from_positioned_tooth(&prep, &margen, &ideal, Vec3::Z, &params, Some(&ant)) {
            Ok((c, a)) => {
                let _ = c.save_stl_binary(&out.join("corona_ideal.stl"));
                caso.insert("ideal".into(), serde_json::json!({"auditoria": auditoria(&a), "seg_total": t.elapsed().as_secs_f32()}));
            }
            Err(e) => { caso.insert("ideal".into(), serde_json::json!({"error": e})); }
        }
        // ideal_sin_fresa: la misma cáscara sin compensación de fresa (separa el espaciador declarado del alivio de la fresa)
        let mut sin_fresa = params.clone();
        sin_fresa.drill_compensation_enabled = false;
        match CrownDesigner::generate_crown_from_positioned_tooth(&prep, &margen, &ideal, Vec3::Z, &sin_fresa, Some(&ant)) {
            Ok((c, a)) => { let _ = c.save_stl_binary(&out.join("corona_ideal_sin_fresa.stl"));
                caso.insert("ideal_sin_fresa".into(), serde_json::json!({"auditoria": auditoria(&a)})); }
            Err(e) => { caso.insert("ideal_sin_fresa".into(), serde_json::json!({"error": e})); }
        }
        // ideal_arcada: el «muñón» es la ARCADA PREPARADA entera, como en el flujo real (no hay preparación suelta)
        if let Ok(arcada) = malla(&dir.join("arcada_preparada.stl"), &m) {
            match CrownDesigner::generate_crown_from_positioned_tooth(&arcada, &margen, &ideal, Vec3::Z, &params, Some(&ant)) {
                Ok((c, a)) => { let _ = c.save_stl_binary(&out.join("corona_ideal_arcada.stl"));
                    caso.insert("ideal_arcada".into(), serde_json::json!({"auditoria": auditoria(&a)})); }
                Err(e) => { caso.insert("ideal_arcada".into(), serde_json::json!({"error": e})); }
            }
        }
        // híbrida: NUESTRA colocación (biblioteca propia, contactos, antagonista; `Motor/exportar_colocacion_banco.py`,
        // ya en el marco de la pieza) con la cáscara de Apex encima.
        let nuestra = out.join("colocada_nuestra.stl");
        if nuestra.exists() {
            let t = Instant::now();
            match TriMeshData::load_stl(&nuestra).map(|mut m| { m.compute_normals(); m })
                .and_then(|pos| CrownDesigner::generate_crown_from_positioned_tooth(&prep, &margen, &pos, Vec3::Z, &params, Some(&ant))) {
                Ok((c, a)) => {
                    let _ = c.save_stl_binary(&out.join("corona_hibrida.stl"));
                    caso.insert("hibrida".into(), serde_json::json!({"auditoria": auditoria(&a), "seg_total": t.elapsed().as_secs_f32()}));
                }
                Err(e) => { caso.insert("hibrida".into(), serde_json::json!({"error": e})); }
            }
        }
        caso.insert("parametros".into(), serde_json::json!({"cemento_mm": params.cement_gap_mm, "marginal_mm": params.marginal_gap_mm,
            "rampa_mm": params.margin_ramp_width_mm, "espesor_min_mm": params.min_thickness_mm}));
        eprintln!("{n}: listo");
        resumen.insert(n.clone(), serde_json::Value::Object(caso));
    }
    std::fs::write(salida.join("resumen.json"), serde_json::to_string_pretty(&serde_json::Value::Object(resumen)).unwrap()).unwrap();
}
