//! LOS CONTACTOS DE APEX CONTRA EL BANCO (código propio del CAD, GPL-3.0). Fase 3 de `docs/general-apex.md`.
//!
//!   cargo run --release --example oclusion_banco -- <banco/casos> <salida de corona_banco/> --solo 011_16,012_21
//!
//! Parte de NUESTRA colocación (`<salida>/<caso>/colocada_nuestra.stl`, de `Motor/exportar_colocacion_banco.py`) y de la
//! ARCADA PREPARADA como muñón (el flujo real: no hay preparación suelta). Por caso, en el marco de la pieza:
//!   corona_sin_ant   la cáscara de Apex sin antagonista: la línea de base
//!   corona_con_ant   la cáscara con su adaptación oclusal incorporada (`auto_adapt_antagonist`, `generate_crown_…`)
//!   smart            sin_ant + `smart_occlusal_contacts` + `smart_proximal_contacts` (las herramientas del menú)
//!   con_ant_prox     con_ant + `smart_proximal_contacts`
//! Las distancias buscadas son las del arnés (`Motor/medir_banco.py: OBJETIVOS`): contacto justo, 0 mm, al antagonista y
//! a los vecinos; espesor mínimo 0,6 (el de Apex por defecto, sólo para medir). Deja los STL y `oclusion.json` con el
//! espesor mínimo que queda (distancia de cada vértice externo al intradós). Lo mide `Motor/medir_oclusion_apex.py`.
use dentalcore_cad_geometria::core::case_manager::DesignParameters;
use dentalcore_cad_geometria::geometry::crown::CrownDesigner;
use dentalcore_cad_geometria::geometry::mesh::TriMeshData;
use dentalcore_cad_geometria::geometry::smart_tools::SmartToolsEngine;
use glam::{Mat4, Vec3, Vec4};
use std::collections::BTreeMap;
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

/// Espesor de la cáscara: distancia de cada vértice EXTERNO al intradós (vértices no externos). Mínimo y p5.
fn espesor(c: &TriMeshData) -> serde_json::Value {
    if c.is_external.len() != c.positions.len() { return serde_json::json!(null); }
    let int: Vec<Vec3> = c.positions.iter().zip(&c.is_external).filter(|(_, &e)| !e).map(|(p, _)| *p).collect();
    if int.is_empty() { return serde_json::json!(null); }
    let grid = dentalcore_cad_geometria::geometry::sculpt::PointSpatialGrid::from_points(&int, 0.65);
    let mut d: Vec<f32> = c.positions.iter().zip(&c.is_external).filter(|(_, &e)| e).map(|(p, _)| grid.nearest(*p).0).collect();
    d.sort_by(|a, b| a.partial_cmp(b).unwrap());
    // el margen tiene espesor ~0 por construcción: se mira lejos de él, en el 5 % más fino y en el mínimo
    serde_json::json!({"min_mm": d[0], "p1_mm": d[d.len() / 100], "p5_mm": d[d.len() / 20], "n": d.len()})
}

fn main() {
    let args: Vec<String> = std::env::args().collect();
    let (casos, salida) = (Path::new(&args[1]), Path::new(&args[2]));
    let solo: Vec<String> = args.iter().position(|a| a == "--solo").map(|i| args[i + 1].split(',').map(String::from).collect()).unwrap_or_default();
    let mut params = DesignParameters::default();
    params.occlusal_contact_offset_mm = 0.0;
    params.proximal_contact_offset_mm = 0.0;
    let mut sin_ant = params.clone();
    sin_ant.auto_adapt_antagonist = false;
    let ocl: f32 = 0.0;
    let prox: f32 = 0.0;
    let mut resumen = serde_json::Map::new();
    for n in &solo {
        let dir = casos.join(n);
        let out = salida.join(n);
        let nuestra = out.join("colocada_nuestra.stl");
        if !nuestra.exists() { eprintln!("{n}: sin colocada_nuestra.stl"); continue; }
        let v: serde_json::Value = serde_json::from_str(&std::fs::read_to_string(dir.join("verdad.json")).unwrap()).unwrap();
        let m = marco(&v);
        let margen: Vec<Vec3> = v["margen_mm"].as_array().unwrap().iter().map(|p| {
            let a = p.as_array().unwrap();
            en_marco(&m, Vec3::new(a[0].as_f64().unwrap() as f32, a[1].as_f64().unwrap() as f32, a[2].as_f64().unwrap() as f32))
        }).collect();
        let (arcada, ant) = match (malla(&dir.join("arcada_preparada.stl"), &m), malla(&dir.join("antagonista.stl"), &m)) {
            (Ok(a), Ok(b)) => (a, b),
            _ => { eprintln!("{n}: no se pudieron leer las mallas"); continue; }
        };
        let mut pos = TriMeshData::load_stl(&nuestra).unwrap();
        pos.compute_normals();
        let mut caso = serde_json::Map::new();
        let mut guardar = |nombre: &str, c: &TriMeshData, seg: f32, caso: &mut serde_json::Map<String, serde_json::Value>| {
            let _ = c.save_stl_binary(&out.join(format!("oclu_{nombre}.stl")));
            caso.insert(nombre.into(), serde_json::json!({"espesor": espesor(c), "seg": seg}));
        };
        let t = Instant::now();
        let base = CrownDesigner::generate_crown_from_positioned_tooth(&arcada, &margen, &pos, Vec3::Z, &sin_ant, None);
        let t_base = t.elapsed().as_secs_f32();
        let t = Instant::now();
        let con = CrownDesigner::generate_crown_from_positioned_tooth(&arcada, &margen, &pos, Vec3::Z, &params, Some(&ant));
        let t_con = t.elapsed().as_secs_f32();
        match base {
            Ok((c, _)) => {
                guardar("corona_sin_ant", &c, t_base, &mut caso);
                let t = Instant::now();
                let o = SmartToolsEngine::smart_occlusal_contacts(&c, &ant, Vec3::Z, ocl, false, params.min_thickness_mm);
                let p = SmartToolsEngine::smart_proximal_contacts(&o, Some(&arcada), &margen, Vec3::Z, &BTreeMap::new(), prox, params.min_thickness_mm);
                guardar("smart", &p, t.elapsed().as_secs_f32(), &mut caso);
            }
            Err(e) => { caso.insert("corona_sin_ant".into(), serde_json::json!({"error": e})); }
        }
        match con {
            Ok((c, _)) => {
                guardar("corona_con_ant", &c, t_con, &mut caso);
                let t = Instant::now();
                let p = SmartToolsEngine::smart_proximal_contacts(&c, Some(&arcada), &margen, Vec3::Z, &BTreeMap::new(), prox, params.min_thickness_mm);
                guardar("con_ant_prox", &p, t.elapsed().as_secs_f32(), &mut caso);
            }
            Err(e) => { caso.insert("corona_con_ant".into(), serde_json::json!({"error": e})); }
        }
        eprintln!("{n}: listo");
        resumen.insert(n.clone(), serde_json::Value::Object(caso));
    }
    std::fs::write(salida.join("oclusion.json"), serde_json::to_string_pretty(&serde_json::Value::Object(resumen)).unwrap()).unwrap();
}
