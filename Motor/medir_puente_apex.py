"""EL PUENTE DE APEX MEDIDO (fase 5 de docs/general-apex.md).

    .venv/bin/python Motor/medir_puente_apex.py <banco/casos> <salida de puente_banco> 012 013 ...

`Geometria/examples/puente_banco.rs` arma un puente 14-15-16 (o 24-25-26) con los dos pilares de un mismo paciente y
lo fusiona con `fuse_bridge_watertight`. Acá se mide lo que importa para fabricarlo y cementarlo, sin creerle a lo
declarado:
  estanco          trimesh, independiente de la auditoría CAM de Apex
  área del conector `puente.area_conector`: la sección MÁS ANGOSTA perpendicular al eje del conector, ±1,5 mm
                   alrededor de su centro, contra la declarada
  cemento          por pilar, como `medir_solido`: puntos del muñón adentro del margen, por encima de 1,5 mm, a la
                   superficie del puente; adentro del material es penetración (no asienta). Lo mismo sobre el pilar
                   suelto, antes de fusionar: la fusión no tiene que tocar el intradós
  antagonista      penetración del puente entero (`contactos.medir`)
"""
import json
import sys
from pathlib import Path

import numpy as np
from distancia import mas_cercano
import trimesh

sys.path.insert(0, str(Path(__file__).parent))
from contactos import medir, numero_de_giro  # noqa: E402
from puente import antagonista_por_conector, area_conector  # noqa: E402


def cemento(malla: trimesh.Trimesh, arcada: np.ndarray, margen: np.ndarray, eje: np.ndarray) -> dict:
    c0 = margen.mean(0)
    x = np.cross(eje, [1.0, 0, 0]) if abs(eje[0]) < 0.9 else np.cross(eje, [0, 1.0, 0])
    x /= np.linalg.norm(x)
    R = np.vstack([x, np.cross(eje, x), eje])
    Al, Ml = (arcada - c0) @ R.T, (margen - c0) @ R.T
    th_m = np.arctan2(Ml[:, 1], Ml[:, 0]); o = np.argsort(th_m)
    th = np.arctan2(Al[:, 1], Al[:, 0])
    r_m = np.interp(th, th_m[o], np.hypot(Ml[o, 0], Ml[o, 1]), period=2 * np.pi)
    z_m = np.interp(th, th_m[o], Ml[o, 2], period=2 * np.pi)
    sel = (np.hypot(Al[:, 0], Al[:, 1]) < r_m - 0.1) & (Al[:, 2] - z_m > 1.5)
    mu = arcada[sel][:: max(1, int(sel.sum()) // 3000)]
    if not len(mu):
        return {"puntos": 0}
    d = mas_cercano(malla, mu)[1]
    # el número de giro y no `contains`: los rayos sin embree se comen la memoria (021 llegó a 9 GB)
    adentro = numero_de_giro(mu, malla.vertices, malla.faces) > 0.5 if malla.is_watertight else np.zeros(len(mu), bool)
    real = np.where(adentro, -d, d)
    return {"mediana_mm": float(np.median(real)), "p10_mm": float(np.percentile(real, 10)),
            "penetracion_pct": float(100 * adentro.mean()), "puntos": int(len(mu))}


def main() -> int:
    casos, sal = Path(sys.argv[1]), Path(sys.argv[2])
    filas = {}
    for pac in sys.argv[3:]:
        r = json.load(open(sal / f"puente_{pac}.json"))
        for clave, p in r.items():
            if "error" in p:
                filas[f"{pac} {clave}"] = {"error": p["error"]}
                continue
            a, _, b = clave.split("-")
            eje = np.asarray(p["eje_comun"], float)
            m = trimesh.load(sal / p["stl"], process=True)
            f = {"estanco_trimesh": bool(m.is_watertight), "estanco_apex": p["cam"]["estanco"],
                 "volumen_mm3": float(m.volume) if m.is_watertight else None, "hueco_mm": p["hueco_mm"],
                 "angulo_entre_ejes": p["angulo_entre_ejes_grados"]}
            for c in p["conectores"]:
                f[f"conector_{c['par'][0]}_{c['par'][1]}"] = {
                    "declarada_mm2": c["area_declarada_mm2"],
                    **area_conector(m, np.asarray(c["centro"], float), np.asarray(c["eje"], float))}
            for fdi in (a, b):
                d = casos / f"{pac}_{fdi}"
                v = json.load(open(d / "verdad.json"))
                arc = trimesh.load(d / "arcada_preparada.stl", process=True).vertices
                mg = np.asarray(v["margen_mm"], float)
                suelto = trimesh.load(sal / f"{pac}_{fdi}_pilar.stl", process=True)
                f[f"cemento_{fdi}"] = {"fusionado": cemento(m, arc, mg, eje), "suelto": cemento(suelto, arc, mg, eje)}
            ant = trimesh.load(casos / f"{pac}_{a}" / "antagonista.stl", process=True)
            try:
                ca = medir(m.vertices, m.faces, ant.vertices, ant.faces)
                f["antagonista_penetracion_mm"] = float(ca.penetracion_max_mm)
                f["antagonista_por_conector_mm"] = antagonista_por_conector(m.vertices, ca.distancias_mm, p["conectores"])
                f["bajar_mm"] = p.get("bajar_mm", [0.0, 0.0])
            except ValueError as e:
                f["antagonista_penetracion_mm"] = str(e)[:120]
            filas[f"{pac} {clave}"] = f
            print(pac, clave, json.dumps(f, ensure_ascii=False), flush=True)
    json.dump(filas, open(sal / "puente_medido.json", "w"), indent=1, ensure_ascii=False)
    return 0


if __name__ == "__main__":
    sys.exit(main())
