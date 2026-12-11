"""Correr la suite de Python en Modal, cuando la máquina local no tiene memoria.

POR QUÉ EXISTE. La cadena de la corona a 0,05 mm ―la resolución de producción― pide ~1,3 GB
de pico. Con la laptop cargada, el sistema mata el proceso (código 137) y el resultado es
indistinguible de una prueba que falla. Acá se corre con memoria de sobra.

SIN GPU, A PROPÓSITO. El CAD de coronas no tiene un solo modelo entrenado: es numpy, scipy y
trimesh. En el pipeline de CBCT la placa era el 52% del costo por segundo; acá ese 52% no
existe. Por eso esto sale centavos y no dólares.

    modal run ml/pruebas_modal.py
"""
import modal

#: Tarifas de modal.com/pricing, verificadas el 28/08/2026. Mismas que en `toothseg_modal.py`.
USD_CORE_SEG = 0.0000131
USD_GIB_SEG = 0.00000222

CORES = 8
GIB = 16

imagen = (
    modal.Image.debian_slim(python_version="3.12")
    .pip_install(
        "numpy", "scipy", "scikit-image", "trimesh", "DracoPy",
        "fast-simplification", "potpourri3d", "shapely", "networkx", "rtree",
    )
    .add_local_dir("ml", "/repo/ml")
    .add_local_dir("pruebas", "/repo/pruebas")
    .add_local_dir("playground/public/coronas", "/repo/playground/public/coronas")
)

app = modal.App("dentalcore-pruebas")


@app.function(image=imagen, cpu=CORES, memory=GIB * 1024, timeout=1800,
              # A resolución de producción, que es lo que local no se puede correr.
              secrets=[modal.Secret.from_dict({"PASO_PRUEBA": "0.05"})])
def correr(solo: str = ""):
    import glob
    import os
    import subprocess
    import time

    os.chdir("/repo")
    res = []
    t_ini = time.time()
    for f in sorted(glob.glob("pruebas/*.py")):
        n = os.path.basename(f)[:-3]
        if n == "render":                      # es un CLI que pide argumentos
            continue
        if solo and solo not in n:
            continue
        t0 = time.time()
        p = subprocess.run(["python", f], capture_output=True, text=True)
        res.append({"prueba": n, "codigo": p.returncode, "seg": round(time.time() - t0, 1),
                    "salida": (p.stdout + p.stderr)[-2500:]})
    return {"resultados": res, "seg_total": round(time.time() - t_ini, 1)}


@app.local_entrypoint()
def main():
    r = correr.remote("")
    seg = r["seg_total"]
    ok = [x for x in r["resultados"] if x["codigo"] == 0]
    mal = [x for x in r["resultados"] if x["codigo"] != 0]

    print(f"\n{'prueba':<26}{'seg':>7}  estado")
    print("-" * 46)
    for x in sorted(r["resultados"], key=lambda y: -y["seg"]):
        print(f"{x['prueba']:<26}{x['seg']:>7}  {'ok' if x['codigo'] == 0 else 'FALLA ' + str(x['codigo'])}")

    for x in mal:
        print(f"\n───── {x['prueba']} ─────\n{x['salida']}")

    usd = seg * (CORES * USD_CORE_SEG + GIB * USD_GIB_SEG)
    print(f"\n{len(ok)} pasan, {len(mal)} fallan")
    print(f"{seg:.0f} s de cómputo · {CORES} cores · {GIB} GiB")
    print(f"COSTO: US$ {usd:.4f}   (sin contar el armado de la imagen)")
