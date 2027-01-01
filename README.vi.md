# boxscore — CLI · MCP · Agent Skill Tóm tắt Boxscore MLB Cá nhân (Không chính thức)

[한국어](./README.md) | [English](./README.en.md) | [日本語](./README.ja.md) | [ภาษาไทย](./README.th.md) | **Tiếng Việt** | [Bahasa Indonesia](./README.id.md)

[![License: GPL v3](https://img.shields.io/badge/License-GPLv3-blue.svg)](./LICENSE)
[![CI & MCP Policy Guard](https://github.com/CMListerine/boxscore/actions/workflows/ci.yml/badge.svg)](https://github.com/CMListerine/boxscore/actions/workflows/ci.yml)

[PyPI](https://pypi.org/project/boxscore/) · [MCP Registry](https://registry.modelcontextprotocol.io/v0.1/servers/io.github.CMListerine%2Fboxscore/versions/latest) · [Bản phát hành mới nhất](https://github.com/CMListerine/boxscore/releases/latest)

Gói **CLI · MCP Server · Agent Skill chạy cục bộ dành cho cá nhân** sử dụng [toddrob99/MLB-StatsAPI](https://github.com/toddrob99/MLB-StatsAPI) để tự động phân tích số liệu Boxscore và điểm từng hiệp (Linescore) của Giải Bóng chày Nhà nghề Mỹ (MLB), tạo **bản tóm tắt điểm nhấn hàng ngày theo từng đội**.

> **Lưu ý về ngôn ngữ đầu ra**: Mẫu tóm tắt Markdown tích hợp sẵn trong CLI xuất kết quả bằng tiếng Hàn (hỗ trợ xuất JSON đầy đủ qua `--format json` / `output_format="json"`). Khi kết nối qua MCP Server hoặc Agent Skill, trợ lý AI có thể tổng hợp và trình bày bản tin hoàn toàn bằng tiếng Việt theo yêu cầu của bạn.

---

## Tính năng chính

- **Phân tích trận cầu tâm điểm hàng ngày (`daily`)**: Tự động chấm điểm và xếp hạng các trận đáng chú ý—walk-off, hiệp phụ (extra innings), lội ngược dòng, mưa điểm số, trận giữ sạch lưới/đấu tay đôi giữa các pitcher, nhiều home run và các trận có cầu thủ Hàn Quốc thi đấu—kèm tóm tắt riêng cho cả hai đội.
- **Boxscore chi tiết từng trận (`game`)**: Bảng thống kê đầy đủ batter/pitcher, điểm từng hiệp, tóm tắt chi tiết hai đội và dòng thời gian ghi điểm dựa trên số liệu thực tế (không đăng lại văn bản tường thuật tiếng Anh của MLBAM).
- **Tổng hợp mùa giải theo đội (`team`)**: Tra cứu toàn bộ 30 đội MLB bằng mã viết tắt (`LAD`, `SF`), tên tiếng Anh (`Dodgers`), tên tiếng Hàn (`다저스`) hoặc Team ID (`119`) để xem thành tích mùa giải, TOP 6 batter/pitcher nổi bật và chuỗi tóm tắt các trận gần đây.
- **Thống kê cầu thủ (`player`)** Tra cứu bằng tên hoặc mã MLB để xem thành tích mùa chính và vòng play-off. Dùng `--recent N` để xem nhật ký 1–15 trận gần nhất và số liệu tổng hợp của 7 và 15 trận gần nhất. `--splits` phân tích theo tay thuận của đối thủ, sân nhà và sân khách, tình huống có người chạy ở chốt hai hoặc ba và từng tháng. Tùy chọn này loại trừ vòng play-off.
- **Lịch thi đấu (`team --upcoming`)** Xem tối đa 5 trận sắp tới theo giờ Hàn Quốc (KST), các pitcher dự kiến ném mở màn cho hai đội, số trận thắng, thua và ERA khi có dữ liệu.
- **Vòng play-off (`postseason`)** Theo dõi các cặp đấu, kết quả từng loạt trận, tỷ số và `game_id` từng trận từ Wild Card đến World Series.
- **Cầu thủ Hàn Quốc (`koreans`)** Xem đội bóng, thống kê mùa giải và lần ra sân gần nhất của từng cầu thủ trong danh sách theo dõi, kể cả vào ngày nghỉ.
- **So sánh (`compare`)** Đặt thành tích của 2–4 cầu thủ cạnh nhau hoặc xem lịch sử đối đầu giữa hai đội, bao gồm số điểm ghi được và số điểm để đối phương ghi.
- **Bảng xếp hạng đội (`standings`)**: Xếp hạng theo khu vực (Division), Wild Card và bảng tổng sắp (hỗ trợ lọc AL/NL).
- **Bảng xếp hạng cá nhân (`leaders`)**: Dẫn đầu các chỉ số batter (`HR`, `AVG`, `RBI`, `OPS`, `H`, `SB`, v.v.) và pitcher (`ERA`, `W`, `SO`, `SV`, `WHIP`, `IP`), hỗ trợ lọc từng hạng mục riêng lẻ.
- **Bộ nhớ đệm cục bộ TTL ngắn (`cache`)**: Lưu cache SQLite ngắn hạn (tối đa 24 giờ) tại thư mục cache người dùng (`~/.cache/boxscore/mlb_cache.sqlite3`) nhằm giảm gọi API trùng lặp mà không lưu trữ dữ liệu vĩnh viễn.

---

## Yêu cầu hệ thống

- Python 3.11 trở lên
- [`uv`](https://docs.astral.sh/uv/) (khuyến nghị), hoặc `pip` / `pipx`

---

## Cài đặt & Bắt đầu nhanh

### 1) Chạy ngay không cần cài đặt (khuyến nghị `uvx`)

```bash
# Tóm tắt các trận MLB tâm điểm & bảng tỷ số theo ngày mặc định
uvx boxscore daily

# Chỉ lọc các trận có cầu thủ Hàn Quốc thi đấu
uvx boxscore daily -k

# Tóm tắt các trận gần đây của một đội (hỗ trợ mã đội, tên Anh/Hàn, ID)
uvx boxscore team LAD
```

Chạy máy chủ MCP cục bộ bằng `uvx boxscore mcp`. Xem mục cấu hình máy chủ MCP bên dưới để thiết lập ứng dụng khách.

Nếu lệnh chạy phiên bản cũ đã cài đặt, hãy dùng `uvx boxscore@latest daily` để chạy phiên bản mới nhất từ PyPI. Bạn cũng có thể đổi đối số `boxscore` thành `boxscore@latest` trong cấu hình MCP.

### 2) Cài đặt CLI toàn cục

```bash
uv tool install boxscore
boxscore --version
```

---

## Ví dụ sử dụng CLI

Trước ngày khai mạc mùa chính theo lịch MLB, hệ thống mặc định hiển thị số liệu mùa trước. Dùng `--season` để chọn năm. Để xem các trận tập huấn mùa xuân, thêm `--spring` vào `daily`, `team`, `player`, `koreans`, `compare players` hoặc `compare teams`. Với MCP, hãy đặt `game_type="S"`.

`--date` dùng ngày thi đấu theo lịch MLB. Giờ bắt đầu hiển thị theo KST có thể rơi vào ngày hôm sau.

```bash
# Tóm tắt ngày thi đấu mặc định (Markdown)
boxscore daily

# Ngày cụ thể + TOP 3 trận tâm điểm + định dạng JSON
boxscore daily --date 2026-09-27 --top 3 --format json

# Chỉ hiển thị trận có cầu thủ Hàn Quốc thi đấu
boxscore daily --date 2026-09-27 --korean-only

# Ưu tiên đội và cầu thủ yêu thích
BOXSCORE_FAVORITE_TEAMS=LAD,SF BOXSCORE_FAVORITE_PLAYERS=660271,이정후 boxscore daily

# Boxscore chi tiết & diễn biến ghi điểm của một trận (lấy game_id từ kết quả daily/team)
boxscore game 823164

# Thành tích mùa giải và tóm tắt các trận tháng 9 của một đội
boxscore team SF --month 9 --limit 5
boxscore team Dodgers

# Thống kê batter & pitcher theo mùa của một cầu thủ (mùa chính + postseason)
boxscore player "Shohei Ohtani" --season 2026
boxscore player "Aaron Judge" --no-postseason

# Nhật ký thi đấu gần đây và thống kê theo tình huống
boxscore player "Shohei Ohtani" --recent 5
boxscore player 이정후 --recent 7 --splits

# Vòng play-off, lịch sắp tới và các trận tập huấn mùa xuân
boxscore postseason --season 2026
boxscore team LAD --upcoming --limit 3
boxscore daily --spring --date 2026-03-10

# Báo cáo cầu thủ Hàn Quốc và so sánh thành tích
boxscore koreans
boxscore compare players "Shohei Ohtani" "Aaron Judge"
boxscore compare teams LAD SF --season 2026

# Bảng xếp hạng (divisions / wildcard / overall / all)
boxscore standings --view divisions
boxscore standings --view wildcard --league NL

# Bảng xếp hạng cá nhân (hỗ trợ viết tắt tiếng Anh và tên tiếng Hàn)
boxscore leaders --group hitting --category HR --limit 10
boxscore leaders --group pitching --category ERA --league AL

# Thông tin mùa giải & danh sách mã/ID của 30 đội MLB
boxscore meta

# Xem trạng thái hoặc xóa cache cục bộ
boxscore cache stats
boxscore cache clear
```

---

## Cấu hình MCP Server (Antigravity, Claude Desktop, Cursor, Claude Code, v.v.)

`boxscore` cung cấp **MCP Server chuẩn qua `stdio` cục bộ** (`boxscore-mcp` hoặc `boxscore mcp`). Thêm cấu hình sau vào tệp thiết lập MCP của ứng dụng (ví dụ: `~/.gemini/config/mcp_config.json`, `claude_desktop_config.json`, `.cursor/mcp.json`):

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

Nếu đã cài đặt cục bộ, bạn có thể dùng `"command": "boxscore-mcp", "args": []` để khởi chạy nhanh hơn.

### Các công cụ MCP được cung cấp (Toàn bộ chỉ đọc — Read-Only)

| Tên công cụ | Quyền | Mô tả |
|---|---|---|
| `get_meta` | Read-Only | Thông tin mùa giải, ngày mặc định, danh sách 30 đội (ID/mã), danh sách cầu thủ theo dõi & lưu ý pháp lý |
| `get_daily_summary` | Read-Only | Xếp hạng trận tâm điểm, tóm tắt theo đội, điểm nhấn và bảng tỷ số toàn bộ trận trong ngày |
| `get_game_detail` | Read-Only | Boxscore đầy đủ batter/pitcher, điểm từng hiệp, tóm tắt hai đội và dòng thời gian ghi điểm |
| `get_standings` | Read-Only | Bảng xếp hạng theo khu vực, Wild Card và tổng sắp (lọc AL/NL) |
| `get_leaders` | Read-Only | Bảng xếp hạng chỉ số cá nhân batter và pitcher (hỗ trợ lọc một chỉ số) |
| `get_team_recaps` | Read-Only | Thành tích của đội và tóm tắt trận đã đấu. Dùng `include_upcoming=true` để xem lịch đấu và pitcher dự kiến |
| `get_player_stats` | Read-Only | Thống kê đánh và ném bóng, nhật ký trận gần đây (`recent`) và từng tình huống (`splits`) |
| `get_postseason` | Read-Only | Kết quả từng loạt trận, tỷ số và mã trận đấu theo vòng |
| `get_koreans` | Read-Only | Thống kê mùa giải và lần ra sân gần nhất của các cầu thủ Hàn Quốc được theo dõi |
| `compare_players` | Read-Only | So sánh 2–4 cầu thủ theo tên hoặc mã MLB |
| `compare_teams` | Read-Only | Thành tích đối đầu của hai đội, số điểm hai bên ghi được và 5 lần gặp nhau gần nhất |

Nếu ứng dụng hỗ trợ lời nhắc MCP, dùng `morning-briefing` để xem bản tin hằng ngày (có thể chỉ định `date`) hoặc `korean-leaguers-report` để xem báo cáo cầu thủ Hàn Quốc. Cả hai lời nhắc đều yêu cầu trợ lý tóm tắt bằng tiếng Hàn.

> **Lưu ý bảo mật**: Mọi công cụ MCP đều gắn `read_only_hint=True` và `destructive_hint=False`, chỉ chạy qua `stdio` cục bộ, kiểm tra đầu vào nghiêm ngặt theo nguyên tắc Fail-Closed và không ghi tệp nào ngoài DB cache TTL ngắn. Xem chi tiết mô hình bảo mật tại [SECURITY.md](./SECURITY.md).

---

## Agent Skill (`skills/boxscore/SKILL.md`)

Kho lưu trữ bao gồm Agent Skill chuẩn ([skills/boxscore/SKILL.md](./skills/boxscore/SKILL.md)):

- **Kết hợp MCP + Skill**: Ưu tiên gọi trực tiếp các công cụ từ `boxscore` MCP Server, kết hợp quy trình tổng hợp bản tin và quy tắc tuân thủ MLBAM.
- **Dự phòng CLI**: Trong các môi trường Coding Agent chưa cấu hình MCP, kỹ năng sẽ tự động chạy `boxscore` CLI (hoặc `uvx`) để trả kết quả tương đương.

### Cài đặt Skill

```bash
# Qua skills CLI
npx skills add CMListerine/boxscore

# Hoặc sao chép trực tiếp vào thư mục skills của agent
cp -r skills/boxscore ~/.agents/skills/boxscore
```

---

## Biến môi trường (Tùy chọn)

| Tên biến | Mặc định | Mô tả |
|---|---|---|
| `BOXSCORE_SEASON_YEAR` | Tự động | Chọn mùa giải mặc định (2020–2035) |
| `BOXSCORE_FAVORITE_TEAMS` | Chưa đặt | Ưu tiên tối đa 10 đội trong `daily`, cách nhau bằng dấu phẩy, ví dụ `LAD,SF` |
| `BOXSCORE_FAVORITE_PLAYERS` | Chưa đặt | Ưu tiên tối đa 10 cầu thủ trong `daily` bằng mã MLB hoặc tên đã đăng ký, ví dụ `660271,이정후` |
| `BOXSCORE_CACHE_DIR` | `~/.cache/boxscore` *(Windows: `%LOCALAPPDATA%\boxscore\Cache`)* | Thư mục lưu cache SQLite TTL ngắn cục bộ |

---

## Phát triển, Kiểm thử & Quản trị GitHub

```bash
git clone https://github.com/CMListerine/boxscore.git
cd boxscore
uv venv .venv
uv pip install --python .venv/bin/python -e ".[dev]"
.venv/bin/pytest -v
uv build
```

Xem cách thiết lập và phát hành gói trong [hướng dẫn phát hành bằng tiếng Hàn](./docs/RELEASING.md).

- **CI tự động**: [.github/workflows/ci.yml](./.github/workflows/ci.yml) — Kiểm thử & đóng gói Python 3.11–3.13, kiểm tra bắt tay stdio MCP, bộ lọc chính sách bảo mật & MLBAM, và `pip-audit`
- **Tài liệu quản trị**: [SECURITY.md](./SECURITY.md) · [CONTRIBUTING.md](./CONTRIBUTING.md) · [AGENTS.md](./AGENTS.md) · [CODE_OF_CONDUCT.md](./CODE_OF_CONDUCT.md)
- **Manifest MCP Registry**: [server.json](./server.json) (`io.github.CMListerine/boxscore`)

---

## Giấy phép & Điều khoản sử dụng (Quan trọng)

- **Giấy phép mã nguồn mở**: Phát hành theo **GNU General Public License v3.0 or later (GPL-3.0-or-later)**. Xem chi tiết tại [LICENSE](./LICENSE) (sử dụng thư viện `toddrob99/MLB-StatsAPI` theo giấy phép GNU GPLv3).
- **Dự án cá nhân & phi thương mại (không chính thức)**: Dự án này không có bất kỳ mối liên kết, bảo trợ hay chứng thực nào từ Major League Baseball (MLB), MLB Advanced Media, L.P. (MLBAM) hoặc bất kỳ câu lạc bộ MLB nào.
- **Tuân thủ điều khoản MLB Stats API**:
  - Theo điều khoản của MLBAM ([copyright.txt](http://gdx.mlb.com/components/copyright.txt)), chỉ được sử dụng cho mục đích **cá nhân, phi thương mại và không thu thập hàng loạt (individual, non-commercial, non-bulk)** trên máy cục bộ.
  - Để tôn trọng nhãn hiệu và bản quyền, dự án **tuyệt đối không** sử dụng logo đội bóng chính thức (`mlbstatic.com`), ảnh cầu thủ hay nguyên văn tường thuật tiếng Anh của MLBAM (`description`); chỉ tạo tóm tắt từ các chỉ số thống kê thực tế.
  - Cache cục bộ (`mlb_cache.sqlite3`) được giới hạn cứng ở **TTL tối đa 24 giờ** nhằm tránh lưu trữ vĩnh viễn và giới hạn luồng đồng thời ở mức thận trọng (`max_workers=4`).
  - Việc vận hành dịch vụ web công khai hoặc mục đích thương mại đòi hỏi hợp đồng cấp phép dữ liệu riêng với nhà cung cấp dữ liệu chính thức của MLB.
