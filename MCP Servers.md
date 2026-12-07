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
| `ecuador-datos` | stdio (Codex) | Local clone of EcuDataMCP | Ecuadorian official data: INEC, BCE, datos abiertos, SRI, SERCOP, IESS and others. |
| `ecuador-render` | HTTP (Claude) | Hosted copy of the same server | Backup for `ecuador-datos`. |
| `supercias` | stdio | Local clone, started with `uv` | Companies: profile, financial statements, ranking, sector, corporate acts. |
| `sri-descargas` | stdio | Local clone with its own virtual environment | Downloads electronic invoices and withholdings from the SRI portal. |
| `stata-mcp` | HTTP | Local, port 4000 | Runs Stata commands. Stata and the Stata MCP server must already be running. |

`ecuador-datos` and `ecuador-render` are two copies of one server. Claude Code
is configured with the hosted copy. Codex is configured with the local copy.

`sri-descargas` reads the RUC and password of each company from a `.env` file
in that company's folder. The server configuration holds no credential.

## Skills that depend on a server

| Skill | Server |
|---|---|
| `canada-data-search` | `maplestats` |
| `ecuador-data-search` | `ecuador-datos`, `ecuador-render`, `supercias` |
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
- Claude Docs and Claude Meetings; and
- the MapleStats connector, which gives the same data as `maplestats`.

## Adding a new server

1. Find and check candidates with the `vet-mcp` skill. It installs nothing
   until Daniel agrees.
2. Test the server in a project-scoped `.mcp.json` first.
3. Move it to user scope only after it answers a question with a known answer.
4. Add a row to the table above, and name the skills that use it.

## Keeping this file current

This file describes the servers as they are now. When a server is added,
removed or moved, change this file in the same pull request.
