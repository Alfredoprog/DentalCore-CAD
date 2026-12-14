# Seguridad

## Reportar una vulnerabilidad

**No abras un *issue* público.** Usá el reporte privado de GitHub: pestaña **Security → Report a vulnerability** de
este repositorio. Respondemos dentro de los 7 días.

Contanos qué encontraste, cómo reproducirlo y qué impacto puede tener.

## Qué cuenta como vulnerabilidad

- Un archivo (STL, PLY, caso) que al abrirse ejecute código o lea archivos fuera de lo esperado.
- Que el Motor acepte pedidos de otro proceso u origen que no sea la propia app.
- Fugas de datos del caso (escaneos, nombres) fuera del equipo del usuario.

## Errores clínicos

Un error que haga que el CAD **apruebe una pieza que no se puede fabricar o colocar** (espesor por debajo del mínimo
declarado, una malla con agujeros que se exporta igual) es tan grave como una vulnerabilidad. Reportalo también por el
canal privado y lo tratamos con la misma prioridad.

## Cadena de suministro

Cómo se protege lo que entra desde npm, PyPI y crates.io, el entorno de desarrollo aislado y la configuración de la
cuenta: [docs/general-seguridad.md](docs/general-seguridad.md).
