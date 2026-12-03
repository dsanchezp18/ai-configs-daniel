---
name: ecuador-data-search
description: Buscar el conjunto de datos correcto sobre Ecuador y traer los valores oficiales con su fuente. Se apoya en los MCP ecuador-datos y supercias para cada cifra (INEC, BCE, datosabiertos.gob.ec, Supercías, SRI, SERCOP, IESS, Ministerio del Trabajo, SIPA, CEPALSTAT y más). Usar cuando pregunten "hay datos sobre", "dónde encuentro", "busca una base del INEC", o necesiten una cifra oficial de Ecuador, una provincia o un cantón.
argument-hint: "[tema] [territorio] [periodo]"
allowed-tools: ["Read", "Grep", "Glob", "Skill", "ToolSearch"]
---

# Búsqueda de datos de Ecuador

## Usar los MCP

Los MCP son la fuente de cada cifra de esta skill. Úsalos primero, antes de la web, la memoria o una descarga manual. Escribe las búsquedas en español.

| MCP | Para qué |
|---|---|
| `ecuador-datos` | El principal. INEC, BCE, datos abiertos, SRI, SERCOP, IESS, Ministerio del Trabajo y las demás fuentes de la tabla de abajo. |
| `ecuador-render` | Otra copia del mismo servidor. Úsala si `ecuador-datos` no responde o una fuente le da error. Puede aparecer también con un id en lugar del nombre. |
| `supercias` | Compañías: perfil, estados financieros, ranking, sector, actos societarios. Más completo que las herramientas de compañías de `ecuador-datos`. |

- **Cargar las herramientas.** Son diferidas. Cárgalas con ToolSearch (busca "ecuador-datos" o "supercias").
- **Tomar los valores del MCP.** Un enlace o un nombre de archivo no es una respuesta. Trae los valores con las herramientas de datos, o lee el archivo con `preview_resource_data`, `read_pdf` o `read_zip_member`.
- **Si un MCP falla.** Reintenta una vez y prueba la otra copia. Si sigue fallando, dile al usuario qué MCP o qué fuente falló. No uses cifras de memoria ni de fragmentos web. Usa el sitio de la institución solo si el usuario acepta, y di que la cifra no vino del MCP.
- `sri-descargas` no es para esta skill. Sirve para descargar comprobantes electrónicos, no datos.

## Pasos

1. **Precisar el pedido.** Anota la medida, la unidad, el territorio (nacional, urbano/rural, provincia, cantón), el periodo y la frecuencia. Pregunta solo si uno de estos datos cambia qué fuente es la correcta.
2. **Buscar.** Si no sabes qué fuente usar, empieza con `search_ecuador`. Si ya sabes la institución, ve directo a su herramienta (tabla abajo).
3. **Revisar que sirva.** Antes de dar un valor, di:
   - qué mide la serie, su unidad y su escala;
   - el periodo y el territorio que cubre, y el nivel de representatividad de la encuesta;
   - cambios de metodología o de marco muestral (por ejemplo, ENEMDU antes y después de 2020, o nuevo año base de cuentas nacionales).
   Si dos fuentes responden la pregunta, muestra ambas y di en qué difieren.
4. **Traer los valores.** Usa la herramienta que devuelve datos (`get_indicador_bce`, `query_resource_data`, `get_bce_iem_table`, `query_sut_indicador`). Si la herramienta solo devuelve enlaces, usa `preview_resource_data`, `read_pdf` o `read_zip_member` (tope de 5 MB).
5. **Reportar.** Da una tabla corta: valor, periodo, institución, nombre del archivo o indicador, y enlace a la fuente oficial.
6. **Ofrecer el código.** Ofrece un script de R que descargue lo mismo, según la sección 15 de `R Code Conventions.md`: `download.file()` contra la URL estable del portal, como paso propio `00_download_<fuente>.R`, guardado de inmediato en `data/raw/`. Para microdatos del INEC, guarda también el diccionario de variables. Escribe el script solo si el usuario acepta.

## Dónde buscar

| Necesidad | Herramientas |
|---|---|
| Empleo, pobreza, precios, censo (cifras publicadas) | `search_inec_estadisticas`, `get_inec_estadistica_files`, `search_inec_publicaciones`, `search_biinec_extras` |
| Microdatos de encuestas (ENEMDU, ENIGHUR, ENSANUT, Censo) | `search_anda`, `get_anda_survey_info`, `get_anda_materiales`, `download_anda_microdata` |
| Cuentas nacionales, sector externo, monetario, tasas | `search_indicadores_bce`, `get_indicador_bce`, `get_bce_indicador_diario`, `search_bce_iem`, `get_bce_iem_table` |
| Datos abiertos del Estado | `search_datasets`, `list_dataset_resources`, `query_resource_data` |
| Empresas y estados financieros | MCP `supercias`: `search_companias`, `get_audit_profile`, `get_financials`, `get_sector_benchmark`, `search_ranking` |
| Contribuyentes | `search_sri_ruc`, `get_sri_ruc_info` |
| Compras públicas | `search_contratos`, `get_contrato_info`, `get_resumen_compras` |
| Empleo formal y salarios (Ministerio del Trabajo, IESS) | `query_sut_indicador`, `get_sut_indicador_schema`, `get_iess_archivos` |
| Agro | `get_sipa_resumen_indicadores` |
| Electricidad | `get_cenace_boletin`, `get_cenace_tablero`, `get_arconel_reporte` |
| Comparación regional | `search_cepalstat_indicadores`, `get_cepalstat_indicador`, `get_serie_internacional` |
| Mapas y códigos de provincia, cantón y parroquia | `search_capas_geo`, `get_capa_geo_datos`, `lookup_ubicacion` |
| Clima, sismos, riesgos | `get_clima_nasa_power`, `get_tiempo_inamhi`, `search_sismos`, `search_eventos_riesgo` |

## Problemas conocidos

- **datosabiertos.gob.ec responde 403 desde fuera de Latinoamérica.** Desde Canadá suele pasar. Prueba `ecuador-render`, una VPN con salida en la región, o los portales `iadb`, `cuenca` y `latacunga` con el parámetro `source`. Si nada funciona, dilo y da el enlace oficial.
- **Algunas fuentes no responden a tiempo** (por ejemplo, SERCOP). Reintenta una vez y luego dilo.
- Si una herramienta da un resultado raro o contradice la fuente oficial, ofrece redactar un reporte para el repositorio del MCP. No lo publiques sin confirmación.

## Reglas

- Cita cada cifra con institución, archivo o indicador, y periodo.
- No tomes cifras de fragmentos de búsqueda. Usa los valores que devuelve la herramienta o el archivo oficial.
- No reportes promedios simples de microdatos como cifras poblacionales. Usa el factor de expansión y el diseño muestral.
- Usa códigos DPA del INEC para unir provincias y cantones, no nombres.
- Si ninguna fuente sirve, dilo. No estires una fuente parecida.
