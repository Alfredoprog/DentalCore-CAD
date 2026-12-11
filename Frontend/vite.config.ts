import { defineConfig } from 'vite';
import react from '@vitejs/plugin-react';
import { motor } from './vite/motor';

// Puerto 5281 y no 5280: el playground de dentalcore-dx usa el 5280 y los dos se abren a la
// vez cuando uno compara una pantalla con la otra.
//
// SIN `host: true`, a propósito: `/motor` abre archivos por ruta absoluta y corre geometría.
// Sacarlo de localhost sería dar un lector de archivos arbitrario a cualquiera en el mismo
// wifi, y no compra nada — el CAD es de escritorio.
export default defineConfig({
    plugins: [react(), motor(new URL('..', import.meta.url).pathname)],
    server: { port: 5281 },
});
