---
name: lide-web-review
description: Revisar y verificar el contenido en línea de elquantificador.org y laboratoriolide.org. Usar cuando pregunten si un artículo, visualización, anuncio, página, programa, persona o enlace de El Quantificador o LIDE existe, ya está publicado, está al día o coincide con un registro interno, un archivo de Drive o un post. También para confirmar que una página responde antes de publicar en redes, para auditar un sitio o una sección, y para comparar lo planificado con lo que está en línea.
---

# Revisión de los sitios de LIDE

Los sitios en línea mandan sobre lo que está publicado:

- El Quantificador: `https://elquantificador.org` (el dominio anterior,
  `elquantificador.blog`, redirige aquí).
- LIDE: `https://laboratoriolide.org`.

Los registros internos, Drive, las redes y los buscadores son solo apoyo,
salvo que el usuario diga otra cosa.

Responde en español, con tuteo y sin rayas largas (em dashes).

## Cómo trabajar

1. Identifica el sitio y el contenido que pide el usuario.
2. Abre el sitio directamente antes de fiarte de un buscador.
3. Si no sabes la URL exacta, busca con `site:`, por ejemplo
   `site:elquantificador.org <autor o tema>`. Después abre la página.
4. Verifica cada dato en la página: título, autor, fecha, texto, enlaces o
   navegación.
5. Para revisar una lista completa, arma primero la lista esperada desde la
   fuente que dé el usuario (una lista de ganadores, un registro de Drive).
   Después busca cada elemento uno por uno.
6. Reporta por separado lo que coincide, lo que falta, lo dudoso y los
   registros internos desactualizados.

## Cuándo algo está publicado

- Está publicado si existe una página en el sitio que lo identifica con
  seguridad. Usa más de una señal: título o tema, autor, fecha, texto único,
  gráfico o slug.
- Que Google o Bing no lo muestren no prueba que no esté publicado.
- Un campo `Publicado` o `En progreso` de un registro interno no prueba nada
  sobre el sitio, salvo que el usuario pregunte solo por el registro.
- Si el buscador no lo muestra, revisa las páginas de índice, archivo,
  categoría, autor o recientes.
- Si una página redirige, la página publicada es la de destino.
- Si el sitio y el registro interno no coinciden, el registro está
  desactualizado. No rebajes la publicación en línea.

## Modos

### Antes de publicar en redes

`lide-social-media` usa este modo antes de publicar un post que enlaza al
sitio. Una vista previa rota de LinkedIn o Facebook queda en caché.

1. Comprueba que la URL responde 200, con
   `curl -s -o NUL -w "%{http_code}" -L <url>`.
2. Comprueba que la página muestra el título y la imagen esperados. Si la
   página tiene gráficos interactivos, comprueba que se dibujan.
3. Si no responde 200, reintenta cada 2 minutos hasta 30 minutos. Si sigue
   sin responder, di que no se debe publicar todavía y por qué.

### Verificar un elemento

Confirma si un artículo, visualización, anuncio, persona, programa o página
está en línea. Da el título de la página, la fecha de publicación o
actualización si aparece, y el enlace directo.

### Verificar una lista completa

Por ejemplo, los ganadores de Ecuador Quantificado:

1. Toma la lista completa del usuario o de la fuente interna.
2. Busca cada elemento en el sitio, uno por uno. No te detengas en una
   muestra.
3. Entrega una tabla con el elemento esperado, su estado, la página que
   coincide y cualquier diferencia.
4. Di el total, por ejemplo `8/8 publicados`.

### Auditar el contenido

Revisa solo lo que pida el usuario, por ejemplo:

- enlaces rotos o equivocados;
- páginas que faltan;
- títulos, autores o fechas que no coinciden;
- textos de programas o requisitos desactualizados;
- problemas de navegación;
- contenido repetido o contradictorio;
- errores de ortografía evidentes;
- datos de contacto o llamados a la acción viejos;
- gráficos que no dicen qué miden, en qué país y período, o que nombran la
  encuesta solo con la sigla.

Separa los errores de hecho de las sugerencias editoriales.

### Comparar con fuentes internas

Cuando el usuario pida comparar con Drive, Sheets, Notion u otra fuente:

- Lee primero la fuente interna para armar la lista esperada.
- Verifica cada registro en el sitio.
- Para "¿está publicado?", manda el sitio.
- Para campos de trabajo interno (estado de réplica, responsable,
  aprobación pendiente), manda la fuente interna.
- No cambies el significado de una fuente para que coincida con la otra.

## Reporte

Empieza con la conclusión. Para varios elementos, usa una sola tabla. Enlaza
las páginas que prueban cada estado. Menciona las diferencias con la fuente
interna solo si importan para la decisión del usuario.

Usa estos estados:

- `Publicado`: verificado en el sitio.
- `No encontrado`: no apareció al revisar el sitio y buscar con `site:`. No
  quiere decir que no exista.
- `Registro desactualizado`: el sitio y el registro interno no coinciden.

Si el usuario pide el estado actual, revisa el sitio en ese momento. No uses
lo que recuerdes de antes.
