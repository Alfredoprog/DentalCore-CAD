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

// Hoy el CAD ES la pantalla de diseño: no hay lista de casos ni navegación todavía. Cuando la
// haya, esto pasa a ser el router y `PantallaCAD` deja de montarse sola.
createRoot(document.getElementById('root')!).render(
    <React.StrictMode>
        {/* `?pantalla=biblioteca`: la biblioteca de Apex generada en WebAssembly (fase 0 de docs/general-apex.md). */}
        {/* `?pantalla=margen`: el margen con el código de Apex, medido contra el banco (fase 1). */}
        {(() => {
            const p = new URLSearchParams(location.search).get('pantalla');
            return p === 'biblioteca' ? <PantallaBibliotecaApex /> : p === 'margen' ? <PantallaMargenApex />
                : p === 'prueba-solido' ? <PruebaSolido /> : p === 'prueba-puente' ? <PruebaPuente /> : p === 'prueba-carilla' ? <PruebaCarilla /> : p === 'plan' ? <PantallaPlan /> : p === 'ferula' ? <PantallaFerula /> : p === 'barra' ? <PantallaBarra /> : p === 'disco' ? <PantallaDisco /> : p === 'encerado' ? <PantallaEncerado /> : <PantallaCAD />;
        })()}
    </React.StrictMode>,
);
