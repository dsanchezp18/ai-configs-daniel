---
name: lide-social-media
description: Publicar, corregir y amplificar los posts de El Quantificador y LIDE en LinkedIn, X, Instagram y Facebook a partir del paquete que deja lide-social-package. Publica con el navegador, da likes y reposts desde las otras cuentas, corrige posts y actualiza los enlaces en el sitio y el catálogo. No redacta textos ni hace artes: eso lo hace lide-social-package.
---

# Redes sociales de El Quantificador y LIDE

Esta skill publica, corrige y amplifica. No redacta textos ni hace artes:
`lide-social-package` prepara el paquete y esta skill lo publica tal cual.

Responde en español, con tuteo y sin rayas largas (em dashes). Daniel suele
delegar todo ("ya sabes todo tú"). Decide los detalles, haz el trabajo y
reporta al final.

Archivos de apoyo:

- `references/social-media-runbook.md`: paso a paso de publicación y
  amplificación, y criterios para detenerse.
- Las reglas de texto por red y los validadores de X e Instagram están en
  `lide-social-package`.

## 1. Cuentas

| Red | Cuenta que publica | Otras cuentas del ecosistema |
|---|---|---|
| Instagram | elquantificador | laboratoriolide, newdimensions_ec. Están en el mismo inicio de sesión. Cambia con Más > Switch accounts. |
| Facebook | Página El Quantificador (id 101766768141723) | CM Lide (perfil que administra las páginas), página LIDE ("Laboratorio de Investigación para el Desarrollo del Ecuador"), New Dimensions, Bridges to the Future |
| LinkedIn | Página El Quantificador (company 65035345) | LIDE Community Management (perfil), Ecuadorian Development Research Lab (LIDE) (página), New Dimensions, Bridges to the Future |
| X | @ElQuantificador | @LaboratorioLIDE, @newdimension_ec. Se cambia con "Cambiar cuentas". |

El Quantificador también tiene Threads (@elquantificador) y Bluesky
(elquantificador.bsky.social). Úsalos solo si Daniel los pide.

Meta business_id: 1285696443612615.

## 2. El paquete

Publica solo desde la carpeta que dejó `lide-social-package`, en
`C:\Users\Daniel\Documents\Claude\Scheduled\<tema>\`:

- `textos.md`: el texto exacto de cada red, entre `--- inicio ---` y
  `--- fin ---`. Cópialo tal cual. No lo reescribas, no lo resumas y no
  agregues emojis, hashtags ni menciones. Solo puedes ajustar cómo se escribe
  la mención de LinkedIn en el autocompletado.
- Las imágenes JPG numeradas en orden y el PDF del carrusel para LinkedIn.

Si falta un archivo, detente en las redes que lo necesitan y avísalo. Si no
hay paquete, pide a Daniel que lo prepare con `lide-social-package`.

Si el texto enlaza a una página del sitio, comprueba antes de publicar que la
página ya está en línea (con `lide-web-review`, o viendo que la URL responde
200). Una vista previa rota de LinkedIn o Facebook queda en caché.

## 3. Publicar

- Publica siempre desde El Quantificador, nunca desde LIDE.
- Instagram: laboratoriolide va como colaborador solo en los posts que
  Daniel indique. Si no lo dice, publica sin colaborador. Cuando va, entra
  después como laboratoriolide y acepta la invitación. Aparece como aviso
  "Review" sobre el post o en Notificaciones. Desactiva la publicación
  simultánea en Threads.
- Facebook: solo El Quantificador, sin colaborador. En Meta Business Suite
  activa "Customize post for Facebook and Instagram" para que Facebook lleve
  los enlaces e Instagram no.
- LinkedIn: carrusel como PDF (documento). Una página no puede hacer una
  colaboración formal con documento. Menciona a LIDE con @ en el texto
  (autocompletar "Ecuadorian Development Research Lab (LIDE)"). No uses el
  editor colaborativo del feed: al adjuntar un documento cambia el autor a la
  cuenta personal.
- X: hasta 4 imágenes por post.
- Si piden publicar "mañana" sin hora, usa las 12:30, hora de Quito.
- Después de publicar, confirma el aviso de éxito y guarda el enlace de cada
  post en `enlaces.json`, en la carpeta del paquete (`null` en las redes que
  no salieron). Otras tareas leen ese archivo.

## 4. Likes y reposts

Patrón de los posts anteriores. Si hay duda, abre un post viejo y mira quién
reaccionó y quién compartió.

| Red | Like y repost (o compartir) | Solo like |
|---|---|---|
| LinkedIn | LIDE Community Management, página LIDE, New Dimensions | Bridges to the Future |
| Facebook | Página LIDE, New Dimensions, CM Lide ("Share now") | El Quantificador (su propio post), Bridges to the Future |
| Instagram | newdimensions_ec | laboratoriolide (si es colaborador, además acepta la colaboración) |
| X | @LaboratorioLIDE, @newdimension_ec | |

- En X usa "Repost", nunca "Quote".
- En un hilo de X, da like y repost al primer post. A los demás posts del
  hilo (artículo, promoción) solo dales like.
- En X, cambia de cuenta con el menú de la cuenta abajo a la izquierda. Si
  una cuenta no aparece en ese menú, no inicies sesión: avisa a Daniel en
  el reporte final.
- Si el like ya está activo ("Unlike", "Remove Like"), no vuelvas a pulsarlo.
- En Instagram, la cuenta autora a veces no retiene su propio like. Si el
  botón vuelve a "Like", no lo cuentes como hecho.
- Al terminar, deja otra vez a El Quantificador como identidad activa en cada
  red.

## 5. Navegador (Claude in Chrome)

- Puede haber varios Chrome conectados, y cuál tiene las sesiones de X, Meta,
  LinkedIn e Instagram cambia. Revisa cuál tiene las sesiones iniciadas. Si
  hay duda, pregunta cuál usar. No elijas solo. No hay forma de mandar un aviso de verificación al
  navegador.
- No hagas clic en "Add photo" o "Add a document" sin antes cambiar el
  comportamiento del campo de archivo. Si no, se abre el selector de archivos
  del sistema y la pestaña se congela. Ejecuta esto en la página:

  ```js
  if(!window.__claudeFilePatch){const P=HTMLInputElement.prototype;const orig=P.click;P.click=function(){if(this.type==='file'){if(!this.isConnected)document.body.appendChild(this);this.setAttribute('aria-label','claude media input');this.style.cssText='display:block!important;opacity:1!important;visibility:visible!important;position:fixed!important;top:5px;left:5px;width:220px;height:30px;z-index:2147483647';return;}return orig.call(this)};if(P.showPicker){P.showPicker=function(){}};window.__claudeFilePatch=true;}
  ```

  Luego haz clic en el botón, busca "claude media input" con `find` y sube
  los archivos con `file_upload`.
- En Meta, escribir un texto largo puede dar timeout pero igual termina.
  Revisa el texto con `innerText` del campo editable.
- LinkedIn: adjunta el documento antes de escribir. Una vista previa de
  enlace oculta la barra de archivos. Para reaccionar como otra cuenta, usa
  el botón "Open menu for switching identity" del post (búscalo por
  `data-urn`), elige la cuenta y pulsa Save.
- Facebook: cambia de perfil con el avatar de arriba a la derecha > See all
  profiles. Confirma la identidad con el texto "Comment as ..." del campo de
  comentarios.
- Si aparece CAPTCHA, Cloudflare, código QR, 2FA o código de seguridad,
  detente y pide a Daniel que lo resuelva. Nunca los resuelvas.
- Cierra las pestañas que abriste. Deja las sesiones iniciadas.

## 6. Corregir un post

1. Pide los archivos corregidos a `lide-social-package`. Usa los de la
   carpeta del paquete.
2. LinkedIn programado: Edit post > quita el documento > Add a document >
   sube el PDF nuevo con su título > Schedule. Si piden publicar ya, en la
   lista de posts programados elige "Post now".
3. Meta programado: borra los posts de Facebook e Instagram (Posts & reels >
   Scheduled > ... > Manage post > Delete). Crea uno nuevo y pulsa Publish con
   "Set date and time" apagado.
4. Solo el texto de Instagram: abre el post > ... > Edit, cambia el texto y
   pulsa Done.
5. X publicado: no se pueden cambiar las imágenes. Borra el tweet y publica
   otro.
6. Repite los likes y reposts.

## 7. Actualizar el sitio web

El repo `adminlide/quantificador` guarda datos que dependen de los posts:

- Página de cada curso (`content/talleres/<curso>/index.md`): la lista
  `participation_social_posts` tiene los enlaces a las publicaciones oficiales
  que los participantes deben compartir. Cuando publiques una edición nueva,
  actualiza esos enlaces con una PR.
- Visualizaciones: el catálogo de `graficos-el-quantificador` necesita el
  enlace real del post de LinkedIn (`LinkedIn Link`) antes de marcar un
  gráfico como `published`.

Sigue el `AGENTS.md` de cada repo para cualquier cambio. Para confirmar que
una página o visualización ya está en línea, usa `lide-web-review`.

## 8. Cuándo detenerse

Detente y pregunta si falta el arte, el video o el enlace oficial; si no
encuentras el post exacto; si la cuenta activa no coincide; si una acción no
cambia de estado; o si la plataforma ofrece una acción distinta de la pedida
(por ejemplo "Quote" o "Create post" en un flujo de likes). La lista completa
está en `references/social-media-runbook.md`.

## 9. Reporte final

Una línea por red y cuenta: qué quedó publicado y su enlace, qué likes y
reposts se hicieron, quién tiene que aceptar algo (la colaboración de
Instagram, si la hubo) y qué no se pudo hacer y por qué.
