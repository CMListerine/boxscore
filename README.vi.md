# boxscore — CLI · MCP · Agent Skill Tóm tắt Boxscore MLB Cá nhân (Không chính thức)

[한국어](./README.md) | [English](./README.en.md) | [日本語](./README.ja.md) | [ภาษาไทย](./README.th.md) | **Tiếng Việt** | [Bahasa Indonesia](./README.id.md)

[![License: GPL v3](https://img.shields.io/badge/License-GPLv3-blue.svg)](./LICENSE)
[![CI & MCP Policy Guard](https://github.com/CMListerine/boxscore/actions/workflows/ci.yml/badge.svg)](https://github.com/CMListerine/boxscore/actions/workflows/ci.yml)

Gói **CLI · MCP Server · Agent Skill chạy cục bộ dành cho cá nhân** sử dụng [toddrob99/MLB-StatsAPI](https://github.com/toddrob99/MLB-StatsAPI) để tự động phân tích số liệu Boxscore và điểm từng hiệp (Linescore) của Giải Bóng chày Nhà nghề Mỹ (MLB), tạo **bản tóm tắt điểm nhấn hàng ngày theo từng đội**.

> **Lưu ý về ngôn ngữ đầu ra**: Mẫu tóm tắt Markdown tích hợp sẵn trong CLI xuất kết quả bằng tiếng Hàn (hỗ trợ xuất JSON đầy đủ qua `--format json` / `output_format="json"`). Khi kết nối qua MCP Server hoặc Agent Skill, trợ lý AI có thể tổng hợp và trình bày bản tin hoàn toàn bằng tiếng Việt theo yêu cầu của bạn.

---

## Tính năng chính

- **Phân tích trận cầu tâm điểm hàng ngày (`daily`)**: Tự động chấm điểm và xếp hạng các trận đáng chú ý—walk-off, hiệp phụ (extra innings), lội ngược dòng, mưa điểm số, trận giữ sạch lưới/đấu tay đôi giữa các pitcher, nhiều home run và các trận có cầu thủ Hàn Quốc thi đấu—kèm tóm tắt riêng cho cả hai đội.
- **Boxscore chi tiết từng trận (`game`)**: Bảng thống kê đầy đủ batter/pitcher, điểm từng hiệp, tóm tắt chi tiết hai đội và dòng thời gian ghi điểm dựa trên số liệu thực tế (không đăng lại văn bản tường thuật tiếng Anh của MLBAM).
- **Tổng hợp mùa giải theo đội (`team`)**: Tra cứu toàn bộ 30 đội MLB bằng mã viết tắt (`LAD`, `SF`), tên tiếng Anh (`Dodgers`), tên tiếng Hàn (`다저스`) hoặc Team ID (`119`) để xem thành tích mùa giải, TOP 6 batter/pitcher nổi bật và chuỗi tóm tắt các trận gần đây.
- **Thống kê mùa giải theo cầu thủ (`player`)**: Tra cứu chỉ số đánh bóng và ném bóng (mùa giải chính & postseason) của bất kỳ cầu thủ MLB nào bằng tên tiếng Hàn (`오타니`), tên tiếng Anh (`Shohei Ohtani`) hoặc MLB Player ID (`660271`) chỉ trong một lần gọi API.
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
uvx --from git+https://github.com/CMListerine/boxscore boxscore daily

# Chỉ lọc các trận có cầu thủ Hàn Quốc thi đấu
uvx --from git+https://github.com/CMListerine/boxscore boxscore daily -k

# Tóm tắt các trận gần đây của một đội (hỗ trợ mã đội, tên Anh/Hàn, ID)
uvx --from git+https://github.com/CMListerine/boxscore boxscore team LAD
```

### 2) Cài đặt CLI toàn cục

```bash
# Sử dụng uv tool
uv tool install git+https://github.com/CMListerine/boxscore

# Hoặc clone về cài cục bộ
git clone https://github.com/CMListerine/boxscore.git
cd boxscore
uv venv .venv && uv pip install --python .venv/bin/python -e .
```

---

## Ví dụ sử dụng CLI

```bash
# Tóm tắt ngày thi đấu mặc định (Markdown)
boxscore daily

# Ngày cụ thể + TOP 3 trận tâm điểm + định dạng JSON
boxscore daily --date 2026-09-27 --top 3 --format json

# Chỉ hiển thị trận có cầu thủ Hàn Quốc thi đấu
boxscore daily --date 2026-09-27 --korean-only

# Boxscore chi tiết & diễn biến ghi điểm của một trận (lấy game_id từ kết quả daily/team)
boxscore game 823164

# Thành tích mùa giải và tóm tắt các trận tháng 9 của một đội
boxscore team SF --month 9 --limit 5
boxscore team Dodgers

# Thống kê batter & pitcher theo mùa của một cầu thủ (mùa chính + postseason)
boxscore player "Shohei Ohtani" --season 2026
boxscore player "Aaron Judge" --no-postseason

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
      "args": [
        "--from",
        "git+https://github.com/CMListerine/boxscore",
        "boxscore-mcp"
      ]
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
| `get_team_recaps` | Read-Only | Thành tích đội bóng, TOP 6 batter/pitcher và tóm tắt các trận gần đây/theo tháng |
| `get_player_stats` | Read-Only | Thống kê batter/pitcher mùa chính & postseason của cầu thủ (tên tiếng Anh/Hàn hoặc ID) |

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
| `BOXSCORE_SEASON_YEAR` | `2026` | Năm mùa giải MLB mặc định |
| `BOXSCORE_CACHE_DIR` | `~/.cache/boxscore` *(Windows: `%LOCALAPPDATA%\boxscore\Cache`)* | Thư mục lưu cache SQLite TTL ngắn cục bộ |

---

## Phát triển, Kiểm thử & Quản trị GitHub

```bash
uv venv .venv
uv pip install --python .venv/bin/python -e ".[dev]"
.venv/bin/pytest -v
```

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
