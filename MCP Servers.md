# MCP servers

This file lists the MCP servers Daniel uses with Claude Code and Codex, how
each one is set up, and which skills depend on it.

A secret never goes in this repository. Passwords, tokens and `.env` files stay
on the local machine. Paths below use placeholders such as `<repos>` for the
folder that holds the cloned repositories.

## Servers in use

| Server | Type | Where it runs | What it is for |
|---|---|---|---|
| `maplestats` | HTTP | Hosted | Canadian open data with citations: Statistics Canada, Bank of Canada, CMHC and others. |
| `ecuador-datos` | stdio (Codex, Claude desktop app) | Local clone of EcuDataMCP | Ecuadorian official data: INEC, BCE, datos abiertos, SRI, SERCOP, IESS and others. |
| `ecuador-render` | HTTP (Claude) | Render, Oregon: `https://ecuador-mcp-lb0s.onrender.com/mcp` | Same server. Reaches the SRI, SERCOP, IG-EPN, CNE and the Cuenca CKAN. Hides the ANDA, Supercías and infoMIES tools. |
| EcuDataMCP (Bogotá) | Claude.ai connector | Oracle Cloud VM, Bogotá: `https://129-38-110-203.sslip.io/mcp` | Same server. Reaches ANDA, the census site, Supercías, EERSSA and INEVAL, and keeps the Supercías financials database on disk. Does not reach the SRI. Hides the SERCOP contract and infoMIES tools. |
| `supercias` | stdio | Local clone, started with `uv` | Companies: profile, financial statements, ranking, sector, corporate acts. |
| `sri-descargas` | stdio | Local clone with its own virtual environment | Downloads electronic invoices and withholdings from the SRI portal. |
| `stata-mcp` | HTTP | Local, port 4000 | Runs Stata commands. Stata and the Stata MCP server must already be running. |

`ecuador-datos`, `ecuador-render` and EcuDataMCP (Bogotá) are three copies of
one server. They run the same code but connect to the internet from different
places, and Ecuadorian sources block or allow a request depending on where it
comes from. The `ecuador-data-search` skill has the table of which copy reaches
which source. The Bogotá connector's tools show up with an id instead of a
name (`mcp__<id>__search_anda`).

Both hosted copies follow `main` of the fork `dsanchezp18/EcuDataMCP`, not
upstream. Render redeploys on each push to that branch. The Oracle VM needs
`git pull`, `uv sync --no-dev` and `sudo systemctl restart ecuador-mcp` over
SSH. `/health` on each URL shows the version, the commit and the hidden tools.

`sri-descargas` reads the RUC and password of each company from a `.env` file
in that company's folder. The server configuration holds no credential.

## Skills that depend on a server

| Skill | Server |
|---|---|
| `canada-data-search` | `maplestats` |
| `ecuador-data-search` | `ecuador-datos`, `ecuador-render`, EcuDataMCP (Bogotá), `supercias` |
| `sri-reportes` | `sri-descargas` |

No skill depends on `stata-mcp`. Use it directly when a do-file must be run.

## Claude Code configuration

Claude Code stores user-scope servers in `~/.claude.json`. Add a server with
`claude mcp add`. Use `--scope user` so the server is available in every
project.

Hosted servers:

```powershell
claude mcp add --scope user --transport http maplestats https://mcp.maplestats.danielstats.io/mcp
claude mcp add --scope user --transport http ecuador-render https://ecuador-mcp-lb0s.onrender.com/mcp
claude mcp add --scope user --transport http stata-mcp http://localhost:4000/mcp-streamable
```

Local servers. Replace the placeholders with the paths on the machine:

```powershell
claude mcp add --scope user supercias -- uv run --directory <repos>/supercias python main.py
claude mcp add --scope user sri-descargas -- <repos>/mcp-sri-descargas/.venv/Scripts/python.exe <repos>/mcp-sri-descargas/server.py
```

Check the result with `claude mcp list`.

## Codex configuration

Codex stores servers in `~/.codex/config.toml`:

```toml
[mcp_servers.ecuador-datos]
command = '<repos>\EcuDataMCP\.venv\Scripts\python.exe'
args = ['<repos>\EcuDataMCP\main.py', "--transport", "stdio"]

[mcp_servers.stata-mcp]
url = "http://localhost:4000/mcp-streamable"
```

The Codex app also adds `node_repl` itself. Do not edit it.

## Connectors

Claude.ai connectors belong to the account, not to this repository. These are
connected now:

- Google Drive, Gmail and Google Calendar;
- Outlook, Teams and SharePoint;
- Notion and Notion Calendar;
- Slack;
- Claude Docs and Claude Meetings;
- the MapleStats connector, which gives the same data as `maplestats`; and
- EcuDataMCP (Bogotá), the Oracle copy of EcuDataMCP, shared with the LIDE
  organization.

## Adding a new server

1. Find and check candidates with the `vet-mcp` skill. It installs nothing
   until Daniel agrees.
2. Test the server in a project-scoped `.mcp.json` first.
3. Move it to user scope only after it answers a question with a known answer.
4. Add a row to the table above, and name the skills that use it.

## Keeping this file current

This file describes the servers as they are now. When a server is added,
removed or moved, change this file in the same pull request.
