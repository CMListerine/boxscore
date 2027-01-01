# boxscore — CLI · MCP · Agent Skill สรุป Boxscore เบสบอล MLB ส่วนบุคคล (ไม่เป็นทางการ)

[한국어](./README.md) | [English](./README.en.md) | [日本語](./README.ja.md) | **ภาษาไทย** | [Tiếng Việt](./README.vi.md) | [Bahasa Indonesia](./README.id.md)

[![License: GPL v3](https://img.shields.io/badge/License-GPLv3-blue.svg)](./LICENSE)
[![CI & MCP Policy Guard](https://github.com/CMListerine/boxscore/actions/workflows/ci.yml/badge.svg)](https://github.com/CMListerine/boxscore/actions/workflows/ci.yml)

[PyPI](https://pypi.org/project/boxscore/) · [MCP Registry](https://registry.modelcontextprotocol.io/v0.1/servers/io.github.CMListerine%2Fboxscore/versions/latest) · [รุ่นล่าสุด](https://github.com/CMListerine/boxscore/releases/latest)

แพ็กเกจ **CLI · MCP Server · Agent Skill สำหรับใช้งานส่วนบุคคลบนเครื่องของคุณเอง (Local)** ที่ใช้ [toddrob99/MLB-StatsAPI](https://github.com/toddrob99/MLB-StatsAPI) ในการวิเคราะห์สถิติ Boxscore และคะแนนรายอินนิงของเมเจอร์ลีกเบสบอล (MLB) เพื่อสร้าง**สรุปประเด็นสำคัญรายวันแยกตามทีม**โดยอัตโนมัติ

> **หมายเหตุเรื่องภาษาเอาต์พุต**: เทมเพลตสรุป Markdown ในตัว CLI สร้างผลลัพธ์เป็นภาษาเกาหลี (สามารถดึงข้อมูลโครงสร้าง JSON ได้ด้วย `--format json` / `output_format="json"`) เมื่อใช้งานผ่าน MCP หรือ Agent Skill กับ AI ผู้ช่วย AI สามารถสรุปและอธิบายเป็นภาษาไทยให้คุณได้ทันที

---

## ฟีเจอร์หลัก

- **วิเคราะห์เกมเด่นประจำวัน (`daily`)**: ให้คะแนนและจัดอันดับเกมสำคัญอัตโนมัติ เช่น เกม Walk-off, ต่อเวลาพิเศษ (Extra Innings), พลิกแซงชนะ, เกมทำแต้มถล่มทลาย, Shutout/เกมดวลพิชเชอร์, โฮมรันหลายลูก และการลงเล่นของผู้เล่นเกาหลีใน MLB พร้อมสรุปประเด็นของทั้งสองทีม
- **Boxscore เต็มรูปแบบรายแมตช์ (`game`)**: ตารางสถิติแบตเตอร์/พิชเชอร์ครบถ้วน, คะแนนรายอินนิง (Linescore), ประเด็นสำคัญของแต่ละทีม และไทม์ไลน์การทำคะแนนจากข้อเท็จจริงทางสถิติ (ไม่คัดลอกข้อความบรรยายภาษาอังกฤษของ MLBAM)
- **สรุปผลงานรายทีม (`team`)**: ค้นหาได้ทั้ง 30 ทีมด้วยตัวย่อ (`LAD`, `SF`), ชื่ออังกฤษ (`Dodgers`), ชื่อเกาหลี (`다저스`) หรือ Team ID (`119`) เพื่อดูอันดับฤดูกาล ผู้เล่นเด่น TOP 6 และไทม์ไลน์สรุปเกมล่าสุด
- **สถิติผู้เล่น (`player`)** ค้นหาด้วยชื่อหรือรหัส MLB เพื่อดูผลงานฤดูกาลปกติและโพสต์ซีซัน ใช้ `--recent N` เพื่อดูบันทึก 1–15 เกมล่าสุด พร้อมสถิติรวม 7 และ 15 เกมล่าสุด ส่วน `--splits` จะแยกผลงานตามคู่แข่งถนัดซ้ายหรือขวา เกมเหย้าและเยือน จังหวะที่มีผู้วิ่งอยู่ในตำแหน่งทำคะแนน และรายเดือน โดยไม่รวมโพสต์ซีซัน
- **เกมที่กำลังจะแข่ง (`team --upcoming`)** ดูเวลาเริ่มแข่งตามเวลามาตรฐานเกาหลี (KST) สูงสุด 5 เกม พร้อมรายชื่อพิชเชอร์ตัวจริงที่คาดว่าจะลงสนามทั้งสองทีม สถิติชนะ–แพ้ และ ERA เมื่อมีข้อมูล
- **โพสต์ซีซัน (`postseason`)** ดูคู่แข่ง ผลรวมของแต่ละซีรีส์ สกอร์รายเกมและ `game_id` ตั้งแต่รอบ Wild Card จนถึง World Series
- **ผู้เล่นเกาหลี (`koreans`)** ดูต้นสังกัด สถิติประจำฤดูกาลและผลงานครั้งล่าสุดของผู้เล่นทุกคนในรายชื่อที่ติดตาม แม้ในวันที่ไม่มีเกม
- **เปรียบเทียบ (`compare`)** เปรียบเทียบผลงานของผู้เล่น 2–4 คน หรือดูผลการพบกันของสองทีมพร้อมแต้มที่ทำได้และเสียไป
- **ตารางคะแนนทีม (`standings`)**: อันดับแยกดิวิชัน, Wild Card และอันดับรวมทั้งลีก (รองรับตัวกรอง AL/NL)
- **อันดับผู้นำสถิติรายบุคคล (`leaders`)**: อันดับแบตเตอร์ (`HR`, `AVG`, `RBI`, `OPS`, `H`, `SB` ฯลฯ) และพิชเชอร์ (`ERA`, `W`, `SO`, `SV`, `WHIP`, `IP`) พร้อมตัวกรองเฉพาะหมวดหมู่
- **แคชระยะสั้นบนเครื่อง (`cache`)**: เก็บแคช SQLite ระยะสั้น (TTL สูงสุด 24 ชั่วโมง) ในโฟลเดอร์แคชผู้ใช้ (`~/.cache/boxscore/mlb_cache.sqlite3`) เพื่อลดการเรียก API ซ้ำโดยไม่จัดเก็บข้อมูลถาวร

---

## ความต้องการของระบบ

- Python 3.11 ขึ้นไป
- [`uv`](https://docs.astral.sh/uv/) (แนะนำ) หรือ `pip` / `pipx`

---

## การติดตั้งและเริ่มต้นใช้งานอย่างรวดเร็ว

### 1) รันทันทีโดยไม่ต้องติดตั้ง (`uvx` แนะนำ)

```bash
# สรุปเกมเด่นและสกอร์บอร์ด MLB ประจำวัน (เลือกวันแข่งเริ่มต้นให้อัตโนมัติ)
uvx boxscore daily

# กรองเฉพาะเกมที่มีผู้เล่นเกาหลีลงสนาม
uvx boxscore daily -k

# สรุปผลงานล่าสุดของทีม (รองรับตัวย่อ, ชื่ออังกฤษ/เกาหลี และ Team ID)
uvx boxscore team LAD
```

เริ่มเซิร์ฟเวอร์ MCP ในเครื่องด้วย `uvx boxscore mcp` ดูตัวอย่างการตั้งค่าไคลเอนต์ในหัวข้อการตั้งค่าเซิร์ฟเวอร์ MCP ด้านล่าง

หากคำสั่งเรียกเวอร์ชันเก่าที่ติดตั้งไว้ ให้ใช้ `uvx boxscore@latest daily` เพื่อรันเวอร์ชันล่าสุดจาก PyPI ในการตั้งค่า MCP สามารถเปลี่ยนอาร์กิวเมนต์ `boxscore` เป็น `boxscore@latest` ได้เช่นกัน

### 2) ติดตั้งเป็นคำสั่ง CLI ระดับเครื่อง

```bash
uv tool install boxscore
boxscore --version
```

---

## ตัวอย่างการใช้งาน CLI

ก่อนวันเปิดฤดูกาลปกติตามกำหนดการของ MLB ระบบจะแสดงสถิติฤดูกาลก่อนหน้า ระบุปีเองได้ด้วย `--season` หากต้องการดูเกมอุ่นเครื่อง ให้เพิ่ม `--spring` ในคำสั่ง `daily`, `team`, `player`, `koreans`, `compare players` หรือ `compare teams` สำหรับ MCP ให้ใช้ `game_type="S"`

`--date` ใช้วันที่แข่งตามตาราง MLB เวลาเริ่มเกมที่แสดงเป็น KST อาจตรงกับวันถัดไป

```bash
# สรุปเกมประจำวันเริ่มต้น (Markdown)
boxscore daily

# ระบุวันที่ + เกมเด่น 3 อันดับแรก + ส่งออกเป็น JSON
boxscore daily --date 2026-09-27 --top 3 --format json

# กรองเฉพาะเกมที่มีผู้เล่นเกาหลีลงสนาม
boxscore daily --date 2026-09-27 --korean-only

# แสดงทีมและผู้เล่นที่สนใจก่อน
BOXSCORE_FAVORITE_TEAMS=LAD,SF BOXSCORE_FAVORITE_PLAYERS=660271,이정후 boxscore daily

# ดู Boxscore เต็มและไทม์ไลน์การทำคะแนน (ดู game_id จากผลลัพธ์ daily/team)
boxscore game 823164

# ดูผลงานทีมประจำฤดูกาลและสรุปเกมเดือนกันยายน
boxscore team SF --month 9 --limit 5
boxscore team Dodgers

# ดูสถิติการตีและขว้างรายบุคคล (ฤดูกาลปกติ + โพสต์ซีซัน)
boxscore player "Shohei Ohtani" --season 2026
boxscore player "Aaron Judge" --no-postseason

# ผลงานล่าสุดและสถิติแยกตามสถานการณ์
boxscore player "Shohei Ohtani" --recent 5
boxscore player 이정후 --recent 7 --splits

# โพสต์ซีซัน ตารางแข่งล่วงหน้า และเกมอุ่นเครื่อง
boxscore postseason --season 2026
boxscore team LAD --upcoming --limit 3
boxscore daily --spring --date 2026-03-10

# สรุปผลงานผู้เล่นเกาหลีและเปรียบเทียบสถิติ
boxscore koreans
boxscore compare players "Shohei Ohtani" "Aaron Judge"
boxscore compare teams LAD SF --season 2026

# ตารางอันดับทีม (divisions / wildcard / overall / all)
boxscore standings --view divisions
boxscore standings --view wildcard --league NL

# อันดับสถิติรายบุคคล (รองรับตัวย่อภาษาอังกฤษและชื่อภาษาเกาหลี)
boxscore leaders --group hitting --category HR --limit 10
boxscore leaders --group pitching --category ERA --league AL

# ข้อมูลเมตาฤดูกาลและรายชื่อตัวย่อ/ID ของทั้ง 30 ทีม
boxscore meta

# ตรวจสอบและล้างแคชระยะสั้นบนเครื่อง
boxscore cache stats
boxscore cache clear
```

---

## การตั้งค่า MCP Server (Antigravity, Claude Desktop, Cursor, Claude Code ฯลฯ)

`boxscore` รองรับ **Local stdio MCP Server** มาตรฐาน (`boxscore-mcp` หรือ `boxscore mcp`) สามารถเพิ่มค่าด้านล่างลงในไฟล์ตั้งค่า MCP ของไคลเอนต์ (เช่น `~/.gemini/config/mcp_config.json`, `claude_desktop_config.json`, `.cursor/mcp.json`):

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

หากติดตั้งไว้ในเครื่องแล้ว สามารถใช้ `"command": "boxscore-mcp", "args": []` เพื่อเริ่มต้นได้เร็วขึ้น

### เครื่องมือ MCP ที่ให้บริการ (แบบอ่านอย่างเดียวทั้งหมด)

| ชื่อเครื่องมือ | สิทธิ์ | คำอธิบาย |
|---|---|---|
| `get_meta` | Read-Only | ข้อมูลฤดูกาล, วันที่เริ่มต้น, รายชื่อ 30 ทีม (ID/ตัวย่อ), ผู้เล่นที่ติดตาม และข้อกำหนดการใช้งาน |
| `get_daily_summary` | Read-Only | อันดับเกมเด่น, สรุปประเด็นรายทีม, ไฮไลต์ และสกอร์บอร์ดรวมของวันที่ระบุ |
| `get_game_detail` | Read-Only | Boxscore แบตเตอร์/พิชเชอร์เต็มรูปแบบ, Linescore, สรุปทีม และไทม์ไลน์การทำคะแนน |
| `get_standings` | Read-Only | ตารางคะแนนแยกดิวิชัน, Wild Card และอันดับรวม (กรอง AL/NL ได้) |
| `get_leaders` | Read-Only | อันดับผู้นำสถิติแบตเตอร์และพิชเชอร์ (กรองเฉพาะหมวดหมู่ได้) |
| `get_team_recaps` | Read-Only | ผลงานทีมและสรุปเกมล่าสุด หรือใช้ `include_upcoming=true` เพื่อดูตารางแข่งและพิชเชอร์ที่คาดว่าจะลงสนาม |
| `get_player_stats` | Read-Only | สถิติการตีและการขว้าง บันทึกเกมล่าสุด (`recent`) และสถิติแยกตามสถานการณ์ (`splits`) |
| `get_postseason` | Read-Only | ผลรวมซีรีส์ สกอร์และรหัสเกมในแต่ละรอบ |
| `get_koreans` | Read-Only | สถิติประจำฤดูกาลและผลงานครั้งล่าสุดของผู้เล่นเกาหลีที่ติดตาม |
| `compare_players` | Read-Only | เปรียบเทียบผู้เล่น 2–4 คนตามชื่อหรือรหัส |
| `compare_teams` | Read-Only | ผลการพบกันของสองทีม แต้มที่ทำได้และเสียไป และผล 5 เกมล่าสุดที่พบกัน |

ไคลเอนต์ที่รองรับพรอมต์ MCP ใช้ `morning-briefing` เพื่อสรุปเกมประจำวัน (ระบุ `date` ได้) หรือ `korean-leaguers-report` เพื่อสรุปผลงานผู้เล่นเกาหลี ทั้งสองพรอมต์ขอให้ผู้ช่วยตอบเป็นภาษาเกาหลี

> **หมายเหตุด้านความปลอดภัย**: เครื่องมือ MCP ทั้งหมดระบุ `read_only_hint=True` และ `destructive_hint=False`, ทำงานเฉพาะผ่าน `stdio` บนเครื่อง, ตรวจสอบอินพุตแบบ Fail-Closed และไม่มีการเขียนไฟล์นอกฐานข้อมูลแคชระยะสั้น อ่านรายละเอียดเพิ่มเติมได้ที่ [SECURITY.md](./SECURITY.md)

---

## Agent Skill (`skills/boxscore/SKILL.md`)

รีโพซิทอรีนี้มาพร้อม Agent Skill มาตรฐาน ([skills/boxscore/SKILL.md](./skills/boxscore/SKILL.md)):

- **โหมด MCP + Skill**: เรียกใช้เครื่องมือจาก `boxscore` MCP Server เป็นหลัก พร้อมแนวทางการสรุปข่าวและข้อกำหนด MLBAM
- **โหมด CLI Fallback**: หากใช้งานบน Coding Agent ที่ยังไม่ได้ตั้งค่า MCP ระบบจะรันคำสั่ง `boxscore` CLI (หรือ `uvx`) แทนโดยอัตโนมัติ

### การติดตั้งสกิล

```bash
# ผ่าน skills CLI
npx skills add CMListerine/boxscore

# หรือคัดลอกไปยังโฟลเดอร์สกิลของเอเจนต์โดยตรง
cp -r skills/boxscore ~/.agents/skills/boxscore
```

---

## ตัวแปรสภาพแวดล้อม (ตัวเลือกเสริม)

| ชื่อตัวแปร | ค่าเริ่มต้น | คำอธิบาย |
|---|---|---|
| `BOXSCORE_SEASON_YEAR` | อัตโนมัติ | กำหนดปีของฤดูกาล (ค.ศ. 2020–2035) |
| `BOXSCORE_FAVORITE_TEAMS` | ไม่กำหนด | แสดงทีมที่สนใจก่อนใน `daily` สูงสุด 10 ทีม คั่นด้วยจุลภาค เช่น `LAD,SF` |
| `BOXSCORE_FAVORITE_PLAYERS` | ไม่กำหนด | แสดงผู้เล่นที่สนใจก่อนใน `daily` สูงสุด 10 คน ใช้รหัส MLB หรือชื่อที่ระบบรู้จัก เช่น `660271,이정후` |
| `BOXSCORE_CACHE_DIR` | `~/.cache/boxscore` *(Windows: `%LOCALAPPDATA%\boxscore\Cache`)* | พาธสำหรับเก็บแคช SQLite ระยะสั้นบนเครื่อง |

---

## การพัฒนา การทดสอบ และกฎเกณฑ์ GitHub

```bash
git clone https://github.com/CMListerine/boxscore.git
cd boxscore
uv venv .venv
uv pip install --python .venv/bin/python -e ".[dev]"
.venv/bin/pytest -v
uv build
```

ดูวิธีตั้งค่าและเผยแพร่แพ็กเกจได้ใน[คู่มือการเผยแพร่ภาษาเกาหลี](./docs/RELEASING.md)

- **CI อัตโนมัติ**: [.github/workflows/ci.yml](./.github/workflows/ci.yml) — ทดสอบและบิลด์บน Python 3.11–3.13, ตรวจสอบ MCP stdio Handshake, ตรวจสอบนโยบายความปลอดภัยและข้อกำหนด MLBAM และ `pip-audit`
- **เอกสารนโยบาย**: [SECURITY.md](./SECURITY.md) · [CONTRIBUTING.md](./CONTRIBUTING.md) · [AGENTS.md](./AGENTS.md) · [CODE_OF_CONDUCT.md](./CODE_OF_CONDUCT.md)
- **ไฟล์ Manifest สำหรับ MCP Registry**: [server.json](./server.json) (`io.github.CMListerine/boxscore`)

---

## สัญญาอนุญาตและเงื่อนไขการใช้งาน (สำคัญ)

- **สัญญาอนุญาตโอเพนซอร์ส**: เผยแพร่ภายใต้ **GNU General Public License v3.0 or later (GPL-3.0-or-later)** ดูรายละเอียดใน [LICENSE](./LICENSE) (ใช้งานไลบรารี `toddrob99/MLB-StatsAPI` ภายใต้ GNU GPLv3)
- **โปรเจกต์ไม่เป็นทางการและไม่ใช่เชิงพาณิชย์**: โปรเจกต์นี้เป็นเครื่องมือส่วนบุคคล ไม่มีความเกี่ยวข้อง ได้รับการรับรอง หรือสนับสนุนจาก Major League Baseball (MLB), MLB Advanced Media, L.P. (MLBAM) หรือสโมสรใด ๆ
- **การปฏิบัติตามข้อกำหนด MLB Stats API**:
  - ตามข้อกำหนด MLBAM ([copyright.txt](http://gdx.mlb.com/components/copyright.txt)) ต้องใช้เพื่อ**วัตถุประสงค์ส่วนบุคคล ไม่ใช่เชิงพาณิชย์ และไม่ดึงข้อมูลปริมาณมาก (individual, non-commercial, non-bulk)** บนเครื่องของคุณเท่านั้น
  - เพื่อเคารพเครื่องหมายการค้าและลิขสิทธิ์ โปรเจกต์นี้**ไม่ใช้**โลโก้ทีมอย่างเป็นทางการ (`mlbstatic.com`), รูปนักกีฬา หรือข้อความบรรยายสดภาษาอังกฤษของ MLBAM (`description`) โดยจะสร้างเฉพาะสรุปจากตัวเลขสถิติที่เป็นข้อเท็จจริงเท่านั้น
  - แคชบนเครื่อง (`mlb_cache.sqlite3`) จำกัดอายุไว้ที่ **สูงสุด 24 ชั่วโมง (TTL)** เพื่อหลีกเลี่ยงการเก็บถาวร และจำกัดการเรียกพร้อมกันอย่างระมัดระวัง (`max_workers=4`)
  - หากต้องการเปิดให้บริการเว็บสาธารณะหรือเชิงพาณิชย์ จำเป็นต้องทำสัญญาลิขสิทธิ์ข้อมูลกับผู้ให้บริการข้อมูล MLB อย่างเป็นทางการแยกต่างหาก
