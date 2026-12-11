//! EL PUENTE DE APEX CONTRA EL BANCO (código propio del CAD, GPL-3.0). Fase 5 de `docs/general-apex.md`.
//!
//!   cargo run --release --example puente_banco -- <banco/casos> <salida/> 012
//!
//! Dos casos del banco del MISMO paciente salen del mismo escaneo (mismas coordenadas: 012_14 y 012_16 difieren sólo en
//! la preparación), así que dan un puente 14-15-16 real: dos pilares preparados y el hueco del 15 entre las coronas.
//! En coordenadas del escaneo:
//!   eje común      la media de los dos ejes de inserción (un puente entra por UN eje: los pilares tienen que admitirlo)
//!   pilares        la cáscara de Apex sobre el DIENTE ORIGINAL (`corona_ideal.stl`) de cada caso, con su arcada como
//!                  muñón y el eje común (aísla el puente de la colocación, que ya se midió en la fase 2)
//!   póntico        `puente::colocar_pontico` (la pieza de biblioteca del medio, 15 / 25, en el hueco entre las coronas).
//!                  NO se adapta a la encía: en el banco el diente del medio está, y adaptarlo sería adaptarlo a ese diente
//!   conectores     `puente::fusionar` con el área del arnés (9 mm², la de Apex por defecto; sólo para medir, en el CAD
//!                  va con fuente)
//! Segunda pasada: con `<pac>_<p>_pontico_ajustado.stl` (el póntico ajustado por `Motor/ajustar_pontico_banco.py`
//! contra el antagonista y los dos pilares, la misma herramienta de «Oclusión») fusiona ése en vez del de biblioteca.
//! Deja `puente_<paciente>.stl` (fusionado), las unidades sueltas y `puente_<paciente>.json` (auditoría CAM, centros y
//! ejes de cada conector). El área REAL de cada conector la mide `Motor/medir_puente_apex.py`.
use dentalcore_cad_geometria::core::case_manager::DesignParameters;
use dentalcore_cad_geometria::geometry::crown::CrownDesigner;
use dentalcore_cad_geometria::puente;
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
    let (casos, salida, pac) = (Path::new(&args[1]), Path::new(&args[2]), args[3].as_str());
    std::fs::create_dir_all(salida).unwrap();
    let area: f32 = std::env::var("AREA").ok().and_then(|x| x.parse().ok()).unwrap_or(9.0);
    let mut resumen = serde_json::Map::new();
    for (a_fdi, p_fdi, b_fdi) in [(14, 15, 16), (24, 25, 26)] {
        let (ca, cb) = (casos.join(format!("{pac}_{a_fdi}")), casos.join(format!("{pac}_{b_fdi}")));
        if !ca.exists() || !cb.exists() { continue; }
        let va: serde_json::Value = serde_json::from_str(&std::fs::read_to_string(ca.join("verdad.json")).unwrap()).unwrap();
        let vb: serde_json::Value = serde_json::from_str(&std::fs::read_to_string(cb.join("verdad.json")).unwrap()).unwrap();
        // el eje de inserción de cada caso, en el escaneo: la fila Z del marco mundo→pieza
        let eje = |v: &serde_json::Value| v3(&v["marco_mundo_a_pieza"][2]).normalize();
        let ax = (eje(&va) + eje(&vb)).normalize();
        let margen = |v: &serde_json::Value| v["margen_mm"].as_array().unwrap().iter().map(v3).collect::<Vec<Vec3>>();
        let (ma, mb) = (margen(&va), margen(&vb));
        let mut p = DesignParameters::default();
        p.auto_adapt_antagonist = false;
        let ant = leer(&ca.join("antagonista.stl"));
        let mut caso = serde_json::Map::new();
        caso.insert("eje_comun".into(), serde_json::json!([ax.x, ax.y, ax.z]));
        caso.insert("angulo_entre_ejes_grados".into(), serde_json::json!(eje(&va).angle_between(eje(&vb)).to_degrees()));
        let pilar = |dir: &Path, m: &[Vec3]| CrownDesigner::generate_crown_from_positioned_tooth(
            &leer(&dir.join("arcada_preparada.stl")), m, &leer(&dir.join("corona_ideal.stl")), ax, &p, None);
        let (sa, sb) = match (pilar(&ca, &ma), pilar(&cb, &mb)) {
            (Ok(a), Ok(b)) => (a, b),
            (ra, rb) => {
                caso.insert("error".into(), serde_json::json!(format!("pilar {a_fdi}: {:?} · pilar {b_fdi}: {:?}", ra.err(), rb.err())));
                resumen.insert(format!("{a_fdi}-{p_fdi}-{b_fdi}"), serde_json::Value::Object(caso));
                continue;
            }
        };
        for (fdi, (_, aud)) in [(a_fdi, &sa), (b_fdi, &sb)] {
            caso.insert(format!("auditoria_{fdi}"), serde_json::json!({"valida": aud.valid_for_production, "eje_corregido": aud.auto_adjusted_axis,
                "expuestos": aud.exposed_die_points, "aviso": aud.warning_message}));
        }
        let (sa, sb) = (sa.0, sb.0);
        let colocado = match puente::colocar_pontico(p_fdi, &sa, &ma, &sb, &mb, ax, Some(&ant)) {
            Ok(c) => c,
            Err(e) => { caso.insert("error".into(), serde_json::json!(e)); resumen.insert(format!("{a_fdi}-{p_fdi}-{b_fdi}"), serde_json::Value::Object(caso)); continue; }
        };
        let hueco = colocado.hueco_mm;
        caso.insert("hueco_mm".into(), serde_json::json!(hueco));
        caso.insert("pontico_md_biblioteca_mm".into(), serde_json::json!(colocado.md_biblioteca_mm));
        caso.insert("anillo".into(), serde_json::json!(colocado.anillo.iter().map(|q| [q.x, q.y, q.z]).collect::<Vec<_>>()));
        // si `Motor/ajustar_pontico_banco.py` ya lo ajustó contra el antagonista y los pilares, se fusiona ése
        let ajustado = salida.join(format!("{pac}_{p_fdi}_pontico_ajustado.stl"));
        let pontico = if ajustado.exists() {
            caso.insert("pontico".into(), serde_json::json!("ajustado"));
            leer(&ajustado)
        } else {
            caso.insert("pontico".into(), serde_json::json!("biblioteca"));
            let _ = colocado.malla.save_stl_binary(&salida.join(format!("{pac}_{p_fdi}_pontico.stl")));
            colocado.malla.clone()
        };
        let _ = sa.save_stl_binary(&salida.join(format!("{pac}_{a_fdi}_pilar.stl")));
        let _ = sb.save_stl_binary(&salida.join(format!("{pac}_{b_fdi}_pilar.stl")));
        let unidades = vec![(a_fdi, sa, false), (p_fdi, pontico, true), (b_fdi, sb, false)];
        // `bajar_<pac>.json` ({"14-15-16": [b1, b2]}): cuánto bajar cada conector, de la medida anterior
        let bajar: Vec<f32> = std::fs::read_to_string(salida.join(format!("bajar_{pac}.json"))).ok()
            .and_then(|t| serde_json::from_str::<serde_json::Value>(&t).ok())
            .and_then(|v| v[format!("{a_fdi}-{p_fdi}-{b_fdi}")].as_array().map(|a| a.iter().map(|x| x.as_f64().unwrap_or(0.0) as f32).collect()))
            .unwrap_or(vec![0.0, 0.0]);
        caso.insert("bajar_mm".into(), serde_json::json!(bajar));
        let (fusionado, conectores) = match puente::fusionar(&unidades, &[area, area], &bajar, ax) {
            Ok(r) => r,
            Err(e) => { caso.insert("error".into(), serde_json::json!(e)); resumen.insert(format!("{a_fdi}-{p_fdi}-{b_fdi}"), serde_json::Value::Object(caso)); continue; }
        };
        let cam = fusionado.inspect_cam();
        let nombre = format!("puente_{pac}_{a_fdi}_{b_fdi}.stl");
        let _ = fusionado.save_stl_binary(&salida.join(&nombre));
        caso.insert("stl".into(), serde_json::json!(nombre));
        caso.insert("conectores".into(), serde_json::json!(conectores.iter().map(|c| serde_json::json!({"par": [c.par.0, c.par.1],
            "centro": [c.centro.x, c.centro.y, c.centro.z], "eje": [c.eje.x, c.eje.y, c.eje.z], "area_declarada_mm2": c.area_declarada_mm2})).collect::<Vec<_>>()));
        caso.insert("cam".into(), serde_json::json!({"valido": cam.valid, "estanco": cam.watertight, "volumen_mm3": cam.volume_mm3,
            "bordes_abiertos": cam.open_edges, "no_manifold": cam.non_manifold_edges, "plegadas": cam.folded_edges, "caras": cam.n_faces}));
        eprintln!("{pac} {a_fdi}-{p_fdi}-{b_fdi}: estanco {} · {} caras · hueco {hueco:.2} mm", cam.watertight, cam.n_faces);
        resumen.insert(format!("{a_fdi}-{p_fdi}-{b_fdi}"), serde_json::Value::Object(caso));
    }
    std::fs::write(salida.join(format!("puente_{pac}.json")), serde_json::to_string_pretty(&serde_json::Value::Object(resumen)).unwrap()).unwrap();
}
