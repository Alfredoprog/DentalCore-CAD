"""Diagnóstico puntual en Modal: por qué la corona AHUECADA a 0,05 mm sale NO IMPRIMIBLE.

La maciza de la misma corrida sí lo es, y a 0,16 mm las dos lo son. Local no se puede mirar:
la cadena pide ~1,3 GB y el sistema mata el proceso.

    modal run --detach ml/diagnostico_modal.py
"""
import modal

CORES, GIB = 8, 16
imagen = (
    modal.Image.debian_slim(python_version="3.12")
    .pip_install("numpy", "scipy", "scikit-image", "trimesh", "DracoPy",
                 "fast-simplification", "potpourri3d", "shapely", "networkx", "rtree")
    .add_local_dir("ml", "/repo/ml")
    .add_local_dir("playground/public/coronas", "/repo/playground/public/coronas")
)
app = modal.App("dentalcore-diag")


@app.function(image=imagen, cpu=CORES, memory=GIB * 1024, timeout=420)
def diag():
    import os, sys, time
    os.chdir("/repo"); sys.path.insert(0, "/repo/ml")
    import numpy as np, DracoPy, trimesh
    from ahuecar_corona import Material, ahuecar
    from solido_corona import voxelizar, recortar_por_margen, a_malla
    from suavizar_malla import taubin
    from simplificar_malla import simplificar_hasta_tolerancia
    from validar_malla import validar
    from scipy import ndimage

    d = DracoPy.decode(open("playground/public/coronas/corona_16.drc", "rb").read())
    V0, F0 = np.asarray(d.points, float), np.asarray(d.faces, np.int32)
    z0, z1 = V0[:, 2].min(), V0[:, 2].max(); zm = z0 + 0.18 * (z1 - z0)
    t = np.linspace(0, 2 * np.pi, 200, endpoint=False)
    rad = np.hypot(V0[:, 0], V0[:, 1]).max() * 1.25
    M = np.column_stack([rad * np.cos(t), rad * np.sin(t), zm + 0.5 * np.sin(2 * t)])
    B = Material("b", 0.08, 0.60, "banco")
    cen = V0.mean(0); R = np.linalg.norm(V0 - cen, axis=1).mean() * 0.62

    # MÍNIMO A PROPÓSITO. La primera versión encadenaba suavizado y CUATRO simplificaciones
    # sobre una malla de 400.000 caras ―cada una con búsqueda binaria de 7 pasos― y se pasó
    # del timeout de 30 minutos sin devolver nada: US$0,25 tirados. Acá se para en marching
    # cubes, que es donde más probablemente se origina el defecto.
    out = []
    paso = 0.05
    s = voxelizar(V0, F0, paso=paso)
    gx, gy, gz = [s.origen[k] + np.arange(s.grilla.shape[k]) * paso + paso / 2
                  for k in range(3)]
    mun = ((gx - cen[0])[:, None, None] ** 2 + (gy - cen[1])[None, :, None] ** 2
           + (gz - cen[2])[None, None, :] ** 2) <= R ** 2
    base = recortar_por_margen(s, M)
    for etq, prep in (("maciza", None), ("ahuecada", mun)):
        t0 = time.time()
        sol = base if prep is None else ahuecar(base, prep, B)
        _, npz = ndimage.label(sol.grilla)
        # ¿la máscara tiene cavidades internas? Un sólido con una burbuja adentro da una
        # superficie con DOS componentes y ninguna es un error de topología: son dos.
        _, nhuecos = ndimage.label(~sol.grilla)
        V, F = a_malla(sol)
        i = validar(V, F, medir_espesor=False)
        out.append({"caso": etq, "paso": paso, "seg": round(time.time() - t0, 1),
                    "voxeles": int(sol.grilla.sum()), "piezas_voxel": int(npz),
                    "regiones_de_fondo": int(nhuecos),
                    "caras": int(len(F)), "borde": i.aristas_borde,
                    "nomani": i.aristas_no_manifold, "comp": i.componentes,
                    "degen": i.caras_degeneradas, "vol_mm3": round(i.volumen_mm3, 1)})
    return out


@app.local_entrypoint()
def main():
    import json
    for f in diag.remote():
        print(f"\n═══ {f['caso']} a {f['paso']} mm ({f['seg']}s)")
        print(f"    vóxeles {f['voxeles']:,} en {f['piezas_voxel']} pieza(s) · "
              f"{f['regiones_de_fondo']} regiones de fondo")
        print(f"    malla: {f['caras']:,} caras · borde={f['borde']} · "
              f"no-manifold={f['nomani']} · componentes={f['comp']} · "
              f"degeneradas={f['degen']} · vol {f['vol_mm3']} mm³")
