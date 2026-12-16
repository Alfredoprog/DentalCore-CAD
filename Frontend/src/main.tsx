import React from 'react';
import { createRoot } from 'react-dom/client';
import '@fontsource/manrope/400.css';
import '@fontsource/manrope/700.css';
import '@fontsource/manrope/800.css';
import 'material-symbols/outlined.css';
import './index.css';
import { PantallaCAD } from './features/diseno/PantallaCAD';
import { PantallaBibliotecaApex } from './features/biblioteca/PantallaBibliotecaApex';
import { PantallaMargenApex } from './features/margen/PantallaMargenApex';
import { PruebaSolido } from './features/solido/PruebaSolido';
import { PruebaPuente } from './features/puente/PruebaPuente';
import { PruebaCarilla } from './features/solido/PruebaCarilla';
import { PantallaPlan } from './features/plan/PantallaPlan';
import { PantallaFerula } from './features/ferula/PantallaFerula';
import { PantallaDisco } from './features/disco/PantallaDisco';
import { PantallaBarra } from './features/barra/PantallaBarra';
import { PantallaEncerado } from './features/encerado/PantallaEncerado';
import { PantallaProtesis } from './features/protesis/PantallaProtesis';
import { PantallaEsqueletico } from './features/esqueletico/PantallaEsqueletico';
import { PantallaCubeta } from './features/cubeta/PantallaCubeta';
import { PantallaLlave } from './features/llave/PantallaLlave';
import { usePantalla } from './features/navegacion/pantallas';
import { PantallaManual } from './features/manual/PantallaManual';
import { Buscador } from './features/navegacion/Buscador';
import { PasateADentalCore } from './features/comunidad/PasateADentalCore';
import { VersionNueva } from './features/comunidad/VersionNueva';
// importarla arranca la escucha del chat (features/chat/chat.ts) aunque la pantalla no esté abierta
import { PantallaChat } from './features/chat/PantallaChat';

// `?pantalla=…` elige la pantalla; dentro de la app se cambia con `irA` (features/navegacion), sin recargar.
const Raiz = () => {
    const p = usePantalla();
    return p === 'biblioteca' ? <PantallaBibliotecaApex /> : p === 'margen' ? <PantallaMargenApex />
        : p === 'prueba-solido' ? <PruebaSolido /> : p === 'prueba-puente' ? <PruebaPuente /> : p === 'prueba-carilla' ? <PruebaCarilla /> : p === 'plan' ? <PantallaPlan /> : p === 'ferula' ? <PantallaFerula /> : p === 'barra' ? <PantallaBarra /> : p === 'disco' ? <PantallaDisco /> : p === 'encerado' ? <PantallaEncerado /> : p === 'protesis' ? <PantallaProtesis /> : p === 'esqueletico' ? <PantallaEsqueletico /> : p === 'cubeta' ? <PantallaCubeta /> : p === 'llave' ? <PantallaLlave /> : p === 'manual' ? <PantallaManual /> : p === 'chat' ? <PantallaChat /> : <PantallaCAD />;
};

createRoot(document.getElementById('root')!).render(
    <React.StrictMode>
        {/* `?pantalla=biblioteca`: la biblioteca de Apex generada en WebAssembly (fase 0 de docs/general-apex.md). */}
        {/* `?pantalla=margen`: el margen con el código de Apex, medido contra el banco (fase 1). */}
        <Raiz />
        <Buscador />
        <PasateADentalCore />
        <VersionNueva />
    </React.StrictMode>,
);
