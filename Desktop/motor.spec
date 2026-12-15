# PyInstaller: el Motor congelado para la app de escritorio (carpeta, no un solo archivo: arranca en un segundo en vez
# de descomprimirse en cada inicio). Se corre desde la raíz del repo:
#
#   .venv/bin/pyinstaller Desktop/motor.spec --noconfirm --distpath Desktop/motor-dist --workpath Desktop/motor-build
#
# Sale `Desktop/motor-dist/motor/` con `motor` (o `motor.exe`), que Tauri empaqueta como recurso.
import glob
import os
from PyInstaller.utils.hooks import collect_all, collect_submodules

RAIZ = os.path.abspath(os.path.join(SPECPATH, '..'))
MOTOR = os.path.join(RAIZ, 'Motor')

# Todos los módulos del Motor: servidor.py los importa adentro de cada operación (y uno con __import__).
propios = [os.path.splitext(os.path.basename(f))[0] for f in glob.glob(os.path.join(MOTOR, '*.py'))]
propios = [m for m in propios if m != 'servidor' and 'modal' not in m]  # las de Modal son herramientas internas

# Las fuentes también van como datos: `caso.procedencia` guarda el sha256 del archivo de cada módulo.
datos = [(os.path.join(MOTOR, m + '.py'), '.') for m in propios + ['servidor']]
# la tabla de operaciones, para la operación `ayuda` (lo que lee el conector del chat)
datos.append((os.path.join(RAIZ, 'docs', 'general-protocolo.md'), '.'))
binarios = []
ocultos = list(propios)
for paquete in ('trimesh', 'skimage', 'potpourri3d', 'DracoPy', 'fast_simplification', 'rtree', 'manifold3d'):
    d, b, h = collect_all(paquete)
    datos += d
    binarios += b
    ocultos += h
ocultos += collect_submodules('scipy.spatial') + ['matplotlib.path']
# el núcleo Rust para el punto más cercano (`Motor/distancia.py`, `Geometria/src/ffi.rs`): si se compiló antes
# (`cargo build --release --lib` en Geometria), va al lado del Motor; si no, el Motor usa su camino en Python
for nombre in ('libdentalcore_cad_geometria.dylib', 'libdentalcore_cad_geometria.so', 'dentalcore_cad_geometria.dll'):
    lib = os.path.join(RAIZ, 'Geometria', 'target', 'release', nombre)
    if os.path.exists(lib):
        binarios.append((lib, '.'))

a = Analysis(
    [os.path.join(MOTOR, 'servidor.py')],
    pathex=[MOTOR],
    binaries=binarios,
    datas=datos,
    hiddenimports=ocultos,
    # el .venv ve los paquetes del sistema (--system-site-packages): sin esto se cuelan torch, sympy y compañía (1 GB)
    excludes=['tkinter', 'IPython', 'jupyter', 'pytest', 'modal', 'sklearn', 'pandas', 'PyQt5', 'PySide6',
              'torch', 'torchvision', 'sympy', 'tensorflow', 'jax', 'cv2', 'numba', 'llvmlite', 'onnxruntime',
              'transformers', 'open3d', 'pyvista', 'vtk', 'dask', 'numexpr', 'h5py', 'tables', 'zmq', 'tornado',
              'SimpleITK', 'jedi', 'pygments', 'docutils', 'sphinx', 'notebook', 'nbformat', 'requests', 'urllib3', 'boto3',
              'matplotlib.backends.backend_qtagg', 'matplotlib.backends.backend_tkagg'],
    noarchive=False,
)
pyz = PYZ(a.pure)
exe = EXE(pyz, a.scripts, [], exclude_binaries=True, name='motor', console=True, strip=False, upx=False)
coll = COLLECT(exe, a.binaries, a.datas, strip=False, upx=False, name='motor')
