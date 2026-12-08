---
name: ecuador-data-search
description: Buscar el conjunto de datos correcto sobre Ecuador y traer los valores oficiales con su fuente. Se apoya en las tres copias de EcuDataMCP (ecuador-datos local, ecuador-render en Oregón y el conector de Bogotá) y en el MCP supercias para cada cifra (INEC, BCE, datosabiertos.gob.ec, Supercías, SRI, SERCOP, IESS, Ministerio del Trabajo, SIPA, CEPALSTAT y más), y sabe qué copia llega a cada fuente. Usar cuando pregunten "hay datos sobre", "dónde encuentro", "busca una base del INEC", o necesiten una cifra oficial de Ecuador, una provincia o un cantón.
argument-hint: "[tema] [territorio] [periodo]"
allowed-tools: ["Read", "Grep", "Glob", "Skill", "ToolSearch"]
---

# Búsqueda de datos de Ecuador

## Usar los MCP

Los MCP son la fuente de cada cifra de esta skill. Úsalos primero, antes de la web, la memoria o una descarga manual. Escribe las búsquedas en español.

Hay tres copias del mismo servidor, EcuDataMCP, y un MCP aparte para Supercías. Las tres copias tienen el mismo código, pero se conectan a internet desde lugares distintos. Muchas fuentes del Estado bloquean o dejan pasar según de dónde viene la conexión, así que una fuente que falla en una copia puede responder en otra.

| MCP | Dónde corre | Para qué |
|---|---|---|
| `ecuador-datos` | En esta computadora (stdio, clon local de EcuDataMCP). Sale por la conexión de Daniel en Canadá, o por la VPN si está prendida. | La copia por defecto. Ofrece todas las herramientas. Llega al SRI, INEC, BCE e infoMIES. |
| `ecuador-render` | Render, Oregón (EE. UU.): `https://ecuador-mcp-lb0s.onrender.com/mcp` | SRI, SERCOP, IG-EPN, CNE y el CKAN de Cuenca. No ofrece ANDA, Supercías ni infoMIES. |
| EcuDataMCP (Bogotá) | Oracle Cloud, Bogotá: `https://129-38-110-203.sslip.io/mcp` | ANDA (microdatos del INEC), `censoecuador.gob.ec`, las apps de Supercías, EERSSA e INEVAL. Guarda en disco la base de financieros de Supercías (2008-2025). No llega al SRI. No ofrece contratos de SERCOP ni infoMIES. |
| `supercias` | En esta computadora (stdio, repo `supercias`) | Compañías: perfil, estados financieros, ranking, sector, actos societarios. Más completo que las herramientas de compañías de EcuDataMCP. |

La copia de Bogotá es un conector de claude.ai. Sus herramientas no llevan nombre sino un id: `mcp__<id>__search_anda`. Se reconoce porque tiene `search_anda` y `get_financials`, pero no `search_contratos`. Una copia que aparece con un id y no tiene `search_anda` no es la de Bogotá.

### Qué copia usar

| Fuente | Primero | Si falla |
|---|---|---|
| SRI: RUC, catastro, archivos de ventas (`aggregate_csv`) | `ecuador-datos` | `ecuador-render`. Nunca Bogotá: el SRI no le responde. |
| Microdatos ANDA, `censoecuador.gob.ec` | Bogotá | `ecuador-datos` con la VPN con salida en Ecuador. Render no los ofrece. |
| Compañías, auditores, ranking | `supercias` | Bogotá. Render no los ofrece. |
| Contratos de SERCOP | `ecuador-render` | `ecuador-datos` con la VPN. Bogotá no los ofrece. |
| infoMIES | `ecuador-datos` | Ninguna copia hospedada la ofrece: solo responde a una IP residencial. |
| CKAN de Cuenca (`source="cuenca"`) | `ecuador-render` | Ni Bogotá ni la conexión de Canadá llegan. |
| IG-EPN, CNE | `ecuador-render` | `ecuador-datos`. |
| `datosabiertos.gob.ec` | Ninguna copia llega hoy (ver "Problemas conocidos"). | |
| INEC publicado, BCE, CEPALSTAT, SIPA, SUT, clima, sismos y el resto | `ecuador-datos` | `ecuador-render`, luego Bogotá. |

La tabla sale de pruebas de noviembre y diciembre de 2026. El alcance cambia. Si una copia responde donde la tabla dice que no, usa el resultado y díselo al usuario.

### Reglas para los MCP

- **Cargar las herramientas.** Son diferidas. Cárgalas con ToolSearch: busca "ecuador-datos", "ecuador-render" o "supercias". Para la copia de Bogotá busca el nombre de una herramienta, por ejemplo "search_anda", y toma la que aparece con id.
- **Leer el error.** Un 403, un timeout, un `ReadError` o "rechazó la conexión" casi siempre es un bloqueo por origen, no una falla del MCP. Prueba la copia siguiente de la tabla antes de concluir que la fuente está caída.
- **Si falta una herramienta.** Cada copia oculta las herramientas de fuentes que no le responden. Si no está en una copia, búscala en otra.
- **Render duerme.** Tras unos 15 minutos sin uso, la primera llamada a `ecuador-render` puede tardar cerca de un minuto. Reintenta una vez antes de cambiar de copia.
- **Tomar los valores del MCP.** Un enlace o un nombre de archivo no es una respuesta. Trae los valores con las herramientas de datos, o lee el archivo con `preview_resource_data`, `read_pdf` o `read_zip_member`.
- **Si todas fallan.** Dile al usuario qué fuente falló y qué copias probaste. No uses cifras de memoria ni de fragmentos web. Usa el sitio de la institución solo si el usuario acepta, y di que la cifra no vino del MCP.
- **Cuál copia respondió.** Al reportar, di de qué copia salió la cifra si no fue `ecuador-datos`.
- `sri-descargas` no es para esta skill. Sirve para descargar comprobantes electrónicos, no datos.

## Pasos

1. **Precisar el pedido.** Anota la medida, la unidad, el territorio (nacional, urbano/rural, provincia, cantón), el periodo y la frecuencia. Pregunta solo si uno de estos datos cambia qué fuente es la correcta.
2. **Buscar.** Si no sabes qué fuente usar, empieza con `search_ecuador`. Si ya sabes la institución, ve directo a su herramienta (tabla abajo) y a la copia que le llega (tabla de arriba).
3. **Revisar que sirva.** Antes de dar un valor, di:
   - qué mide la serie, su unidad y su escala;
   - el periodo y el territorio que cubre, y el nivel de representatividad de la encuesta;
   - cambios de metodología o de marco muestral (por ejemplo, ENEMDU antes y después de 2020, o nuevo año base de cuentas nacionales).
   Si dos fuentes responden la pregunta, muestra ambas y di en qué difieren.
4. **Traer los valores.** Usa la herramienta que devuelve datos (`get_indicador_bce`, `query_resource_data`, `get_bce_iem_table`, `query_sut_indicador`). Si la herramienta solo devuelve enlaces, usa `preview_resource_data`, `read_pdf` o `read_zip_member` (tope de 5 MB).
5. **Reportar.** Da una tabla corta: valor, periodo, institución, nombre del archivo o indicador, y enlace a la fuente oficial.
6. **Ofrecer el código.** Ofrece un script de R que descargue lo mismo, según la sección 15 de `R Code Conventions.md`: `download.file()` contra la URL estable del portal, como paso propio `00_download_<fuente>.R`, guardado de inmediato en `data/raw/`. Para microdatos del INEC, guarda también el diccionario de variables. Escribe el script solo si el usuario acepta. Para archivos de más de 5 MB, `get_download_script` arma el script.

## Dónde buscar

| Necesidad | Herramientas |
|---|---|
| Empleo, pobreza, precios, censo (cifras publicadas) | `search_inec_estadisticas`, `get_inec_estadistica_files`, `search_inec_publicaciones`, `search_biinec_extras` |
| Microdatos de encuestas (ENEMDU, ENIGHUR, ENSANUT, Censo) | `search_anda`, `get_anda_survey_info`, `get_anda_materiales`, `download_anda_microdata` (copia de Bogotá) |
| Cuentas nacionales, sector externo, monetario, tasas | `search_indicadores_bce`, `get_indicador_bce`, `get_bce_indicador_diario`, `search_bce_iem`, `get_bce_iem_table` |
| Datos abiertos del Estado | `search_datasets`, `list_dataset_resources`, `query_resource_data` |
| Empresas y estados financieros | MCP `supercias`: `search_companias`, `get_audit_profile`, `get_financials`, `get_sector_benchmark`, `search_ranking` |
| Contribuyentes | `search_sri_ruc`, `get_sri_ruc_info` (`ecuador-datos` o `ecuador-render`) |
| Compras públicas | `search_contratos`, `get_contrato_info`, `get_resumen_compras` (`ecuador-render`) |
| Empleo formal y salarios (Ministerio del Trabajo, IESS) | `query_sut_indicador`, `get_sut_indicador_schema`, `get_iess_archivos` |
| Agro | `get_sipa_resumen_indicadores` |
| Electricidad | `get_cenace_boletin`, `get_cenace_tablero`, `get_arconel_reporte` |
| Comparación regional | `search_cepalstat_indicadores`, `get_cepalstat_indicador`, `get_serie_internacional` |
| Mapas y códigos de provincia, cantón y parroquia | `search_capas_geo`, `get_capa_geo_datos`, `lookup_ubicacion` |
| Clima, sismos, riesgos | `get_clima_nasa_power`, `get_tiempo_inamhi`, `search_sismos`, `search_eventos_riesgo` |

## Problemas conocidos

- **datosabiertos.gob.ec responde 403 a las tres copias.** Probado el 2026-12-08, también desde Bogotá. Prueba los portales `iadb`, `cuenca` y `latacunga` con el parámetro `source`, o pide al usuario que prenda la VPN con salida en Ecuador y usa `ecuador-datos`. Si nada funciona, dilo y da el enlace oficial.
- **Algunas fuentes no responden a tiempo** (por ejemplo, SERCOP). Reintenta una vez, prueba otra copia y luego dilo.
- Si una herramienta da un resultado raro o contradice la fuente oficial en todas las copias, ofrece redactar un reporte para el repositorio del MCP. No lo publiques sin confirmación.

## Reglas

- Cita cada cifra con institución, archivo o indicador, y periodo.
- No tomes cifras de fragmentos de búsqueda. Usa los valores que devuelve la herramienta o el archivo oficial.
- No reportes promedios simples de microdatos como cifras poblacionales. Usa el factor de expansión y el diseño muestral.
- Usa códigos DPA del INEC para unir provincias y cantones, no nombres.
- Si ninguna fuente sirve, dilo. No estires una fuente parecida.
