# ceo-dashboard-mcp

An MCP server I wrote in 2025 to run my day from Claude Desktop. My dashboard is a git repo of markdown files (a TODO list, goals, course tracker), and this server gives Claude a small set of commands over it.

## Commands

| Tool | What it does |
|---|---|
| `help` | Lists the commands |
| `status` | Current focus, goals, top open TODOs and counts |
| `todo [filter]` | TODOs: `current`, `next`, `high`, `all` |
| `focus [area]` | Sets or shows the current focus |
| `report [type]` | `daily`, `weekly` or `courses` report |
| `quick [action]` | Short lookups defined in `quick.json` |
| `optimize [project]` | File count and last update for a folder in the dashboard |
| `sync [message]` | `git add`, commit and push the dashboard |

TODOs are lines in `TODO.md` that contain `TODO-`; status comes from the markers (`⬜` not started, `🔄` in progress, `✅` done, `🔥` high priority).

## Dashboard layout

```
~/dashboard/
  TODO.md
  goals.md        # shown in status
  courses.md      # shown by report courses
  quick.json      # {"deadlines": "...", "grades": "..."}
```

## Run it

```bash
python3 -m venv .venv && .venv/bin/pip install -r requirements.txt
DASHBOARD_DIR=~/dashboard .venv/bin/python server.py
```

Claude Desktop config:

```json
{
  "mcpServers": {
    "ceo-dashboard": {
      "command": "/path/to/.venv/bin/python",
      "args": ["/path/to/server.py"],
      "env": { "DASHBOARD_DIR": "/path/to/dashboard" }
    }
  }
}
```
