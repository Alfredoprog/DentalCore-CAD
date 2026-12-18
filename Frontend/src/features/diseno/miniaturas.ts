import * as THREE from 'three';
import { DRACOLoader } from 'three/examples/jsm/loaders/DRACOLoader.js';

/**
 * LAS MINIATURAS DE LA BIBLIOTECA: la corona de verdad, dibujada chica, para elegir la forma mirándola.
 *
 * Las formas se llaman «Forma 1…9» y «Natural»: el nombre no dice nada, el dibujo sí. Se dibuja el archivo de la
 * biblioteca (el mismo que coloca el Motor), no un ícono genérico: si la forma 3 tiene los ángulos más cuadrados, se ve.
 *
 * Un solo renderer fuera de pantalla para todas (los navegadores limitan los contextos WebGL a ~16) y un caché por
 * archivo y vista: cambiar de pieza y volver no vuelve a dibujar.
 *
 * LA VISTA, por grupo: el anterior desde vestibular (lo que distingue una forma es el contorno), el posterior desde
 * oclusal (las cúspides). El marco de la biblioteca: +Z oclusal, +X mesial, vestibular +Y en los cuadrantes 1 y 3 y −Y
 * en 2 y 4 (`coronas.json`, «marco»). Los superiores se dibujan con el borde incisal abajo, como en la boca.
 */

const LADO = 96;
let render: THREE.WebGLRenderer | null = null;
let cargador: DRACOLoader | null = null;
const cache = new Map<string, Promise<string | null>>();
// de a una: el renderer es uno solo
let cola: Promise<unknown> = Promise.resolve();

const preparar = () => {
    if (render) return;
    render = new THREE.WebGLRenderer({ antialias: true, alpha: true, preserveDrawingBuffer: true });
    render.setPixelRatio(2);
    render.setSize(LADO, LADO, false);
    cargador = new DRACOLoader();
    cargador.setDecoderPath('/draco/');
};

/** La URL de la corona `fdi` en la carpeta de una forma (`.` = la forma por defecto). */
export const urlCorona = (carpeta: string, fdi: number) =>
    `/coronas/${carpeta === '.' || !carpeta ? '' : `${carpeta.replace(/^\.\//, '')}/`}corona_${fdi}.drc`;

const dibujar = async (url: string, fdi: number): Promise<string | null> => {
    preparar();
    const geo = await new Promise<THREE.BufferGeometry | null>((ok) => cargador!.load(url, ok, undefined, () => ok(null)));
    if (!geo) return null;
    geo.computeVertexNormals();
    geo.computeBoundingSphere();
    const esfera = geo.boundingSphere!;

    const escena = new THREE.Scene();
    escena.add(new THREE.HemisphereLight(0xffffff, 0x8a9bbd, 1.5));
    const malla = new THREE.Mesh(geo, new THREE.MeshStandardMaterial({ color: 0xf3ead8, roughness: 0.55, metalness: 0 }));
    escena.add(malla);

    const r = esfera.radius;
    const cam = new THREE.OrthographicCamera(-r, r, r, -r, 0.01, 10 * r);
    const cuadrante = Math.floor(fdi / 10);
    const vest = new THREE.Vector3(0, cuadrante === 1 || cuadrante === 3 ? 1 : -1, 0);
    const posterior = fdi % 10 >= 4;
    const superior = cuadrante === 1 || cuadrante === 2;
    const desde = posterior ? new THREE.Vector3(0, 0, 1) : vest;
    cam.position.copy(esfera.center).addScaledVector(desde, 4 * r);
    // posterior: vestibular arriba en la imagen; anterior: oclusal arriba en los inferiores y abajo en los superiores
    cam.up.copy(posterior ? vest : new THREE.Vector3(0, 0, superior ? -1 : 1));
    cam.lookAt(esfera.center);
    const luz = new THREE.DirectionalLight(0xffffff, 1.6);
    luz.position.copy(cam.position).add(new THREE.Vector3(r, r, 2 * r));
    escena.add(luz);

    render!.render(escena, cam);
    const datos = render!.domElement.toDataURL('image/png');
    geo.dispose();
    (malla.material as THREE.Material).dispose();
    return datos;
};

/** La imagen (data URL) de la corona, o null si esa forma no trae esa pieza. */
export const miniatura = (carpeta: string, fdi: number): Promise<string | null> => {
    const url = urlCorona(carpeta, fdi);
    let p = cache.get(url);
    if (!p) {
        p = cola.then(() => dibujar(url, fdi)).catch(() => null);
        cola = p;
        cache.set(url, p);
    }
    return p;
};
