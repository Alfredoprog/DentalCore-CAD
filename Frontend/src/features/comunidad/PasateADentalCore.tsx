import React, { useEffect, useState } from 'react';
import { usePantalla } from '../navegacion/pantallas';

/**
 * «Pasate a DentalCore»: el CAD es gratis y de código abierto; DentalCore es el sistema del consultorio. Este aviso
 * lleva al sitio. Se cierra por una semana: un cartel que no se puede sacar en una herramienta de trabajo se odia, y
 * uno que no vuelve nunca no sirve. Va sobre la vista 3D, nunca sobre los controles ni las medidas: en el diseño a la
 * izquierda (arriba de las medidas de abajo); en las otras pantallas la columna de la izquierda es de controles y va a
 * la derecha.
 *
 * 18/12: con un caso abierto en la pantalla de diseño el lienzo es la ventana entera, y la tarjeta tapaba el modelo.
 * Ahí se va y queda `EnlaceDentalCore`, una pastilla en la barra de arriba. La pantalla avisa con `avisarCasoAbierto`.
 */
// La marca `utm_*` dice en las estadísticas del sitio cuántos llegaron desde el CAD. En la app de escritorio el enlace lo
// abre el navegador del sistema (`Desktop/src-tauri/src/main.rs`, `on_new_window`).
const SITIO = 'https://dentalcore.app/?utm_source=dentalcore-cad&utm_medium=app&utm_campaign=pasate';
const CLAVE = 'dentalcore-pasate-oculto-hasta';
const SEMANA_MS = 7 * 24 * 60 * 60 * 1000;

const EVENTO_CASO = 'dentalcore-cad:caso-abierto';
let casoAbierto = false;
/** La pantalla de diseño dice si hay un caso abierto: con uno, la tarjeta deja el lienzo libre. */
export const avisarCasoAbierto = (abierto: boolean) => {
    if (abierto === casoAbierto) return;
    casoAbierto = abierto;
    window.dispatchEvent(new Event(EVENTO_CASO));
};

/** El enlace chico, para la barra de arriba mientras se diseña. */
export const EnlaceDentalCore: React.FC = () => (
    <a id="enlace-dentalcore" href={SITIO} target="_blank" rel="noreferrer"
       title="¿Querés hacer odontología digital de calidad? Pasate a DentalCore: la ficha clínica, las imágenes y la agenda de tu consultorio en un solo lugar."
       className="relative shrink-0 whitespace-nowrap flex items-center gap-1.5 pl-2.5 pr-2 h-[30px] rounded-full text-[12px] font-bold bg-white text-[#0d3d9e] hover:bg-sky-50">
        <span><span className="hidden xl:inline">Pasate a </span>DentalCore</span>
        <span className="material-symbols-outlined text-[15px]">open_in_new</span>
    </a>
);

const oculto = () => {
    try { return Date.now() < Number(localStorage.getItem(CLAVE) ?? 0); } catch { return false; }
};

export const PasateADentalCore: React.FC = () => {
    const pantalla = usePantalla();
    const [visible, setVisible] = useState(() => !oculto());
    const [hayCaso, setHayCaso] = useState(casoAbierto);
    useEffect(() => {
        const ver = () => setHayCaso(casoAbierto);
        window.addEventListener(EVENTO_CASO, ver);
        return () => window.removeEventListener(EVENTO_CASO, ver);
    }, []);
    if (!visible || (!pantalla && hayCaso)) return null;

    const cerrar = () => {
        try { localStorage.setItem(CLAVE, String(Date.now() + SEMANA_MS)); } catch { /* sin almacenamiento: se cierra por esta vez */ }
        setVisible(false);
    };

    return (
        <aside id="pasate-a-dentalcore" aria-label="DentalCore"
               className={`entra fixed ${pantalla ? 'right-5 bottom-5' : 'left-[84px] bottom-[104px]'} z-[45] w-[330px] rounded-[18px] p-4 pr-3 text-white overflow-hidden`}
               style={{ background: 'linear-gradient(135deg, #0a2b74 0%, #0d3d9e 55%, #1d5fd6 100%)', boxShadow: '0 18px 40px -14px rgb(13 61 158 / 0.7)' }}>
            <div className="pointer-events-none absolute -top-14 -right-10 w-48 h-32 rounded-full bg-sky-300/30 blur-3xl" />
            <div className="relative flex items-start gap-2">
                <img src="/marca/logo-blanco.svg" alt="DentalCore" className="h-[17px] w-auto mt-0.5 select-none" draggable={false} />
                <div className="flex-1" />
                <button onClick={cerrar} title="Ocultar por una semana"
                        className="grid place-items-center w-6 h-6 -mt-1 rounded-full text-white/60 hover:text-white hover:bg-white/15">
                    <span className="material-symbols-outlined text-[16px]">close</span>
                </button>
            </div>
            <p className="relative mt-2.5 text-[15px] font-extrabold leading-snug tracking-tight">
                ¿Querés hacer odontología digital de calidad?
            </p>
            <p className="relative mt-1 text-[12.5px] leading-snug text-white/80">
                Pasate a DentalCore: la ficha clínica, las imágenes y la agenda de tu consultorio en un solo lugar.
            </p>
            <a href={SITIO} target="_blank" rel="noreferrer"
               className="relative mt-3 inline-flex items-center gap-1.5 pl-3.5 pr-3 h-[32px] rounded-full bg-white text-[#0d3d9e] text-[12.5px] font-extrabold hover:bg-sky-50">
                Conocer DentalCore
                <span className="material-symbols-outlined text-[16px]">open_in_new</span>
            </a>
        </aside>
    );
};
