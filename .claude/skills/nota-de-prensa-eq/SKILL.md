---
name: nota-de-prensa-eq
description: Redactar, revisar y guardar notas de prensa de El Quantificador y LIDE a partir de un artículo o análisis publicado. Usar cuando pidan una nota de prensa, comunicado o aviso a medios.
---

# Notas de prensa de El Quantificador

Una nota de prensa sirve para que un periodista publique la historia casi sin editar. Es corta, abre con el hallazgo y deja claro a quién llamar. No es un resumen del artículo.

## Antes de escribir

1. Leer el artículo completo de El Quantificador sobre el tema. Todas las cifras de la nota salen de ahí o de lo que diga el usuario. No inventar cifras, fuentes, citas ni enlaces.
2. Buscar qué ya publicaron los medios sobre el tema. La nota debe traer algo que todavía no está en ninguna nota de prensa: ese es el ángulo.
3. Revisar que los datos de contexto sigan vigentes (por ejemplo, si un decreto ya fijó un valor). Buscar antes de afirmar algo sobre el estado actual.
4. Si hay un documento de referencia de notas en la carpeta Difusión en Prensa de Drive, usarlo como modelo de formato.

## Estructura fija

1. **Encabezado:** `Quito, Ecuador (D de mes de AAAA).-` con la fecha de envío.
2. **Titular en negrita:** el hallazgo completo, de preferencia con una cifra o una comparación. Nunca el nombre del estudio.
3. **Primer párrafo (2 o 3 frases):** el contexto que hace noticia la nota y qué hizo El Quantificador. Presentar a El Quantificador como "el medio de datos del Laboratorio de Investigación para el Desarrollo del Ecuador (LIDE)".
4. **"Principales hallazgos:"** de 3 a 4 viñetas, una idea por viñeta, cada una con su periodo y su cifra.
5. **Una sola cita** del autor, con nombre y cargo. Si no está aprobada, marcarla `[Cita por aprobar]` y avisar.
6. **Línea de fuentes:** qué datos se usaron (BCE, ENEMDU del INEC, etc.).
7. **Enlace al artículo** con su título.
8. **Contacto:** nombre, cargo, correo y teléfono.
9. **Sobre LIDE:** párrafo institucional corto con enlace a laboratoriolide.org.
10. **Sobre el autor:** tres frases.

Extensión total: entre 350 y 500 palabras.

## Estilo

- Seguir la voz de El Quantificador (skill `el-quanti-voice`): tuteo, sin raya larga, sin "no es X, es Y" ni "no solo..., sino...".
- Simple y directo. Sin tablas, sin metáforas forzadas, sin palabras que suenen amateur o exageradas (por ejemplo "robots" para hablar de automatización).
- Explicar cada indicador en palabras comunes la primera vez ("lo que produce cada trabajador" en vez de "productividad laboral media").
- Plantear el riesgo desde un actor concreto (por ejemplo, el empleador que decide reemplazar) y no en abstracto.
- Cada cifra con su periodo y su unidad. No sumar cautelas dentro de la nota.
- No mezclar notas internas con el texto que se envía. Si hacen falta (por qué ahora, a quién enviar, asunto, seguimiento), van en una sección aparte que se borra antes de enviar.

## Revisión antes de entregar

- Cada cifra coincide con el artículo.
- Cada enlace se abrió y lleva a la página correcta. Nunca poner un enlace sin verificarlo. Si un sitio no se puede abrir, decirlo.
- Fecha, cita, teléfono y correo completos. Si falta uno, pídelo en el chat antes de entregar.
- Sin raya larga ni fórmulas de contraste.
- No reproducir textos de otras notas de prensa: los modelos solo se describen y se enlazan.

## Entrega

1. Redactar y editar en un documento donde el usuario pueda comentar.
2. Cuando esté aprobada, guardar una copia limpia como Google Doc en la carpeta Difusión en Prensa, solo con el texto para enviar (sin título interno ni notas internas). Nombre: `Nota de prensa - <tema> (<fecha>)`.
3. Publicarla en la Sala de prensa del sitio (sección siguiente).
4. Nunca enviar correos a periodistas: eso lo hace el usuario.

## Publicar en el sitio

Cuando la nota esté aprobada, se publica en la Sala de prensa de elquantificador.org (`/sala-de-prensa/`), en texto y en PDF. El repositorio es `quantificador`; su AGENTS.md tiene el detalle.

1. Partir de `main` actualizado en una rama propia (por ejemplo `contenido/nota-prensa-<tema>`). No mezclar la nota con otros cambios del sitio.
2. Crear el bundle `content/sala-de-prensa/<AAAA-MM-DD>-<slug>/index.md`, con la fecha de envío. Front matter: `title` (el titular, sin negrita), `date`, `slug` igual a la carpeta, `authors` (slug de `los-quantificadores`, por ejemplo `daniel-sanchez`) y `description` (el contexto del primer párrafo, sin la frase institucional).
3. El cuerpo es el texto aprobado, tal cual: el encabezado `Quito, Ecuador (...).-` abre el primer párrafo, sin el titular repetido. Separar el enlace al artículo del bloque de contacto con `---`. Quitar los metadatos del documento (fecha del doc, menciones) y las líneas vacías con `\`. Corregir solo erratas evidentes y avisar cuáles, para corregirlas también en el documento original.
4. Generar el PDF con `python scripts/build_notas_prensa.py`. Lo escribe en el mismo bundle desde ese `index.md`, con la plantilla `prensa/plantilla.typ` y la fuente y el logo de la revista. Si cambia el texto, volver a correrlo. Nunca editar el PDF a mano.
5. Verificar: `hugo --minify --gc`, `python scripts/check_seo.py public` y `python scripts/check_llms_index.py public`. Mirar `/sala-de-prensa/` y la nota en escritorio y a 375 px, y el PDF renderizado.
6. Abrir el pull request contra `main`. Push con la credencial de `dsanchezp18` como indica el AGENTS.md del sitio.

Una fecha futura no se publica hasta el primer deploy de ese día (Hugo usa UTC). Sirve para respetar un embargo. El correo y el teléfono de contacto quedan públicos en la página y en el PDF.

## Aviso a medios (opcional)

Para lanzamientos grandes (informe anual, resultados de un concurso, webinar), escribir además un aviso 3 a 7 días antes con los bloques QUÉ, QUIÉNES (voceros con cargo), CUÁNDO (fecha, hora y zona horaria) y DÓNDE o cómo seguirlo.

## Revisión final

Antes de entregar el texto, sigue este orden:

1. Esta skill escribe o reescribe el texto.
2. `humanize` quita las frases típicas de IA.
3. `proofread` corrige errores. Va al final porque solo cambia errores.

El texto entregado no lleva notas internas, comentarios para el editor,
marcadores pendientes ni advertencias que nadie pidió. Las dudas y los puntos
que no pudiste verificar van en el chat, no en el texto.
