---
name: lide-media-monitoring
description: Buscar menciones de El Quantificador, LIDE y sus autores en medios y redes en un periodo, verificar cada una y registrarlas en la sección En los medios del sitio (content/medios del repo quantificador). También revisa qué notas de prensa recogieron los medios. Usar cuando pidan "monitoreo de medios", "quién nos citó", "busca coberturas", "actualiza En los medios" o el reporte semanal de menciones.
---

# Monitoreo de medios de El Quantificador y LIDE

Esta skill busca dónde salió nuestro trabajo en medios, lo verifica y lo
registra en el sitio. El registro es la sección En los medios de
elquantificador.org: los archivos de `content/medios/` en el repo
`quantificador`.

Responde en español, con tuteo y sin rayas largas (em dashes).

Una tarea en la nube ("Monitoreo diario de menciones de El Quantificador")
revisa los últimos 14 días cada mañana a las 9:00 y solo reporta. Usa esta
skill para revisar un periodo completo y para registrar en el sitio lo que
ese reporte encontró.

## 1. Periodo

- Si Daniel no da fechas, empieza el día después de la ficha más reciente de
  `content/medios/` (campo `date`, o la fecha más reciente dentro de
  `links`) y termina hoy.
- Los medios retoman notas varios días después. Revisa también las dos
  semanas anteriores al inicio del periodo.

## 2. Qué buscar

Arma la lista antes de buscar:

- Los nombres: "El Quantificador", "LIDE", "Laboratorio de Investigación
  para el Desarrollo del Ecuador" y "Ecuadorian Development Research Lab".
- Nuestras piezas recientes: los artículos (`content/post/`), las
  visualizaciones (`content/visualizaciones/`) y las notas de prensa
  (`content/sala-de-prensa/`) de los últimos tres meses. De cada una toma el
  autor, el tema y una o dos cifras que la distingan. Los medios suelen
  retomar la cifra, no el título.
- Los autores de esas piezas, con el nombre completo que usa la ficha de
  autor del sitio.

## 3. Dónde buscar

- Búsqueda web por cada nombre y por cada cifra distintiva, con el periodo.
  Para noticias recientes, usa la búsqueda extendida.
- Los medios que más nos retoman: La Hora, Radio Govea, Radio Sensación,
  Radio Play Internacional, The Intelligent, Expreso, Primicias, El
  Universo, Ecuavisa, Teleamazonas y Hua Ren Tou Tiao. Busca en cada uno con
  `site:`.
- Redes (X, LinkedIn, Facebook) solo si hay un navegador con sesión. Busca
  el nombre de la cuenta y el de los autores. Una mención en redes entra al
  registro solo si es de un medio o de una institución, no de una persona.

## 4. Verificar cada mención

- Abre cada página. Cuenta la mención solo si la página nombra a El
  Quantificador, a LIDE o a nuestro autor, o reproduce un gráfico nuestro.
  Un fragmento de búsqueda no es prueba.
- Anota la fecha que muestra la página, el medio, el título, el enlace y la
  pieza nuestra que retoma.
- Clasifica cada mención: cobertura (el medio escribe sobre nuestro
  análisis), republicación (copia la nota de otro medio), entrevista, o
  cita (nos nombra dentro de otra historia).
- Revisa si ya está en `content/medios/`. Busca el enlace y el tema en las
  fichas, también dentro de `links`.
- "No encontrado" quiere decir que no apareció en esta búsqueda, no que no
  exista.

## 5. Notas de prensa

Para cada nota de `content/sala-de-prensa/` enviada en los últimos dos meses,
di qué medios la retomaron y cuáles no aparecieron.

## 6. Reporte

Primero una línea con el resultado, por ejemplo "4 menciones nuevas en 3
medios". Después una tabla:

| Fecha | Medio | Título | Pieza nuestra | Tipo | En el sitio |
|---|---|---|---|---|---|

En "En el sitio" pon "nueva ficha", "se suma a <ficha>" o "ya está". Debajo,
el seguimiento de las notas de prensa en una línea por nota.

## 7. Registrar en el sitio

Solo después de que Daniel apruebe la lista. Sigue el `AGENTS.md` del repo
`quantificador` para ramas, verificación y push.

- Una mención de una pieza que ya tiene ficha se suma a su lista `links`.
  Si la ficha tenía un solo medio, pásala a `medium: Varios medios`.
- Una pieza sin ficha lleva una ficha nueva en
  `content/medios/<slug>.md`, con `title`, `image`, `link` o `links`,
  `date`, `medium`, `feed_summary` y un cuerpo corto. Usa `analysis` para
  enlazar nuestra pieza: una lista de rutas del sitio, por ejemplo
  `"/visualizaciones/<fecha>-<n>-<slug>/"`. Copia la forma de una ficha reciente.
- Cada elemento de `links` lleva `medium`, `url` y `date`. Si el medio tiene
  imagen, agrega `image` (WebP en
  `static/img/medios/coberturas/<slug>-<n>.webp`), `image_alt`,
  `image_credit`, `image_source` e `image_original`.
- El cuerpo dice en dos o tres frases qué medio retomó qué análisis y de
  quién. Nombra al autor.
- Trabaja en una rama propia (por ejemplo `medios/coberturas-<AAAA-MM>`),
  corre las verificaciones del `AGENTS.md` y abre el pull request.

## 8. Revisión final

Antes de entregar el reporte o las fichas, sigue este orden:

1. Esta skill escribe los textos.
2. `humanize` quita las frases típicas de IA.
3. `proofread` corrige errores. Va al final porque solo cambia errores.

Las fichas no llevan notas internas, comentarios para el editor, marcadores
pendientes ni advertencias que nadie pidió. Las dudas y las menciones que no
pudiste verificar van en el chat, no en el sitio.
