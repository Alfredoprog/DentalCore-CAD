//! LA CÁSCARA DE APEX SOBRE UNA PREPARACIÓN PARA CARILLA (código propio del CAD, GPL-3.0).
//!
//!   cargo run --release --example carilla_banco -- <carillas/001_11> [espesor_mm]
//!
//! El caso lo fabrica `Motor/carilla_virtual.py`: la arcada con la cara vestibular tallada (ventana), el margen y el
//! diente original. Como en `corona_banco.rs`, la pieza colocada es el DIENTE ORIGINAL (aísla la cáscara de la
//! colocación) y el eje es el de inserción de la carilla (vestibular, la media de las normales de la ventana). Apex no
//! trae flujo de carilla: es el mismo `generate_crown_from_positioned_tooth` con el margen alrededor de la ventana.
//! `PIEZA=preop_pieza.stl` usa el Pre-Op registrado (`Motor/medir_preop.py --pieza`) en vez del diente original.
//! Deja `cascara_apex.stl` y `cascara_apex.json` (auditoría); lo mide `Motor/medir_carilla.py`. `SALIDA=cascara_preop`
//! cambia el nombre (para no pisar la del diente original).
use dentalcore_cad_geometria::carilla::{self, ParamCarilla};
use dentalcore_cad_geometria::core::case_manager::DesignParameters;
use dentalcore_cad_geometria::geometry::crown::CrownDesigner;
use dentalcore_cad_geometria::geometry::mesh::TriMeshData;
use glam::Vec3;
use std::path::Path;

fn leer(ruta: &Path) -> TriMeshData {
    let mut t = TriMeshData::load_stl(ruta).unwrap();
    t.compute_normals();
    t
}
fn v3(a: &serde_json::Value) -> Vec3 {
    let a = a.as_array().unwrap();
    Vec3::new(a[0].as_f64().unwrap() as f32, a[1].as_f64().unwrap() as f32, a[2].as_f64().unwrap() as f32)
}

fn main() {
    let args: Vec<String> = std::env::args().collect();
    let dir = Path::new(&args[1]);
    let v: serde_json::Value = serde_json::from_str(&std::fs::read_to_string(dir.join("verdad.json")).unwrap()).unwrap();
    // MARGEN=<json plano [x,y,z,...]>: otro margen (p. ej. la curva de Apex que arma la pantalla) en vez del verdadero
    let margen: Vec<Vec3> = match std::env::var("MARGEN") {
        Ok(f) => {
            let xs: Vec<f32> = serde_json::from_str(&std::fs::read_to_string(f).unwrap()).unwrap();
            xs.chunks(3).map(|c| Vec3::new(c[0], c[1], c[2])).collect()
        }
        Err(_) => v["margen_mm"].as_array().unwrap().iter().map(v3).collect(),
    };
    let eje = v3(&v["eje_insercion"]).normalize();
    let mut p = DesignParameters::default();
    p.auto_adapt_antagonist = false;
    p.margin_bevel_mm = 0.0;
    p.min_thickness_mm = args.get(2).and_then(|s| s.parse().ok()).unwrap_or(0.3);
    p.lock_insertion_axis = true;
    // sin compensación de fresa por defecto (FRESA=0,5 la prende con ese radio): aísla la cáscara
    let fresa: f32 = std::env::var("FRESA").ok().and_then(|x| x.parse().ok()).unwrap_or(0.0);
    p.drill_compensation_enabled = fresa > 0.0;
    p.drill_radius_mm = fresa;
    p.drill_compensation_offset_mm = 0.0;
    // PIEZA=<archivo del caso>: otra pieza en vez del diente original (p. ej. `preop_pieza.stl`, el Pre-Op registrado)
    let pieza = std::env::var("PIEZA").unwrap_or_else(|_| "diente_original.stl".into());
    let salida = std::env::var("SALIDA").unwrap_or_else(|_| "cascara_apex".into());
    let (stl, json) = (format!("{salida}.stl"), format!("{salida}.json"));
    let (arcada, diente) = (leer(&dir.join("arcada_superior_preparada.stl")), leer(&dir.join(&pieza)));
    // CARILLA=1: la cáscara propia (`carilla::generar`) en vez de la de corona de Apex
    if std::env::var("CARILLA").is_ok() {
        let pc = ParamCarilla { espaciador_mm: p.cement_gap_mm, espacio_margen_mm: p.marginal_gap_mm, rampa_mm: p.margin_ramp_width_mm };
        // EJE=propuesto: el que propone el CAD sin saber dónde está la ventana, en vez del verdadero
        let eje = if std::env::var("EJE").map(|x| x == "propuesto").unwrap_or(false) {
            let e = carilla::eje_propuesto(&arcada, &margen).unwrap();
            println!("eje propuesto a {:.2}° del verdadero", e.angle_between(eje).to_degrees());
            e
        } else { eje };
        let out = match carilla::generar(&arcada, &margen, &diente, eje, &pc) {
            Ok(c) => {
                let _ = c.malla.save_stl_binary(&dir.join(&stl));
                serde_json::json!({"valida": true, "expuestos": 0, "penetracion_mm": 0.0, "eje_corregido": false, "aviso": "",
                    "cascara": "carilla", "espaciador_mm": pc.espaciador_mm, "espesor_min_lejos_mm": c.espesor_min_mm,
                    "puntos_lejos": c.puntos_lejos_del_margen, "correccion_margen_max_mm": c.correccion_margen_max_mm,
                    "vertices": c.malla.positions.len(), "triangulos": c.malla.indices.len()})
            }
            Err(e) => serde_json::json!({"error": e}),
        };
        println!("{}", serde_json::to_string_pretty(&out).unwrap());
        std::fs::write(dir.join(&json), serde_json::to_string_pretty(&out).unwrap()).unwrap();
        return;
    }
    let r = CrownDesigner::generate_crown_from_positioned_tooth(&arcada, &margen, &diente, eje, &p, None);
    let out = match r {
        Ok((malla, a)) => {
            let _ = malla.save_stl_binary(&dir.join(&stl));
            serde_json::json!({"valida": a.valid_for_production, "expuestos": a.exposed_die_points,
                "penetracion_mm": a.max_penetration_mm, "eje_corregido": a.auto_adjusted_axis, "aviso": a.warning_message,
                "espesor_minimo_mm": p.min_thickness_mm, "radio_fresa_mm": p.drill_radius_mm * (p.drill_compensation_enabled as i32 as f32), "espaciador_mm": p.cement_gap_mm,
                "vertices": malla.positions.len(), "triangulos": malla.indices.len()})
        }
        Err(e) => serde_json::json!({"error": e}),
    };
    println!("{}", serde_json::to_string_pretty(&out).unwrap());
    std::fs::write(dir.join(&json), serde_json::to_string_pretty(&out).unwrap()).unwrap();
}
