# boxscore — 非公式・個人用 MLB ボックススコア要点まとめ CLI · MCP · Agent Skill

[한국어](./README.md) | [English](./README.en.md) | **日本語** | [ภาษาไทย](./README.th.md) | [Tiếng Việt](./README.vi.md) | [Bahasa Indonesia](./README.id.md)

[![License: GPL v3](https://img.shields.io/badge/License-GPLv3-blue.svg)](./LICENSE)
[![CI & MCP Policy Guard](https://github.com/CMListerine/boxscore/actions/workflows/ci.yml/badge.svg)](https://github.com/CMListerine/boxscore/actions/workflows/ci.yml)

[toddrob99/MLB-StatsAPI](https://github.com/toddrob99/MLB-StatsAPI) を活用し、メジャーリーグ（MLB）のボックススコアおよびイニングスコアの事実数値データを自動分析して、**チーム別デイリー要点まとめ**を提供する**ローカル個人用** **CLI · MCP サーバー · Agent Skill** パッケージです。

> **出力言語に関するご案内**: 内蔵の CLI / Markdown 要約テンプレートは韓国語で生成されます（`--format json` / `output_format="json"` で構造化 JSON 取得も可能）。MCP サーバーや Agent Skill 経由で AI エージェントから利用すれば、日本語で自然なブリーフィングを作成できます。

---

## 主な機能

- **デイリー注目試合分析 (`daily`)**: サヨナラ勝ち、延長戦、逆転劇、乱打戦、完封／投手戦、マルチ本塁打、韓国人メジャーリーガー出場試合を自動スコア化し、注目度順に両チームの要点を整理します。
- **単一試合フル・ボックススコア (`game`)**: 打者・投手の全成績、イニング別ラインスコア、チーム別詳細要点、事実データに基づく得点経過タイムラインを提供します。
- **チーム別シーズンリキャップ (`team`)**: チーム略称（`LAD`, `SF`）、英語名（`Dodgers`）、韓国語名（`다저스`）、チーム ID（`119`）のいずれでも全 30 球団のシーズン成績、主力打者・投手 TOP 6、試合別要点タイムラインを取得できます。
- **選手成績（`player`）** 選手名または MLB ID でレギュラーシーズンとポストシーズンの成績を検索できます。`--recent N` で直近 1～15 試合の記録と直近 7・15 試合の集計を表示します。`--splits` ではポストシーズンを除き、対左・対右、ホーム・ビジター、得点圏、月別の成績を確認できます。
- **試合予定（`team --upcoming`）** 最大 5 試合の開始日時を韓国標準時（KST）で表示し、発表済みの両チームの予告先発や勝敗、防御率も確認できます。
- **ポストシーズン（`postseason`）** ワイルドカードからワールドシリーズまでの対戦カード、シリーズ戦績、各試合のスコアと `game_id` を一覧で確認できます。
- **韓国人メジャーリーガー（`koreans`）** 試合がない日も、登録選手全員の所属球団、シーズン成績、直近の出場記録を確認できます。
- **成績比較（`compare`）** 選手 2～4 人の成績を比較したり、2 球団の直接対決の勝敗や総得失点を調べたりできます。
- **チーム順位表 (`standings`)**: 地区別／ワイルドカード／全体統合順位（AL・NL フィルター対応）。
- **個人タイトル順位 (`leaders`)**: 打者（HR・AVG・RBI・OPS・H・SB など）／投手（ERA・W・SO・SV・WHIP・IP）部門別リーダーボード（単一部門フィルター対応）。
- **短期 TTL ローカルキャッシュ (`cache`)**: 重複リクエストを抑えるため、ユーザーキャッシュディレクトリ（`~/.cache/boxscore/mlb_cache.sqlite3`）に最大 24 時間の短期キャッシュのみ保持します。

---

## 動作要件

- Python 3.11 以上
- [`uv`](https://docs.astral.sh/uv/)（推奨）、または `pip` / `pipx`

---

## インストールとクイックスタート

### 1) インストール不要ですぐ実行（`uvx` 推奨）

```bash
# 当日（またはデフォルト試合日）の MLB 注目試合まとめ
uvx --from git+https://github.com/CMListerine/boxscore boxscore daily

# 韓国人メジャーリーガー出場試合のみ表示
uvx --from git+https://github.com/CMListerine/boxscore boxscore daily -k

# 特定球団の直近試合リキャップ（略称・英語名・韓国語名・ID 対応）
uvx --from git+https://github.com/CMListerine/boxscore boxscore team LAD
```

PyPI での 0.3.0 公開後は `uvx boxscore daily` で試合の要約を表示し、`uvx boxscore mcp` または `uvx --from boxscore boxscore-mcp` でサーバーを起動できます。[リリース手順（韓国語）](./docs/RELEASING.md)もご覧ください。

### 2) グローバル CLI としてインストール

```bash
# uv tool を使う場合
uv tool install git+https://github.com/CMListerine/boxscore

# またはリポジトリをクローンしてローカル導入
git clone https://github.com/CMListerine/boxscore.git
cd boxscore
uv venv .venv && uv pip install --python .venv/bin/python -e .
```

---

## CLI 使用例

レギュラーシーズンの開幕日までは、MLB の公式日程に基づき前シーズンの成績を表示します。年度は `--season` で指定できます。オープン戦を調べるには `daily`、`team`、`player`、`koreans`、`compare players`、`compare teams` に `--spring` を付けます。MCP では `game_type="S"` を指定します。

`--date` には MLB の試合日を指定します。韓国標準時（KST）の開始日時は翌日になることがあります。

```bash
# デフォルト試合日のデイリー要点まとめ（Markdown）
boxscore daily

# 指定日 + 注目試合 TOP 3 + JSON 出力
boxscore daily --date 2026-09-27 --top 3 --format json

# 韓国人メジャーリーガー出場試合のみ絞り込み
boxscore daily --date 2026-09-27 --korean-only

# 好きな球団と選手を先に表示
BOXSCORE_FAVORITE_TEAMS=LAD,SF BOXSCORE_FAVORITE_PLAYERS=660271,이정후 boxscore daily

# 単一試合のフル・ボックススコア＆得点経過（game_id は daily/team の結果から確認）
boxscore game 823164

# チーム別シーズン成績と 9 月の試合リキャップ
boxscore team SF --month 9 --limit 5
boxscore team Dodgers

# 選手別シーズン打撃・投手成績（レギュラーシーズン＋ポストシーズン）
boxscore player "Shohei Ohtani" --season 2026
boxscore player "Aaron Judge" --no-postseason

# 直近の出場記録と状況別成績
boxscore player "Shohei Ohtani" --recent 5
boxscore player 이정후 --recent 7 --splits

# ポストシーズン、今後の試合予定、オープン戦
boxscore postseason --season 2026
boxscore team LAD --upcoming --limit 3
boxscore daily --spring --date 2026-03-10

# 韓国人選手の近況と選手・球団の比較
boxscore koreans
boxscore compare players "Shohei Ohtani" "Aaron Judge"
boxscore compare teams LAD SF --season 2026

# チーム順位表（divisions / wildcard / overall / all）
boxscore standings --view divisions
boxscore standings --view wildcard --league NL

# 個人部門別順位（英語略称・韓国語名に対応）
boxscore leaders --group hitting --category HR --limit 10
boxscore leaders --group pitching --category ERA --league AL

# シーズンメタ情報および 30 球団略称・ID 一覧
boxscore meta

# ローカル短期キャッシュの確認およびクリア
boxscore cache stats
boxscore cache clear
```

---

## MCP サーバー設定（Antigravity, Claude Desktop, Cursor, Claude Code 等）

`boxscore` は標準の**ローカル stdio MCP サーバー**（`boxscore-mcp` または `boxscore mcp`）を提供します。お使いのクライアント設定ファイル（例：`~/.gemini/config/mcp_config.json`, `claude_desktop_config.json`, `.cursor/mcp.json`）に以下を追加してください。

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

ローカルにインストール済みの場合は `"command": "boxscore-mcp", "args": []` でさらに高速に起動できます。

### 提供される MCP ツール（すべて読み取り専用）

| ツール名 | 権限 | 説明 |
|---|---|---|
| `get_meta` | Read-Only | シーズン情報、デフォルト試合日、30 球団 ID・略称、注目選手一覧、利用規約案内 |
| `get_daily_summary` | Read-Only | 指定日（省略時はデフォルト日）の注目試合順、チーム別要点、スコアボード |
| `get_game_detail` | Read-Only | 単一試合のフル・ボックススコア、ラインスコア、チーム別要点、事実ベースの得点経過 |
| `get_standings` | Read-Only | 地区別／ワイルドカード／統合チーム順位（AL・NL フィルター対応） |
| `get_leaders` | Read-Only | 打者・投手の個人部門別リーダーボード（単一部門フィルター対応） |
| `get_team_recaps` | Read-Only | 球団成績と試合別の振り返り。`include_upcoming=true` で試合予定と予告先発を表示 |
| `get_player_stats` | Read-Only | 打撃・投手成績、直近の出場記録（`recent`）、状況別成績（`splits`） |
| `get_postseason` | Read-Only | 各ラウンドのシリーズ戦績、試合別スコアと ID |
| `get_koreans` | Read-Only | 登録した韓国人選手全員のシーズン成績と直近の出場記録 |
| `compare_players` | Read-Only | 名前または ID で指定した選手 2～4 人のシーズン成績を比較 |
| `compare_teams` | Read-Only | 2 球団の対戦成績、総得失点、直近 5 試合の結果 |

MCP プロンプト対応クライアントでは、`morning-briefing`（`date` は任意）でその日の試合、`korean-leaguers-report` で韓国人選手の近況を韓国語でまとめられます。

> **セキュリティに関する注意**: すべての MCP ツールに `read_only_hint=True` / `destructive_hint=False` アノテーションを設定しており、ローカル `stdio` 専用・Fail-Closed 入力検証・読み取り専用アクセスを徹底しています。詳細は [SECURITY.md](./SECURITY.md) をご覧ください。

---

## Agent Skill (`skills/boxscore/SKILL.md`)

本リポジトリには標準 Agent Skill（[skills/boxscore/SKILL.md](./skills/boxscore/SKILL.md)）が含まれています。

- **MCP + Skill 構成**: `boxscore` MCP サーバーが接続されていればツールを優先呼び出しし、定型ブリーフィング手順と MLBAM 規約順守ガイドに従って整理します。
- **CLI フォールバック**: MCP 未設定のコーディングエージェント環境では、`SKILL.md` に従い `boxscore` CLI（または `uvx`）を実行して同様に回答します。

### スキルのインストール例

```bash
# skills CLI を使用する場合
npx skills add CMListerine/boxscore

# またはエージェントのスキルフォルダへ直接コピー
cp -r skills/boxscore ~/.agents/skills/boxscore
```

---

## 環境変数（任意）

| 変数名 | デフォルト値 | 説明 |
|---|---|---|
| `BOXSCORE_SEASON_YEAR` | 自動 | シーズンの既定値を指定（2020～2035 年） |
| `BOXSCORE_FAVORITE_TEAMS` | 未設定 | `daily` で優先する球団をカンマ区切りで最大 10 球団まで指定（例 `LAD,SF`） |
| `BOXSCORE_FAVORITE_PLAYERS` | 未設定 | `daily` で優先する選手を MLB ID または登録済みの別名で最大 10 人まで指定（例 `660271,이정후`） |
| `BOXSCORE_CACHE_DIR` | `~/.cache/boxscore` *(Windows: `%LOCALAPPDATA%\boxscore\Cache`)* | ローカル短期 TTL SQLite キャッシュ保存先 |

---

## 開発・テスト・GitHub ガバナンス

```bash
uv venv .venv
uv pip install --python .venv/bin/python -e ".[dev]"
.venv/bin/pytest -v
uv build
```

- **自動 CI**: [.github/workflows/ci.yml](./.github/workflows/ci.yml) — Python 3.11〜3.13 テスト＆ビルド、stdio MCP ハンドシェイク検証、公開 MCP ポリシーガード（`stdout` 保護・危険呼び出し/禁止 URL チェック・バージョン同期）、`pip-audit`
- **ガバナンス文書**: [SECURITY.md](./SECURITY.md) · [CONTRIBUTING.md](./CONTRIBUTING.md) · [AGENTS.md](./AGENTS.md) · [CODE_OF_CONDUCT.md](./CODE_OF_CONDUCT.md)
- **MCP Registry マニフェスト**: [server.json](./server.json) (`io.github.CMListerine/boxscore`)

---

## ライセンスおよび利用範囲に関するご案内（重要）

- **オープンソースライセンス**: 本プロジェクトは **GNU General Public License v3.0 or later (GPL-3.0-or-later)** で配布されます。詳細は [LICENSE](./LICENSE) をご確認ください（GNU GPLv3 の `toddrob99/MLB-StatsAPI` を使用）。
- **非公式・非商用・個人利用限定**: 本プロジェクトは Major League Baseball（MLB）、MLB Advanced Media, L.P.（MLBAM）および各球団とは一切関係・提携・後援関係にありません。
- **MLB Stats API 利用規約の順守**:
  - MLBAM 規約（[copyright.txt](http://gdx.mlb.com/components/copyright.txt)）に従い、**個人・非商用・非大量（individual, non-commercial, non-bulk）**のローカル用途でのみ利用してください。
  - 商標権および著作権保護のため、**MLB 公式球団ロゴ（`mlbstatic.com`）**、**選手写真**、**MLBAM 英文実況テキスト（`description`）**は一切含めず、純粋な試合統計数値に基づく要約のみ生成します。
  - ローカルキャッシュ（`mlb_cache.sqlite3`）はデータの恒久保存を避けるため**最大 24 時間の短期 TTL** に制限し、並列リクエスト数も控えめ（最大 4）に制限しています。
  - 公開 Web サービスや商用運用を行う場合は、MLB 公式ライセンスデータベンダーとの別途契約が必要です。
