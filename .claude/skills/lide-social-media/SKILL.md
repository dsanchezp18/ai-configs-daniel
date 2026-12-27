---
name: lide-social-media
description: "Publicar, corregir y amplificar los posts de El Quantificador y LIDE en LinkedIn, X, Instagram, Facebook, Threads y Bluesky a partir del paquete que deja lide-social-package. Publica con el navegador, da likes desde las otras cuentas y reposts solo desde El Quantificador y LIDE, corrige posts y actualiza los enlaces en el sitio y el catálogo. No redacta textos ni hace artes: eso lo hace lide-social-package."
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
| Instagram | elquantificador | laboratoriolide, newdimensions_ec. Solo se puede cambiar a ellas si su sesión quedó guardada en el Chrome (ver sección 4, Instagram). |
| Facebook | Página El Quantificador (id 101766768141723) | CM Lide (perfil que administra las páginas), página LIDE ("Laboratorio de Investigación para el Desarrollo del Ecuador"), New Dimensions, Bridges to the Future |
| LinkedIn | Página El Quantificador (company 65035345) | LIDE Community Management (perfil), Ecuadorian Development Research Lab (LIDE) (página), New Dimensions, Bridges to the Future |
| X | @ElQuantificador | @LaboratorioLIDE, @newdimension_ec. Se cambia con "Cambiar cuentas". |
| Threads | @elquantificador (https://www.threads.com/@elquantificador) | No se amplifica |
| Bluesky | elquantificador.bsky.social (https://bsky.app/profile/elquantificador.bsky.social) | No se amplifica |

X, Threads y Bluesky van en cada publicación. Omite una de ellas solo si
Daniel lo dice o si es imposible publicar ahí, y explica por qué en el reporte.

Meta business_id: 1285696443612615.

## 2. El paquete

Publica solo desde la carpeta que dejó `lide-social-package`, en
`C:\Users\Daniel\Documents\GitHub\quantificador\.claude\paquetes\<tema>\`
(los paquetes anteriores al 8 de diciembre de 2026 están en
`C:\Users\Daniel\Documents\Claude\Scheduled\<tema>\`). En una tarea
programada, `file_upload` solo lee archivos dentro de la carpeta de trabajo
de la tarea, el repo `quantificador`. Si la subida es rechazada, no pidas
acceso a otra carpeta ni copies archivos para saltar el bloqueo: avisa a
Daniel en ese momento con PushNotification y sigue con las demás redes.

El paquete lleva:

- `textos.md`: el texto exacto de cada red, entre `--- inicio ---` y
  `--- fin ---`. Cópialo tal cual. No lo reescribas, no lo resumas y no
  agregues emojis, hashtags ni menciones. Solo puedes ajustar cómo se escribe
  la mención de LinkedIn en el autocompletado.
- Las imágenes JPG numeradas en orden, en versión vertical (`_v`,
  1080 × 1350) y horizontal (`_h`, 1920 × 1080), y el PDF del carrusel para
  LinkedIn.

Si falta un archivo, detente en las redes que lo necesitan y avísalo. Si no
hay paquete, pide a Daniel que lo prepare con `lide-social-package`.

Si el texto enlaza a una página del sitio, comprueba antes de publicar que la
página ya está en línea (con `lide-web-review`, o viendo que la URL responde
200). Una vista previa rota de LinkedIn o Facebook queda en caché.

Antes de publicar un paquete nuevo de El Quantificador, verifica los enlaces
con UTM de cada red según `lide-social-package/references/platform-spec.md`:
`utm_source` corresponde a la red actual, `utm_medium=social` y
`utm_campaign` corresponde al contenido. Comprueba que el destino abre la
página correcta con los parámetros. Si faltan UTM o están mal, corrige el
paquete con `lide-social-package` antes de publicar, también si estaba
preparado o programado pero aún no salió. No reedites posts anteriores.
En Instagram no pegues URL en el caption. Usa el enlace preparado de la
Story o de la bio si está autorizado y verifica que esté activo. No cambies
un enlace fijo de la bio sin autorización. Reporta si no fue posible medir
Instagram por publicación. Los enlaces de `enlaces.json` y del catálogo
siguen siendo los permalinks de los posts, sin UTM.

## 3. Publicar

- Publica siempre desde El Quantificador, nunca desde LIDE.
- Usa en cada red la versión de imagen que le toca: vertical (`_v`,
  1080 × 1350) en Instagram, Threads y LinkedIn; horizontal (`_h`,
  1920 × 1080) en Facebook, X y Bluesky. Si falta la horizontal, pídela a
  `lide-social-package` antes de publicar en esas redes. No subas la
  vertical a Facebook.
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
- Threads: publica desde https://www.threads.com/ con @elquantificador, un
  post nuevo con el texto de Threads y las imágenes en el mismo orden que
  Instagram. No uses la publicación simultánea desde Instagram: el texto de
  Instagram no es el de Threads. Guarda la URL del post.
- Bluesky: no se puede programar. Se publica a mano o en la tarea de
  amplificación. En https://bsky.app/, confirma que el perfil activo es
  elquantificador.bsky.social. Antes de publicar, revisa el perfil: si hoy
  ya hay un post con ese texto, no publiques otro. Abre "New post". El botón
  "Add media to post" abre el selector del sistema aunque esté el parche de
  archivos de la sección 5, así que no lo pulses. Crea tu propio
  `<input type="file">` en la página, sube las imágenes ahí con
  `file_upload` y pégalas en el campo de texto con un evento `paste` que
  lleve los archivos en `clipboardData`. Revisa que cada imagen quede una
  sola vez: a veces el pegado la agrega dos veces. Sube hasta 4 imágenes en
  orden. Pon
  a cada imagen su texto alternativo de `textos.md` con el botón ALT. Pega
  el texto (máximo 300 caracteres; el contador no debe ponerse rojo) y
  publica una vez. La URL es
  `https://bsky.app/profile/elquantificador.bsky.social/post/<id>`.
- Si piden publicar "mañana" sin hora, usa las 12:30, hora de Quito.
- Después de publicar, confirma el aviso de éxito y guarda el enlace de cada
  post en `enlaces.json`, en la carpeta del paquete (`null` en las redes que
  no salieron). Las claves son `linkedin`, `linkedin_urn`, `facebook`,
  `instagram`, `x`, `threads` y `bluesky`. Otras tareas leen ese archivo.

## 4. Likes y reposts

Regla fija (pedido de Daniel, 24 y 25 de diciembre de 2026): además del like,
El Quantificador y LIDE hacen repost de los posts, sean de El Quantificador o
de LIDE. Ninguna otra cuenta hace repost: ni Bridges to the Future, ni New
Dimensions, ni los perfiles personales (LIDE Community Management, CM Lide).
Esas solo dan like. Reemplaza la regla de solo likes del 21 de diciembre de
2026.

| Red | Cuentas que hacen repost | Botón |
|---|---|---|
| LinkedIn | Páginas El Quantificador y LIDE | "Repost" inmediato, sin texto |
| Facebook | Páginas El Quantificador y LIDE | "Share now", a la propia página |
| Instagram | elquantificador, laboratoriolide | "Repost" |
| X | @ElQuantificador, @LaboratorioLIDE | "Repost", solo el primer post del hilo |

- El repost es un interruptor: si ya está hecho, pulsarlo lo quita. Antes de
  pulsar, comprueba que esa cuenta no lo tenga (lista de reposts en X,
  actividad de la página en LinkedIn y Facebook, avatar con el ícono morado
  en Instagram). Después, comprueba que quedó.
- Nunca uses "Quote" ni "Repost with your thoughts", ni agregues texto. Si la
  red solo ofrece eso para esa cuenta o ese post, no lo hagas y dilo en el
  reporte.
- Si el prompt de una tarea dice "sin repost", manda el prompt.

Primero encuentra cada post publicado y guarda su enlace:

- LinkedIn: https://www.linkedin.com/company/65035345/admin/page-posts/published/ .
  El identificador está en el atributo `data-urn` (`urn:li:activity:...`,
  `urn:li:share:...` o `urn:li:ugcPost:...`). El enlace es
  `https://www.linkedin.com/feed/update/<urn>/`.
- X: https://x.com/ElQuantificador , con @ElQuantificador como cuenta activa.
  Guarda la URL `/status/<id>`.
- Facebook: publicaciones de la Página en Meta Business Suite,
  https://business.facebook.com/latest/posts/published_posts?asset_id=101766768141723 .
- Instagram: https://www.instagram.com/elquantificador/ . Guarda la URL
  `/p/<código>/`.

Si un post no salió (sigue programado, falló o no aparece), no lo publiques
ni lo adelantes: omite esa red y dilo en el reporte.

| Red | Cuentas que dan like |
|---|---|
| LinkedIn | El Quantificador (su propio post), LIDE Community Management, página LIDE, New Dimensions, Bridges to the Future |
| Facebook | El Quantificador (su propio post), CM Lide, página LIDE, New Dimensions, Bridges to the Future |
| Instagram | elquantificador (su propio post), laboratoriolide (si es colaborador, además acepta la colaboración), newdimensions_ec |
| X | @ElQuantificador (su propio post), @LaboratorioLIDE, @newdimension_ec |

- El Quantificador da like a su propio post en todas las redes. Hazlo
  primero, con El Quantificador como cuenta activa, antes de cambiar a las
  otras cuentas (pedido de Daniel del 7 de diciembre de 2026). Si ya tiene
  like, no lo quites.
- No pulses "Quote" y no agregues comentarios. "Repost" y "Share now", solo
  desde El Quantificador y LIDE.
- Threads y Bluesky no se amplifican.
- En un hilo de X, da like a cada post del hilo (el primero, el del
  artículo y el de la promoción).
- En X, cambia de cuenta con el menú de la cuenta abajo a la izquierda. Si
  una cuenta no aparece en ese menú, no inicies sesión: avisa a Daniel en
  el reporte final.
- Si el like ya está activo ("Unlike", "Remove Like"), no vuelvas a pulsarlo.
- En Instagram, elquantificador da like a su propio post (pedido de Daniel
  del 6 de diciembre de 2026). Hazlo primero, con elquantificador como cuenta
  activa, antes de cambiar a las otras cuentas. La cuenta autora a veces no
  retiene su propio like: recarga el post y, si el botón volvió a "Like",
  pulsa una vez más. Si sigue sin quedar, no lo cuentes como hecho y ponlo en
  la primera línea del reporte.
- Reglas fijas de self like (Daniel, 9 de diciembre de 2026): en Instagram, @elquantificador siempre da like
  a su propio post, nunca se omite. En LinkedIn, la página El Quantificador da
  like a su propio post. Toda tarea de amplificación de un post de El
  Quantificador debe listar estos dos pasos.
- Si el post lo publicó LIDE (por ejemplo, un servicio de laboratoriolide),
  El Quantificador le da like en las redes donde tiene cuenta (Instagram, X,
  LinkedIn y Facebook).

### Instagram y X: revisa las cuentas antes de empezar

El 4 de diciembre de 2026 la tarea de amplificación no hizo nada en
Instagram ni en X y solo lo dijo al final del reporte. Daniel tuvo que
hacerlo a mano. Para que no vuelva a pasar:

1. Empieza por Instagram y X, antes que LinkedIn y Facebook.
2. Instagram: en https://www.instagram.com/ pulsa Más > Switch accounts (o
   "Switch" junto a elquantificador). Si aparece una lista con
   newdimensions_ec y laboratoriolide, cambia con un clic. Si aparece un
   formulario de inicio de sesión ("Phone number, username or email
   address", "Password"), esa cuenta no está guardada: cierra el formulario
   con Escape y no escribas nada.
3. X: abre el menú de la cuenta abajo a la izquierda y mira si están
   @LaboratorioLIDE y @newdimension_ec. No inicies sesión.
4. Si falta alguna cuenta en Instagram o en X, avisa a Daniel en ese
   momento con PushNotification (cárgala con ToolSearch), sin esperar al
   final. El aviso dice la red, el enlace del post y lo que falta, por
   ejemplo: "Instagram: falta el like de newdimensions_ec y de
   laboratoriolide en https://www.instagram.com/p/.../". Daniel lo hace desde
   el teléfono. Si PushNotification no está disponible, pon ese pendiente en
   la primera línea del reporte.
5. Sigue con LinkedIn y Facebook. En el reporte, pon los pendientes de
   Daniel arriba, antes de lo que sí quedó hecho, y no cuentes la red como
   amplificada.
6. La solución de fondo es que Daniel inicie sesión una vez con
   laboratoriolide y newdimensions_ec en ese Chrome, con "Save login info"
   marcado. Recuérdaselo en el reporte mientras falten.
- Al terminar, deja otra vez a El Quantificador como identidad activa en cada
  red.

## 5. Navegador (Claude in Chrome)

- Desde el 3 de diciembre de 2026, todas las redes están en un solo Chrome,
  con deviceId `118863c6-5c2d-4a27-8ab7-a287c429e4a9`. El Chrome
  `4f3951ea-...` ya no se usa. Guíate por el deviceId, no por el nombre, y
  elígelo con `select_browser`. Si ese Chrome no está conectado o una red no
  tiene la sesión esperada, no uses otro navegador: omite esa red y avísalo.
  No hay forma de mandar un aviso de verificación al navegador.
- Carga las herramientas de Claude in Chrome con una sola llamada a
  ToolSearch: `list_connected_browsers`, `select_browser`, `tabs_context_mcp`,
  `tabs_create_mcp`, `tabs_close_mcp`, `navigate`, `computer`, `read_page`,
  `find`, `form_input`, `get_page_text`, `javascript_tool` y `file_upload`.
- Empieza con `tabs_context_mcp` (createIfEmpty) y trabaja en pestañas
  nuevas. Si la extensión se desconecta, llama otra vez a `tabs_context_mcp`
  y reintenta una vez.
- Antes de cada acción, confirma la cuenta activa (nombre y URL). Haz una
  acción por vez y comprueba que el estado cambió antes de cambiar de cuenta.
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
  enlace oculta la barra de archivos. Para una mención con @, escribe parte
  del nombre, busca la opción con `find` y haz clic en su `ref`. Enter o un
  clic por coordenadas dejan el nombre como texto normal. Revisa que la
  mención quedó como enlace (`a.ql-mention`). Para reaccionar como otra cuenta, usa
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
6. Repite los likes.

## 7. Actualizar el sitio web

El repo `adminlide/quantificador` guarda datos que dependen de los posts:

- Página de cada curso (`content/talleres/<curso>/index.md`): la lista
  `participation_social_posts` tiene los enlaces a las publicaciones oficiales
  que los participantes deben compartir. Cuando publiques una edición nueva,
  actualiza esos enlaces con una PR.
- Visualizaciones: cuando sale el post de LinkedIn, su enlace va en dos
  lugares.
  1. Catálogo de `graficos-el-quantificador`: en la fila del gráfico, pon
     `LinkedIn Link` y cambia `Status` a `published`. No toques otras filas.
     Corre `python scripts/validate_chart_catalog.py --base-ref origin/main`.
  2. Página de la visualización en `quantificador`: agrega `link: '<enlace>'`
     en el front matter, después de `images:` y antes de `github:`, y al final
     del cuerpo la línea `[Ver publicación original en LinkedIn](<enlace>)`.
     No corras `sync_visualizaciones.py` para esto.

  Antes, comprueba que el enlace es público: `https://www.linkedin.com/embed/feed/update/<urn>`
  debe responder 200. Si no, prueba las otras formas del URN con el mismo id
  y usa la que responda.

Las copias locales de los dos repos pueden tener trabajo sin commitear de
Daniel. No hagas `switch`, `stash`, `reset` ni `checkout` en ellas: trabaja en
un worktree temporal desde `origin/main`. En `quantificador`, haz fetch y push
con `git -c credential.helper=manager -c credential.username=dsanchezp18`.

Sigue el `AGENTS.md` de cada repo para cualquier cambio. Para confirmar que
una página o visualización ya está en línea, usa `lide-web-review`.

## 8. Cuándo detenerse

Detente y pregunta si falta el arte, el video o el enlace oficial; si no
encuentras el post exacto; si la cuenta activa no coincide; si una acción no
cambia de estado; o si la plataforma ofrece una acción distinta de la pedida
(por ejemplo "Quote" o "Create post" en un flujo de likes). La lista completa
está en `references/social-media-runbook.md`.

## 9. Reporte final

Una línea por red y cuenta: qué quedó publicado y su enlace, qué likes se
hicieron, quién tiene que aceptar algo (la colaboración de
Instagram, si la hubo) y qué no se pudo hacer y por qué.

## 10. Lanzamiento programado

Una visualización se lanza en cuatro tareas programadas el mismo día. Las
horas son de Daniel (hora Central; las 7:00 son las 8:00 en Quito):

| Hora | Tarea | Dónde están las reglas |
|---|---|---|
| 5:30 | Merge del PR del gráfico y del PR del sitio, y deploy para que la página esté en línea | `quantificador-viz-publishing` |
| 7:00 | Publicar desde el paquete en LinkedIn, Facebook, Instagram, X y Threads | Secciones 2, 3 y 5 |
| 8:00 | Bluesky y likes | Secciones 3, 4 y 5 |
| 9:00 | Enlace de LinkedIn en el catálogo y en la página | Sección 7 |

Cada tarea lee `enlaces.json` de la carpeta del paquete, que deja la de las
7:00.

Para crear las cuatro tareas, usa `lide-launch-scheduler`.

El prompt de cada tarea debe ser corto. Lleva solo lo que cambia en cada
lanzamiento: la fecha y la hora, qué tiene permiso de hacer y qué no, la
carpeta del paquete, los números de PR, la URL de la página y la fila del
catálogo. Para todo lo demás, el prompt dice qué sección de esta skill seguir.
No copies las reglas de la skill en el prompt: si la skill cambia, el prompt
queda desactualizado.
