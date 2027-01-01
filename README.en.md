# boxscore — Unofficial Personal MLB Boxscore Recap CLI · MCP · Agent Skill

[한국어](./README.md) | **English** | [日本語](./README.ja.md) | [ภาษาไทย](./README.th.md) | [Tiếng Việt](./README.vi.md) | [Bahasa Indonesia](./README.id.md)

[![License: GPL v3](https://img.shields.io/badge/License-GPLv3-blue.svg)](./LICENSE)
[![CI & MCP Policy Guard](https://github.com/CMListerine/boxscore/actions/workflows/ci.yml/badge.svg)](https://github.com/CMListerine/boxscore/actions/workflows/ci.yml)

[PyPI](https://pypi.org/project/boxscore/) · [MCP Registry](https://registry.modelcontextprotocol.io/v0.1/servers/io.github.CMListerine%2Fboxscore/versions/latest) · [Latest release](https://github.com/CMListerine/boxscore/releases/latest)

A **local, personal-use** **CLI · MCP server · Agent Skill** package powered by [toddrob99/MLB-StatsAPI](https://github.com/toddrob99/MLB-StatsAPI) that automatically analyzes Major League Baseball (MLB) boxscore and linescore statistics to generate **daily team recaps and key game highlights**.

> **Note on output language**: Built-in CLI/Markdown summary templates are written in Korean (with full structured JSON via `--format json` / `output_format="json"`). When connected to an AI client via MCP or Agent Skill, your assistant can present briefings in English or any language you prefer.

---

## Key Features

- **Daily Highlight & Issue Game Analysis (`daily`)**: Automatically scores and ranks notable games—walk-offs, extra innings, comebacks, slugfests, shutouts/pitchers' duels, multi-homer performances, and Korean MLB player appearances—with side-by-side team takeaways.
- **Full Game Boxscore (`game`)**: Complete batting/pitching boxscores, inning-by-inning linescores, detailed team takeaways, and fact-based scoring timelines (without republishing MLBAM play-by-play prose).
- **Team Season Recaps (`team`)**: Look up any of the 30 MLB clubs by abbreviation (`LAD`, `SF`), English name (`Dodgers`), Korean name (`다저스`), or team ID (`119`) for season stats, top 6 hitters/pitchers, and recent game-by-game recap timelines.
- **Player stats (`player`)** Search by name or MLB ID for regular-season and postseason totals. `--recent N` adds 1–15 games and summaries of the last 7 and 15 appearances. `--splits` shows results by opponent handedness, home/away, runners in scoring position and month. It excludes postseason totals.
- **Upcoming games (`team --upcoming`)** Preview up to five games with start times in Korea Standard Time (KST), probable starters on both sides and their win–loss records and ERA when available.
- **Postseason (`postseason`)** Follow each series from the Wild Card round through the World Series. Use a `game_id` from the results to open the full boxscore.
- **Korean players (`koreans`)** Check the team, season stats and last appearance of every player on the watchlist, even on off days.
- **Comparisons (`compare`)** Compare 2–4 players side by side or check the head-to-head record of two teams, including runs scored and allowed.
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
uvx boxscore daily

# Filter games featuring Korean MLB players
uvx boxscore daily -k

# Recent team recaps (supports abbreviations, English/Korean names, or team IDs)
uvx boxscore team LAD
```

Run the local MCP server with `uvx boxscore mcp`. See the MCP server setup below for the client configuration.

If an older installed version runs, use `uvx boxscore@latest daily` to run the latest version from PyPI. You can also replace `boxscore` with `boxscore@latest` in the MCP arguments.

### 2) Install globally as a CLI tool

```bash
uv tool install boxscore
boxscore --version
```

---

## CLI Usage Examples

Season stats default to the previous season until MLB’s scheduled regular-season opener. `--season` overrides this choice. Use `--spring` on `daily`, `team`, `player`, `koreans`, `compare players` or `compare teams` for spring training. The equivalent MCP argument is `game_type="S"`.

`--date` follows MLB’s game date. The start time shown in KST may fall on the next day.

```bash
# Daily recap for the default game date (Markdown)
boxscore daily

# Specific date + top 3 issue games + JSON output
boxscore daily --date 2026-09-27 --top 3 --format json

# Games featuring Korean MLB players only
boxscore daily --date 2026-09-27 --korean-only

# Show your favorite teams and players first
BOXSCORE_FAVORITE_TEAMS=LAD,SF BOXSCORE_FAVORITE_PLAYERS=660271,이정후 boxscore daily

# Full boxscore & scoring timeline for a single game (find game_id from daily/team output)
boxscore game 823164

# Team season profile & September game recaps
boxscore team SF --month 9 --limit 5
boxscore team Dodgers

# Individual player hitting & pitching stats (regular season + postseason)
boxscore player "Shohei Ohtani" --season 2026
boxscore player "Aaron Judge" --no-postseason

# Recent appearances and situational splits
boxscore player "Shohei Ohtani" --recent 5
boxscore player 이정후 --recent 7 --splits

# Postseason, upcoming games and spring training
boxscore postseason --season 2026
boxscore team LAD --upcoming --limit 3
boxscore daily --spring --date 2026-03-10

# Korean player report and comparisons
boxscore koreans
boxscore compare players "Shohei Ohtani" "Aaron Judge"
boxscore compare teams LAD SF --season 2026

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
      "args": ["boxscore", "mcp"]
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
| `get_team_recaps` | Read-Only | Season profile and recent recaps, or previews with `include_upcoming=true` |
| `get_player_stats` | Read-Only | Batting and pitching totals, game logs (`recent`) and splits (`splits`) |
| `get_postseason` | Read-Only | Series records, game scores and IDs by round |
| `get_koreans` | Read-Only | Season stats and last appearances for tracked Korean players |
| `compare_players` | Read-Only | Season stats for 2–4 players by name or ID |
| `compare_teams` | Read-Only | Head-to-head record, runs for and against, and the five latest meetings |

Clients that support MCP prompts can request a daily briefing with `morning-briefing` (optional `date`) or a watchlist report with `korean-leaguers-report`. Both prompts request Korean summaries.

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
| `BOXSCORE_SEASON_YEAR` | Auto | Override the default season (2020–2035) |
| `BOXSCORE_FAVORITE_TEAMS` | Unset | Prioritize up to 10 teams in `daily`, separated by commas, e.g. `LAD,SF` |
| `BOXSCORE_FAVORITE_PLAYERS` | Unset | Prioritize up to 10 players in `daily` by MLB ID or known alias, e.g. `660271,이정후` |
| `BOXSCORE_CACHE_DIR` | `~/.cache/boxscore` *(Windows: `%LOCALAPPDATA%\boxscore\Cache`)* | Directory for the local short-TTL SQLite cache |

---

## Development, Testing & GitHub Governance

```bash
git clone https://github.com/CMListerine/boxscore.git
cd boxscore
uv venv .venv
uv pip install --python .venv/bin/python -e ".[dev]"
.venv/bin/pytest -v
uv build
```

Release maintainers can follow the [release guide in Korean](./docs/RELEASING.md).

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
