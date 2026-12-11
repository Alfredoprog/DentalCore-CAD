# Cómo contribuir a DentalCore CAD

Gracias por querer sumar. Este proyecto existe para que el diseño digital odontológico sea libre, y se construye entre
odontólogos, técnicos dentales y desarrolladores. Hay lugar para los tres.

## Sin programar

- **Reportar un error:** abrí un *issue* con la plantilla «Reportar un error». Contá qué hiciste, qué esperabas y qué
  pasó. Si podés, sumá una captura. **Nunca subas escaneos, fotos ni datos de pacientes reales**: si hace falta un
  caso para reproducir el error, te pedimos uno anonimizado por privado.
- **Pedir una funcionalidad:** plantilla «Pedir una funcionalidad». Explicá el problema clínico o de laboratorio antes
  que la solución: «el conector queda chico en puentes de molares» sirve más que «agregar un botón».
- **Aportar una fuente:** cada valor clínico del CAD (espesores, cemento, holguras) se apoya en una publicación. Si
  conocés una mejor o más reciente, plantilla «Aportar una fuente clínica».
- **Votar prioridades:** reaccioná con 👍 a los *issues* que te importan. La hoja de ruta ([ROADMAP.md](ROADMAP.md))
  se ordena con esos votos.

## Programando

### Antes de empezar

1. Mirá [ROADMAP.md](ROADMAP.md) y los *issues* con la etiqueta `buen-primer-issue`.
2. Si el cambio es grande, abrí primero un *issue* para charlarlo. Ahorra trabajo a todos.
3. Leé [docs/general-arquitectura.md](docs/general-arquitectura.md) y el doc del área que vas a tocar.

### Las reglas que no se negocian

Este Motor decide si una pieza se cementa en la boca de alguien. Por eso:

- **Ningún valor clínico sin fuente.** Toda cota que viene de un tercero (espesor mínimo por material, espaciador de
  cemento, diámetro de fresa, holgura) lleva su `fuente`. Sin ella, el módulo se niega a trabajar. No hay valores por
  defecto.
- **Cada algoritmo se prueba contra una forma de valor conocido** (esfera, cono, plano) y después contra datos
  reales. Sobre un diente todo se ve bien; sobre una esfera de radio conocido el error salta en el primer número.
- **Toda afirmación lleva su contraprueba.** «Deja la holgura declarada» no vale si no hay una prueba que demuestre
  que con holgura cero NO la deja.
- **El Motor emite, la interfaz no decide.** Los módulos devuelven `aprueba`, `avisos` y los números medidos; la
  pantalla los muestra sin reinterpretarlos.

### Estilo

- Código y comentarios en español, con nombres claros. Los comentarios explican el **porqué**, no narran el código.
- Preferí modificar código existente antes que crear archivos nuevos. Nada de abstracciones antes de que haya tres
  usos reales.
- Front: organizado por funcionalidad (`Frontend/src/features/<area>/`), no por tipo de archivo.

### Antes de abrir el *pull request*

```bash
./Motor/pruebas/todas.sh          # tiene que terminar en «N pasan, 0 fallan»
cd Frontend && npm run build      # tsc --noEmit + vite build: sin errores de tipos
```

En la descripción del PR contá qué cambia, por qué, y cómo lo probaste. Si cambia una medida clínica, citá la fuente.

### Licencia de lo que aportes

Al contribuir aceptás que tu aporte se publique bajo la licencia del proyecto, [AGPL-3.0](LICENSE). Firmá tus commits
con `git commit -s` (Developer Certificate of Origin, <https://developercertificate.org/>): con eso declarás que el
código es tuyo o que tenés derecho a aportarlo.

**No aceptamos** código, bibliotecas de dientes ni parámetros copiados de programas comerciales, ni modelos
entrenados con datos cuya licencia no permita el uso libre.

## Código de conducta

Toda participación se rige por el [Código de conducta](CODE_OF_CONDUCT.md).
