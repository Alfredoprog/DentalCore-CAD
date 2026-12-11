/** Copiado de beta: mismos tokens semánticos, para que el aspecto sea el real. */
export default {
    darkMode: 'class',
    content: ['./index.html', './src/**/*.{ts,tsx}'],
    theme: {
        extend: {
            colors: {
                primary: '#0d3d9e', 'primary-dark': '#0a3180',
                app: 'rgb(var(--app) / <alpha-value>)',
                surface: 'rgb(var(--surface) / <alpha-value>)',
                'surface-muted': 'rgb(var(--surface-muted) / <alpha-value>)',
                line: 'rgb(var(--line) / <alpha-value>)',
                'line-soft': 'rgb(var(--line-soft) / <alpha-value>)',
                body: 'rgb(var(--text) / <alpha-value>)',
                muted: 'rgb(var(--text-muted) / <alpha-value>)',
                faint: 'rgb(var(--text-faint) / <alpha-value>)',
                // Acento propio del estudio 3D: el planificador es una herramienta a pantalla
                // completa con su propia identidad. Va por variable para
                // que `.estudio` lo cambie sin tocar el resto de la app.
                acento: 'rgb(var(--acento) / <alpha-value>)',
                // ═══ LOS TRES COLORES DE ESTADO, POR VARIABLE ═══
                // Estaban escritos a mano como `amber-400`, `emerald-400` y `rose-400` en 17
                // archivos. Esos tonos se eligieron mirando el tema OSCURO y en claro se
                // caen: medido en pantalla, `amber-400` sobre la superficie clara daba 1,44:1
                // de contraste, cuando el mínimo legible es 4,5:1. Las insignias de «sin
                // revisar» directamente no se leían.
                // Ahora cada uno es una variable y cada tema pone su tono: fuerte en claro,
                // luminoso en oscuro. Es el mismo mecanismo de `--acento`, que ya tenía este
                // problema exacto.
                ok: 'rgb(var(--ok) / <alpha-value>)',
                aviso: 'rgb(var(--aviso) / <alpha-value>)',
                riesgo: 'rgb(var(--riesgo) / <alpha-value>)',
                tratado: 'rgb(var(--tratado) / <alpha-value>)',
            },
            borderColor: { DEFAULT: 'rgb(var(--line) / <alpha-value>)' },
            textColor: { primary: 'rgb(var(--text-primary) / <alpha-value>)' },
            fontFamily: { sans: ['Manrope', 'system-ui', 'sans-serif'] },
            gridTemplateColumns: { 16: 'repeat(16, minmax(0, 1fr))' },
        },
    },
};
