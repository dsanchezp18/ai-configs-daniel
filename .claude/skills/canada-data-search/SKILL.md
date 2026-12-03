---
name: canada-data-search
description: Find the right Canadian dataset for a question and pull the official values with a citation. Relies on the MapleStats MCP for every figure (Statistics Canada, Bank of Canada, CMHC, provincial agencies, city portals). Use when the user asks "is there data on", "find a StatCan table for", "where can I get Canadian data on", or needs a Canadian figure for a province or city.
argument-hint: "[topic] [geography] [period]"
allowed-tools: ["Read", "Grep", "Glob", "Skill", "ToolSearch"]
---

# Canada data search

## Rely on the MapleStats MCP

MapleStats is the source for every Canadian figure in this skill. Use it first, before web search, memory or a manual download.

- **Load the tools.** They are deferred. Load `plan_query`, `search_tools` and `call_tool` with ToolSearch. Search "maplestats". If that finds nothing, search "plan_query", because the server can be listed under an id instead of its name.
- **Run the inner tools through `call_tool`.** The tools that `plan_query` and `search_tools` name (`wds_`, `statcan_daily_`, Bank of Canada, CMHC, provincial portals) are not in the tool list. Calling one by its own name fails.
- **Take values from the MCP.** A table number is not an answer. Fetch the values and the citation the MCP returns.
- **If MapleStats fails.** Retry once. If it still fails, tell the user that MapleStats did not connect, so they can fix it. Do not use figures from memory or web snippets. Use the Statistics Canada website only if the user agrees, and say that the figures did not come through MapleStats.

## Steps

1. **Pin down the request.** Write down the measure, the unit, the geography (Canada, province, CMA, city), the period and the frequency. Ask only if one of these changes which table is right.
2. **Plan.** Call `plan_query` with the question in plain words. It lists the sources and the tools to call in order. Use `search_tools` instead when the need is narrow and has one source.
3. **Find the table.** Use the `wds_` tools to search Statistics Canada tables and read their metadata. For the latest figure, ask for the latest periods (`latest_n`, `last_n_observations`), not a date range you choose.
4. **Check the fit.** Before giving a value, read the table metadata and say:
   - what the series measures and its unit and scale;
   - whether it is seasonally adjusted;
   - the geography and the period it covers;
   - breaks, rebasing, or a terminated table that has a newer replacement.
   If two tables could answer the question, show both and say how they differ.
5. **Pull the values.** Use the vector or coordinate tools for a few series. Use `wds_get_full_table_download` for a whole table. Keep StatCan quality flags (E, F, x) next to their values.
6. **Report.** Give a short table: value, reference period, table number, vector, release date. Quote the citation the tool returns.
7. **Offer the code.** Offer an R script that pulls the same data, following `R Code Conventions.md` section 15: `cansim::get_cansim()` for tables, `cancensus::get_census()` for census profiles, as its own `00_download_<source>.R` step that caches to `data/raw/`. MapleStats `reproduce_code` can draft it. Write the script only if the user agrees.

## Where to look

| Need | Source |
|---|---|
| Labour, prices, GDP, trade, population | StatCan tables (`wds_`) |
| New release text and context | The Daily (`statcan_daily_`) |
| Interest rates, exchange rates | Bank of Canada |
| Rents, vacancy, housing starts | CMHC |
| Census profiles | Census tools, or `cancensus` in R |
| Alberta or other provincial series | The provincial portal that `plan_query` names |
| Survey microdata | Not in MapleStats. Point to the PUMF, or use `rtra-sas-queries` for RTRA |

## Rules

- Cite every figure with its table, vector and reference period.
- Do not take figures from search snippets. Use the values the tool returns.
- Do not combine series with different bases, units or adjustment without saying so.
- If no table fits, say so. Do not stretch a near match.
- To refresh numbers in an existing article, use `statcan-data-update` instead.
