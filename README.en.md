# boxscore — Unofficial Personal MLB Boxscore Recap CLI · MCP · Agent Skill

[한국어](./README.md) | **English** | [日本語](./README.ja.md) | [ภาษาไทย](./README.th.md) | [Tiếng Việt](./README.vi.md) | [Bahasa Indonesia](./README.id.md)

[![License: GPL v3](https://img.shields.io/badge/License-GPLv3-blue.svg)](./LICENSE)
[![CI & MCP Policy Guard](https://github.com/CMListerine/boxscore/actions/workflows/ci.yml/badge.svg)](https://github.com/CMListerine/boxscore/actions/workflows/ci.yml)

A **local, personal-use** **CLI · MCP server · Agent Skill** package powered by [toddrob99/MLB-StatsAPI](https://github.com/toddrob99/MLB-StatsAPI) that automatically analyzes Major League Baseball (MLB) boxscore and linescore statistics to generate **daily team recaps and key game highlights**.

> **Note on output language**: Built-in CLI/Markdown summary templates are written in Korean (with full structured JSON via `--format json` / `output_format="json"`). When connected to an AI client via MCP or Agent Skill, your assistant can present briefings in English or any language you prefer.

---

## Key Features

- **Daily Highlight & Issue Game Analysis (`daily`)**: Automatically scores and ranks notable games—walk-offs, extra innings, comebacks, slugfests, shutouts/pitchers' duels, multi-homer performances, and Korean MLB player appearances—with side-by-side team takeaways.
- **Full Game Boxscore (`game`)**: Complete batting/pitching boxscores, inning-by-inning linescores, detailed team takeaways, and fact-based scoring timelines (without republishing MLBAM play-by-play prose).
- **Team Season Recaps (`team`)**: Look up any of the 30 MLB clubs by abbreviation (`LAD`, `SF`), English name (`Dodgers`), Korean name (`다저스`), or team ID (`119`) for season stats, top 6 hitters/pitchers, and recent game-by-game recap timelines.
- **Player Season Stats (`player`)**: Fetch any MLB player's regular-season and postseason batting/pitching stats in a single hydrated API call by Korean name (`오타니`, `이정후`), English name (`Shohei Ohtani`), or MLB player ID (`660271`).
- **Team Standings (`standings`)**: Division, Wild Card, and overall standings with AL/NL league filters.
- **Individual Leaders (`leaders`)**: Hitting (`HR`, `AVG`, `RBI`, `OPS`, `H`, `SB`, etc.) and pitching (`ERA`, `W`, `SO`, `SV`, `WHIP`, `IP`) leaderboards with single-category filtering.
- **Short-TTL Local Cache (`cache`)**: Keeps a short-lived SQLite cache (max 24 hours) in your user cache directory (`~/.cache/boxscore/mlb_cache.sqlite3`) to minimize redundant API calls without permanent data archiving.

---

## Requirements

- Python 3.11+
- [`uv`](https://docs.astral.sh/uv/) (recommended), or `pip` / `pipx`

---

## Installation & Quick Start

### 1) Run immediately without installing (`uvx` recommended)

```bash
# Daily MLB issue games & scoreboard recap (auto-selects default game date)
uvx --from git+https://github.com/CMListerine/boxscore boxscore daily

# Filter games featuring Korean MLB players
uvx --from git+https://github.com/CMListerine/boxscore boxscore daily -k

# Recent team recaps (supports abbreviations, English/Korean names, or team IDs)
uvx --from git+https://github.com/CMListerine/boxscore boxscore team LAD
```

### 2) Install globally as a CLI tool

```bash
# Using uv tool
uv tool install git+https://github.com/CMListerine/boxscore

# Or clone locally
git clone https://github.com/CMListerine/boxscore.git
cd boxscore
uv venv .venv && uv pip install --python .venv/bin/python -e .
```

---

## CLI Usage Examples

```bash
# Daily recap for the default game date (Markdown)
boxscore daily

# Specific date + top 3 issue games + JSON output
boxscore daily --date 2026-09-27 --top 3 --format json

# Games featuring Korean MLB players only
boxscore daily --date 2026-09-27 --korean-only

# Full boxscore & scoring timeline for a single game (find game_id from daily/team output)
boxscore game 823164

# Team season profile & September game recaps
boxscore team SF --month 9 --limit 5
boxscore team Dodgers

# Individual player hitting & pitching stats (regular season + postseason)
boxscore player "Shohei Ohtani" --season 2026
boxscore player "Aaron Judge" --no-postseason

# Standings (divisions / wildcard / overall / all)
boxscore standings --view divisions
boxscore standings --view wildcard --league NL

# Individual leaders (supports English abbreviations and Korean labels)
boxscore leaders --group hitting --category HR --limit 10
boxscore leaders --group pitching --category ERA --league AL

# Season metadata & 30 MLB team abbreviations/IDs
boxscore meta

# Inspect or clear local short-TTL cache
boxscore cache stats
boxscore cache clear
```

---

## MCP Server Configuration (Antigravity, Claude Desktop, Cursor, Claude Code, etc.)

`boxscore` ships a standard **local stdio MCP server** (`boxscore-mcp` or `boxscore mcp`). Add the following to your MCP client configuration (e.g., `~/.gemini/config/mcp_config.json`, `claude_desktop_config.json`, `.cursor/mcp.json`):

```json
{
  "mcpServers": {
    "boxscore": {
      "command": "uvx",
      "args": [
        "--from",
        "git+https://github.com/CMListerine/boxscore",
        "boxscore-mcp"
      ]
    }
  }
}
```

If installed locally, you can launch it even faster with `"command": "boxscore-mcp", "args": []`.

### Available MCP Tools (All Read-Only)

| Tool | Access | Description |
|---|---|---|
| `get_meta` | Read-Only | Season metadata, default date, 30 team IDs/abbreviations, tracked Korean players, and legal notice |
| `get_daily_summary` | Read-Only | Ranked issue games, team takeaways, Korean player highlights, and full scoreboard for a date |
| `get_game_detail` | Read-Only | Full batting/pitching boxscore, linescore, team recaps, and fact-based scoring timeline |
| `get_standings` | Read-Only | Division, Wild Card, and overall standings (AL/NL filterable) |
| `get_leaders` | Read-Only | Hitting and pitching leaderboards (optional single-category filter) |
| `get_team_recaps` | Read-Only | Team season record, top 6 hitters/pitchers, and recent/monthly game recap timeline |
| `get_player_stats` | Read-Only | Player regular-season & postseason batting/pitching stats (Korean/English name or ID) |

> **Security Note**: Every MCP tool declares `read_only_hint=True` and `destructive_hint=False`, operates strictly over local `stdio`, enforces fail-closed input validation, and never writes outside the short-TTL cache DB. See [SECURITY.md](./SECURITY.md) for the full threat model and vulnerability reporting process.

---

## Agent Skill (`skills/boxscore/SKILL.md`)

This repository includes a standard Agent Skill ([skills/boxscore/SKILL.md](./skills/boxscore/SKILL.md)):

- **MCP + Skill**: Prefers connected `boxscore` MCP tools while applying structured briefing workflows and MLBAM compliance rules.
- **CLI Fallback**: In coding-agent environments without MCP configured, automatically runs the `boxscore` CLI (or `uvx`) to deliver the same briefing.

### Installing the Skill

```bash
# Via skills CLI
npx skills add CMListerine/boxscore

# Or copy directly into your agent skills directory
cp -r skills/boxscore ~/.agents/skills/boxscore
```

---

## Environment Variables (Optional)

| Variable | Default | Description |
|---|---|---|
| `BOXSCORE_SEASON_YEAR` | `2026` | Default MLB season year |
| `BOXSCORE_CACHE_DIR` | `~/.cache/boxscore` *(Windows: `%LOCALAPPDATA%\boxscore\Cache`)* | Directory for the local short-TTL SQLite cache |

---

## Development, Testing & GitHub Governance

```bash
uv venv .venv
uv pip install --python .venv/bin/python -e ".[dev]"
.venv/bin/pytest -v
```

- **Automated CI**: [.github/workflows/ci.yml](./.github/workflows/ci.yml) — Python 3.11–3.13 test/build matrix, stdio MCP handshake verification, public MCP policy guard (`stdout` hygiene, forbidden calls/URLs, version sync), and `pip-audit`
- **Governance & Policies**: [SECURITY.md](./SECURITY.md) · [CONTRIBUTING.md](./CONTRIBUTING.md) · [AGENTS.md](./AGENTS.md) · [CODE_OF_CONDUCT.md](./CODE_OF_CONDUCT.md)
- **MCP Registry Manifest**: [server.json](./server.json) (`io.github.CMListerine/boxscore`)

---

## License & Terms of Use (Important)

- **Open-Source License**: Distributed under the **GNU General Public License v3.0 or later (GPL-3.0-or-later)**. See [LICENSE](./LICENSE) for details (uses `toddrob99/MLB-StatsAPI`, licensed under GNU GPLv3).
- **Unofficial & Non-Commercial**: This project is an independent personal tool and is not affiliated with, endorsed by, or sponsored by Major League Baseball (MLB), MLB Advanced Media, L.P. (MLBAM), or any MLB club.
- **MLB Stats API Compliance**:
  - Per MLBAM terms ([copyright.txt](http://gdx.mlb.com/components/copyright.txt)), usage must remain **individual, non-commercial, and non-bulk** on your local machine.
  - To respect trademarks and copyrights, this project **never** includes official MLB team logos (`mlbstatic.com`), player headshots, or raw MLBAM English play-by-play descriptions—only structured summaries derived from factual game statistics.
  - Local caching (`mlb_cache.sqlite3`) is strictly capped at a **24-hour TTL** to prevent permanent archiving, and concurrency is conservatively bounded (`max_workers=4`).
  - Public web hosting or commercial use requires a separate commercial data license from an authorized MLB data vendor.
