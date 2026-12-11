---
name: diseno-web
description: Diseñar, rediseñar o revisar páginas web y sitios de Daniel (El Quantificador, LIDE, New Dimensions, su sitio personal, páginas de proyectos como leyes-ecuador-lean) con su estilo visual y editorial. Usar al crear una página o landing, cambiar tipografía, colores, tarjetas, encabezados, modo oscuro o textos de interfaz, o al pedir "que se vea bonito", "revisa el diseño" o "haz una página web". La regla principal es no usar textos en mayúsculas ni en versalitas pequeñas (eyebrows, kickers, etiquetas). No sirve para gráficos (usar dataviz o quantificador-chart-production) ni para revisar contenido publicado (usar lide-web-review).
---

# Diseño web de Daniel

Las páginas se ven editoriales, sobrias y hechas a propósito. No parecen una
startup ni una plantilla generada por IA. El modelo es El Quantificador:
gráficos al centro, un solo color de acento, etiquetas en sentence case.

## La regla principal

Ningún texto visible va en mayúsculas ni en versalitas, y ninguna etiqueta
pequeña lleva letras espaciadas. Eso incluye eyebrows y kickers sobre un
título, categorías, chips, botones, menús, fechas, rótulos de tarjetas y
encabezados de tablas.

- Prohibido en CSS: `text-transform: uppercase`, `font-variant: small-caps`,
  `font-variant-caps`, fuentes de versalitas (como Alegreya Sans SC) y
  `letter-spacing` positivo en textos chicos.
- Prohibido en plantillas: `| upper`, `.text-uppercase` y escribir la etiqueta
  directamente en mayúsculas en el HTML.
- Las siglas reales (LIDE, INEC, IESS) se escriben como siglas, sin más.
- Si hace falta ubicar un título ("Art. 62", "Visualización"), basta un rótulo
  en sentence case, de tamaño normal o apenas menor, en el color de acento o
  en gris. Muchas veces sobra: quítalo.

Antes de entregar, busca en todo el CSS y las plantillas
`uppercase|small-caps|font-variant|letter-spacing|\| upper|text-uppercase`.
Lo único que se acepta es un `letter-spacing` negativo y leve en títulos grandes.

## Texto de la interfaz

- Español de Ecuador, con tuteo. Sentence case en títulos, menús, botones y
  pestañas ("Preguntas frecuentes", no "Preguntas Frecuentes").
- Sin rayas largas (em dashes) ni fórmulas del tipo "no es X, es Y".
- Los títulos dicen qué hay, no venden: "Avance commit por commit", no
  "Descubre nuestro increíble progreso".
- Fechas como "21 sep 2026", horas como "19:30 (hora de Quito)", números con
  punto de miles y coma decimal.
- La bajada responde por qué existe la página, cómo funciona y para qué le
  sirve al lector, en frases cortas y concretas.
- Los textos que escribe el modelo son un borrador. Avísale a Daniel que
  reescriba con su voz la bajada y los textos principales antes de publicar
  (ver la regla `writing-with-ai`).

## Tipografía

- Una familia para el texto y, como mucho, otra para los títulos. Carga solo
  las que usas: los sitios actuales tienen fuentes importadas sin usar
  (Poppins, Jaro, Righteous) y otras declaradas sin cargar (Open Sans en LIDE).
  No lo repitas.
- El Quantificador usa Open Sans (400, 400 itálica, 700). Una página de
  proyecto puede usar títulos con serifa (pila Iowan Old Style, Palatino,
  Georgia) y texto sans del sistema.
- Texto de 15 a 17 px con interlineado de 1,6 a 1,7. Líneas de 65 a 75
  caracteres. Código en monoespaciada del sistema.
- La jerarquía se marca con tamaño y peso, no con mayúsculas ni color.

## Color

- Fondo claro y cálido o blanco, texto casi negro (`#263744`, `#333`), grises
  para lo secundario (`#5b6671`) y bordes finos (`#e3e8ed`).
- Un solo acento. En El Quantificador es `#006b8f` (hover `#00566f`) y, en
  gráficos, `#146C94`. Un segundo color va solo para un detalle (en LIDE, el
  azul pizarra `#427a92`; en ND, el naranja `#d77921`), nunca para decorar.
- Nada de violetas de plantilla, degradados de neón ni brillos radiales detrás
  de los héroes.
- Los colores de datos salen de la paleta del sitio. Para un gráfico nuevo,
  sigue la skill `dataviz` y valida la paleta.

## Modo claro y oscuro

- Todo color va en variables CSS. El modo oscuro tiene sus propios valores,
  elegidos y revisados, no una inversión automática.
- Respeta `prefers-color-scheme` y agrega un botón de sol y luna que guarde la
  elección en `localStorage`, dentro de `try/catch`.
- Revisa el contraste del acento y del texto gris en los dos modos.

## Diseño

- Contenido a 1.100 o 1.180 px como máximo, con márgenes laterales generosos.
  Títulos de sección alineados a la izquierda, con su enlace a la derecha, y
  el mismo espacio entre secciones.
- Tarjetas con borde de 1 px y radio de 10 a 16 px, sombra mínima o ninguna.
  Nada de tarjetas que flotan y suben al pasar el mouse con sombras grandes.
- Botones sobrios: radio de 6 a 10 px, peso 500 a 600, un primario relleno y
  un secundario con borde. Sin píldoras gigantes.
- Encabezado: logo o marca con nombre, menú corto en sentence case y, si aplica,
  el botón de tema. Pie de página corto, centrado, con los enlaces sociales
  solo ahí.
- Tablas con líneas finas y encabezados en sentence case, en peso 600.
- Chips solo si filtran algo. Nunca una pila de chips de colores como adorno.
- Cifras destacadas como tarjetas simples: el número grande y una línea que
  diga qué es.
- En móvil no puede haber desborde horizontal: pon `min-width: 0` a los hijos
  de grid y flex, y deja que el código haga scroll dentro de su bloque.

## Marca e imágenes

- Cada sitio tiene su marca (el anillo de cuatro colores de El Quantificador,
  la bombilla de LIDE, el "ND" de New Dimensions, el banner de píxeles de la
  página personal). Úsala tal cual, sin rediseñarla.
- Una página de proyecto puede tener una mascota propia, como el cóndor de
  leyes-ecuador-lean: SVG simple, dos o tres colores planos, que se lea bien a
  32 px y como favicon.
- Nada de ilustraciones genéricas de stock ni íconos decorativos en cada
  tarjeta.

## Antes de entregar

1. Busca mayúsculas, versalitas y letras espaciadas (regla principal).
2. Abre la página en el navegador a 1.280 px y a 375 px, en modo claro y
   oscuro. Toma capturas.
3. Revisa que la consola no tenga errores y que no haya desborde horizontal
   (`document.documentElement.scrollWidth` igual a `innerWidth`).
4. Confirma que cada fuente declarada se carga y se usa.
5. Lee los títulos y botones en voz alta: sentence case, tuteo, sin rayas
   largas, sin frases de venta.
