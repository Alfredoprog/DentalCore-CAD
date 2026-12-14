use dentalcore::{
    carilla,
    core::case_manager::DesignParameters,
    geometry::{crown::CrownDesigner, mesh::TriMeshData},
};
use glam::Vec3;
use serde::Deserialize;
use serde_json::json;
use std::path::PathBuf;

#[derive(Deserialize)]
struct Pedido {
    tipo: String,
    arcada: PathBuf,
    pieza: PathBuf,
    margen: Vec<Vec3>,
    eje: Vec3,
    espaciador_mm: f32,
    espacio_margen_mm: f32,
    rampa_mm: f32,
    espesor_minimo_mm: f32,
}

fn main() -> Result<(), String> {
    let q: Pedido = serde_json::from_reader(std::io::stdin()).map_err(|e| e.to_string())?;
    let eje = q.eje.try_normalize().ok_or("Eje inválido")?;
    if q.margen.len() < 8
        || q.rampa_mm <= 0.
        || q.espesor_minimo_mm <= 0.
        || q.espacio_margen_mm < 0.
        || q.espaciador_mm < 0.
    {
        return Err("Revisar margen o parámetros".into());
    }
    let mut arcada = TriMeshData::load_stl(&q.arcada)?;
    let mut pieza = TriMeshData::load_stl(&q.pieza)?;
    arcada.compute_normals();
    pieza.compute_normals();
    let (malla, auditoria, efectivo) = match q.tipo.as_str() {
        "carilla" => {
            let p = carilla::ParamCarilla {
                espaciador_mm: q.espaciador_mm,
                espacio_margen_mm: q.espacio_margen_mm,
                rampa_mm: q.rampa_mm,
            };
            let c = carilla::generar(&arcada, &q.margen, &pieza, eje, &p)?;
            let audit = json!({"espesor_min_mm":c.espesor_min_mm,"cemento_comido":c.cemento_comido,
                "correccion_margen_max_mm":c.correccion_margen_max_mm});
            (c.malla, audit, eje)
        }
        "corona" => {
            let p = DesignParameters {
                cement_gap_mm: q.espaciador_mm,
                marginal_gap_mm: q.espacio_margen_mm,
                margin_ramp_width_mm: q.rampa_mm,
                min_thickness_mm: q.espesor_minimo_mm,
                drill_compensation_enabled: false,
                margin_bevel_mm: 0.,
                lock_insertion_axis: true,
                ..Default::default()
            };
            let (m, a) = CrownDesigner::generate_crown_from_positioned_tooth(
                &arcada, &q.margen, &pieza, eje, &p, None,
            )?;
            (
                m,
                json!({"valida_para_produccion":a.valid_for_production,"aviso":a.warning_message,
                "expuestos":a.exposed_die_points,"penetracion_mm":a.max_penetration_mm}),
                a.effective_axis,
            )
        }
        _ => return Err("Tipo desconocido".into()),
    };
    serde_json::to_writer(
        std::io::stdout(),
        &json!({"posiciones":malla.positions,"indices":malla.indices,
        "auditoria":auditoria,"eje_insercion":efectivo,"oclusal":eje}),
    )
    .map_err(|e| e.to_string())
}
