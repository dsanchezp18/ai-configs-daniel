---
name: quantificador-repo-standard
description: Ajustar el repositorio de un artículo de El Quantificador al estándar de la plantilla plantilla-articulo-quantificador. Revisa el repositorio, propone un plan de cambios (carpetas, nombres de scripts, MASTER.R, ficha, fuentes, licencias y README) y aplica solo lo que el usuario aprueba. Usar cuando pidan "ajustar este repo al estándar de El Quanti", "pasar este repo a la plantilla", "ordenar el repo del artículo" o "dejar este repo como el de ENIGHUR".
argument-hint: "[ruta del repositorio]"
---

# Ajustar un repositorio al estándar de El Quantificador

Esta skill lleva el repositorio de replicación de un artículo de El
Quantificador a la estructura de la plantilla oficial. No mueve ni borra nada
hasta que el usuario aprueba el plan.

Sirve para repositorios de artículos. No sirve para `graficos-el-quantificador`
(usar `quantificador-chart-production`) ni para el sitio `quantificador`.

## Fuente del estándar

El estándar es la plantilla, no esta skill. Léela cada vez, porque cambia.

- Plantilla: `elquantificador/plantilla-articulo-quantificador`. Suele estar
  clonada junto al repositorio de trabajo, en `../plantilla-articulo-quantificador`.
  Si no está, clónala en el scratchpad. Si está, revisa con
  `git -C <plantilla> status` y `git -C <plantilla> log -1` que esté al día.
- Ejemplo de un repositorio ya ajustado: `enighur-quantificador`. Úsalo para
  ver cómo queda un artículo publicado.
- Convenciones de código: `R Code Conventions.md` y `AGENTS.md`. Mandan sobre
  los scripts de ejemplo de la plantilla.

Lee de la plantilla, como mínimo: `README.md`, `documentation/ficha.md`,
`documentation/fuentes.csv`, `MASTER.R`, `.gitignore`, `.lintr`,
`CITATION.cff`, `article/README.md`, `article/index.Rmd` y los README de cada
carpeta.

## Pasos

1. **Leer la plantilla.** Haz la lista de carpetas, archivos fijos y campos
   `[COMPLETAR]`.
2. **Revisar el repositorio.** Lista todos los archivos versionados
   (`git ls-files`) y los que no lo están. Para cada script, anota qué lee, qué
   escribe y en qué orden corre. Busca el artículo publicado en el repositorio
   del sitio (`../quantificador/content/post/`) para saber título, autoría,
   fecha, slug y categoría.
3. **Escribir el plan.** Una tabla con cuatro columnas: ruta actual, ruta
   nueva, acción (mover, renombrar, agregar, editar, dejar fuera de git) y
   motivo. Agrupa por carpeta. Al final, lista lo que no se puede completar
   con lo que hay en el repositorio.
4. **Pedir aprobación.** Muestra el plan y espera. El usuario puede aprobar
   todo, una parte o nada.
5. **Aplicar lo aprobado.** Sigue el orden de abajo.
6. **Correr y comparar.** Si R está disponible, corre `Rscript MASTER.R` desde
   la raíz y compara tablas y figuras con las de antes del cambio. Un ajuste de
   estructura debe dar los mismos números.
7. **Informar.** Di qué cambió, qué campos quedan en `[COMPLETAR]` y qué no se
   pudo verificar. No hagas commit ni push salvo que el usuario lo pida.

## Qué se ajusta

### Estructura

- Mueve los archivos con `git mv` para conservar su historia.
- Crea las carpetas de la plantilla con su README: `code/cleaning/`,
  `code/analysis/`, `code/functions/`, `code/setup/`, `data/raw/`,
  `data/intermediate/`, `data/final/`, `documentation/`, `outputs/graphs/`,
  `outputs/tables/` y `article/`.
- Agrega `code/pdf/` y `outputs/pdf/` solo si el artículo está publicado y se
  va a generar su PDF.
- Borra las carpetas vacías que dejen los movimientos. No borres archivos sin
  preguntar.

### Archivos fijos

Copia de la plantilla sin cambios: `README.md`, `LICENSE`, `LICENSE-content`,
`DATA-NOTICE.md`, `CONTRIBUTING.md`, `.gitignore`, `.lintr`,
`code/setup/style_project.R`, `code/functions/theme_quantificador.R` y los
README de carpeta. El README es igual en todos los repositorios: lo propio del
artículo va en la ficha.

Si el repositorio ya tiene README con información útil (método, fuentes,
notas), pasa esa información a `documentation/ficha.md` antes de reemplazarlo.
Si ya tiene otra licencia, pregunta antes de cambiarla.

### Ficha, fuentes y cita

- `documentation/ficha.md`: llena cada campo con lo que muestran el repositorio
  y el artículo publicado. Lista los paquetes que cargan los scripts, en orden
  alfabético.
- `documentation/fuentes.csv`: una fila por archivo descargado, con su enlace
  oficial y el script que lo baja.
- `CITATION.cff`: una entrada por persona autora, igual que en el sitio.
- Lo que no se sabe queda como `[COMPLETAR: ...]`. No inventes enlaces, fechas,
  autorías ni periodos.

### Scripts

- Renombra con `NN_verbo_descripcion.R`, en el orden en que corren:
  `00_download_<fuente>.R`, `01_clean_<base>.R` en `code/cleaning/`;
  `01_<verbo>_<tema>.R` en `code/analysis/`.
- Actualiza las rutas de lectura y escritura a la nueva estructura. Las rutas
  son relativas a la raíz. Quita `setwd()` y rutas de una máquina.
- Escribe `MASTER.R` con la lista de scripts en orden, siguiendo la plantilla.
- Cambiar rutas y nombres es un ajuste puntual. Reescribir un script entero a
  las convenciones (cabecera, secciones, `|>`, comentarios) es otro trabajo.
  Hazlo solo si el usuario lo pide, y entonces convierte el archivo completo.
- Los scripts de ejemplo de la plantilla traen secciones `Check inputs`,
  `Check results` y `stop()`. No las copies a scripts del artículo. Si un
  control parece necesario, dilo en la conversación.

### Datos

- `data/raw/`, `data/intermediate/` y `data/final/` no se versionan. Si el
  repositorio tiene datos versionados, propón sacarlos con
  `git rm --cached` y explica que siguen en la historia de git. Es decisión
  del usuario.
- Si una fuente no se puede bajar por código, anota en la ficha cómo
  obtenerla y dónde ponerla.
- Revisa que no queden datos personales en tablas o salidas versionadas.

### Artículo

- Artículo nuevo: `article/index.Rmd` con el front matter de la plantilla,
  `references.bib`, `citation-es.csl`, `images/` y `tables/`.
- Artículo publicado: `article/index.md` es el texto tal como salió en el
  sitio. Cópialo del repositorio del sitio, no lo edites a mano. Las figuras
  van a `article/images/` con nombres `graficoN.png`, en el orden del texto.

## Revisión final

- `git status --short` muestra solo los cambios del plan.
- Todas las rutas de `MASTER.R` existen.
- Ningún script lee de una ruta vieja: busca los nombres de carpeta antiguos
  con `grep`.
- `Rscript code/setup/style_project.R` corre sin errores nuevos, si R está
  disponible.
- `git diff --check` no marca espacios sobrantes.

Si no puedes correr R, dilo y separa lo verificado de lo pendiente.
