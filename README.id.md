# boxscore — CLI · MCP · Agent Skill Ringkasan Boxscore MLB Pribadi (Tidak Resmi)

[한국어](./README.md) | [English](./README.en.md) | [日本語](./README.ja.md) | [ภาษาไทย](./README.th.md) | [Tiếng Việt](./README.vi.md) | **Bahasa Indonesia**

[![License: GPL v3](https://img.shields.io/badge/License-GPLv3-blue.svg)](./LICENSE)
[![CI & MCP Policy Guard](https://github.com/CMListerine/boxscore/actions/workflows/ci.yml/badge.svg)](https://github.com/CMListerine/boxscore/actions/workflows/ci.yml)

[PyPI](https://pypi.org/project/boxscore/) · [MCP Registry](https://registry.modelcontextprotocol.io/v0.1/servers/io.github.CMListerine%2Fboxscore/versions/latest) · [Rilis terbaru](https://github.com/CMListerine/boxscore/releases/latest)

Paket **CLI · MCP Server · Agent Skill lokal untuk penggunaan pribadi** berbasis [toddrob99/MLB-StatsAPI](https://github.com/toddrob99/MLB-StatsAPI) yang secara otomatis menganalisis angka statistik Boxscore dan Linescore Major League Baseball (MLB) guna menghasilkan **ringkasan poin penting harian per tim**.

> **Catatan bahasa keluaran**: Template ringkasan Markdown bawaan CLI menghasilkan teks dalam bahasa Korea (tersedia juga output JSON terstruktur via `--format json` / `output_format="json"`). Saat digunakan bersama asisten AI melalui MCP Server atau Agent Skill, AI dapat menyajikan ringkasan dalam Bahasa Indonesia sesuai preferensi Anda.

---

## Fitur Utama

- **Analisis Pertandingan Sorotan Harian (`daily`)**: Memberi skor dan mengurutkan pertandingan penting secara otomatis—walk-off, extra innings, comeback, hujan skor, shutout/duel pitcher, multi-home run, serta penampilan pemain Korea di MLB—lengkap dengan poin utama kedua tim.
- **Boxscore Lengkap per Pertandingan (`game`)**: Statistik lengkap batter/pitcher, linescore per inning, ringkasan detail kedua tim, serta lini masa skor berbasis fakta statistik (tanpa menerbitkan ulang teks narasi bahasa Inggris MLBAM).
- **Rekap Musiman per Tim (`team`)**: Cari 30 klub MLB menggunakan singkatan (`LAD`, `SF`), nama Inggris (`Dodgers`), nama Korea (`다저스`), atau ID tim (`119`) untuk melihat klasemen musim, TOP 6 batter/pitcher utama, dan lini masa rekap pertandingan terbaru.
- **Statistik pemain (`player`)** Cari berdasarkan nama atau ID MLB untuk melihat statistik musim reguler dan postseason. `--recent N` menampilkan catatan 1–15 pertandingan terakhir serta rangkuman 7 dan 15 penampilan terakhir. `--splits` merinci statistik berdasarkan tangan dominan lawan, kandang dan tandang, situasi dengan pelari di base kedua atau ketiga, dan bulan. Opsi ini tidak menyertakan postseason.
- **Jadwal pertandingan (`team --upcoming`)** Lihat hingga 5 laga berikutnya dalam Waktu Standar Korea (KST), beserta perkiraan pitcher pembuka kedua tim, rekor menang–kalah, dan ERA jika tersedia.
- **Postseason (`postseason`)** Ikuti setiap seri dari Wild Card hingga World Series, lengkap dengan hasil seri, skor tiap laga, dan `game_id`.
- **Pemain Korea (`koreans`)** Lihat klub, statistik musim, dan penampilan terakhir setiap pemain yang dipantau, termasuk saat timnya libur.
- **Perbandingan (`compare`)** Bandingkan statistik 2–4 pemain atau lihat rekor pertemuan dua tim beserta jumlah run yang dicetak dan kebobolan.
- **Klasemen Tim (`standings`)**: Klasemen divisi, Wild Card, dan keseluruhan liga (mendukung filter AL/NL).
- **Peringkat Pemimpin Statistik Individu (`leaders`)**: Papan peringkat batter (`HR`, `AVG`, `RBI`, `OPS`, `H`, `SB`, dll.) dan pitcher (`ERA`, `W`, `SO`, `SV`, `WHIP`, `IP`) dengan filter per kategori.
- **Cache Lokal TTL Singkat (`cache`)**: Menyimpan cache SQLite jangka pendek (maksimal 24 jam) di direktori cache pengguna (`~/.cache/boxscore/mlb_cache.sqlite3`) untuk mengurangi permintaan API berulang tanpa pengarsipan data permanen.

---

## Persyaratan

- Python 3.11 atau lebih baru
- [`uv`](https://docs.astral.sh/uv/) (direkomendasikan), atau `pip` / `pipx`

---

## Instalasi & Mulai Cepat

### 1) Jalankan langsung tanpa instalasi (disarankan `uvx`)

```bash
# Ringkasan pertandingan sorotan & papan skor MLB harian (otomatis memilih tanggal default)
uvx boxscore daily

# Filter hanya pertandingan yang menampilkan pemain Korea
uvx boxscore daily -k

# Rekap pertandingan terbaru per tim (mendukung singkatan, nama Inggris/Korea, atau ID tim)
uvx boxscore team LAD
```

Jalankan server MCP lokal dengan `uvx boxscore mcp`. Lihat bagian pengaturan server MCP di bawah untuk konfigurasi klien.

Jika perintah menjalankan versi lama yang sudah terpasang, gunakan `uvx boxscore@latest daily` untuk menjalankan versi terbaru dari PyPI. Anda juga dapat mengganti argumen `boxscore` dengan `boxscore@latest` dalam konfigurasi MCP.

### 2) Instalasi CLI secara global

```bash
uv tool install boxscore
boxscore --version
```

---

## Contoh Penggunaan CLI

Sebelum tanggal pembukaan musim reguler dalam jadwal MLB, statistik yang ditampilkan berasal dari musim sebelumnya. Pilih tahun dengan `--season`. Untuk pertandingan pramusim, tambahkan `--spring` ke `daily`, `team`, `player`, `koreans`, `compare players`, atau `compare teams`. Di MCP, gunakan `game_type="S"`.

`--date` mengikuti tanggal pertandingan dalam jadwal MLB. Waktu mulai dalam KST bisa jatuh pada hari berikutnya.

```bash
# Ringkasan harian untuk tanggal pertandingan default (Markdown)
boxscore daily

# Tanggal tertentu + 3 pertandingan sorotan teratas + output JSON
boxscore daily --date 2026-09-27 --top 3 --format json

# Hanya pertandingan dengan pemain Korea
boxscore daily --date 2026-09-27 --korean-only

# Tampilkan tim dan pemain favorit terlebih dahulu
BOXSCORE_FAVORITE_TEAMS=LAD,SF BOXSCORE_FAVORITE_PLAYERS=660271,이정후 boxscore daily

# Boxscore penuh & lini masa skor satu pertandingan (lihat game_id dari output daily/team)
boxscore game 823164

# Profil musim tim & rekap pertandingan bulan September
boxscore team SF --month 9 --limit 5
boxscore team Dodgers

# Statistik memukul & melempar pemain (musim reguler + postseason)
boxscore player "Shohei Ohtani" --season 2026
boxscore player "Aaron Judge" --no-postseason

# Penampilan terbaru dan statistik menurut situasi
boxscore player "Shohei Ohtani" --recent 5
boxscore player 이정후 --recent 7 --splits

# Postseason, jadwal mendatang, dan pramusim
boxscore postseason --season 2026
boxscore team LAD --upcoming --limit 3
boxscore daily --spring --date 2026-03-10

# Laporan pemain Korea dan perbandingan statistik
boxscore koreans
boxscore compare players "Shohei Ohtani" "Aaron Judge"
boxscore compare teams LAD SF --season 2026

# Klasemen tim (divisions / wildcard / overall / all)
boxscore standings --view divisions
boxscore standings --view wildcard --league NL

# Peringkat individu (mendukung singkatan Inggris dan label Korea)
boxscore leaders --group hitting --category HR --limit 10
boxscore leaders --group pitching --category ERA --league AL

# Metadata musim & daftar singkatan/ID 30 tim MLB
boxscore meta

# Periksa atau bersihkan cache lokal
boxscore cache stats
boxscore cache clear
```

---

## Konfigurasi MCP Server (Antigravity, Claude Desktop, Cursor, Claude Code, dll.)

`boxscore` menyediakan **MCP Server lokal standar melalui `stdio`** (`boxscore-mcp` atau `boxscore mcp`). Tambahkan konfigurasi berikut ke berkas pengaturan MCP klien Anda (misalnya `~/.gemini/config/mcp_config.json`, `claude_desktop_config.json`, `.cursor/mcp.json`):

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

Jika sudah terinstal secara lokal, Anda dapat menjalankannya lebih cepat dengan `"command": "boxscore-mcp", "args": []`.

### Daftar Alat MCP (Semuanya Hanya-Baca / Read-Only)

| Nama Alat | Akses | Deskripsi |
|---|---|---|
| `get_meta` | Read-Only | Metadata musim, tanggal default, daftar 30 tim (ID/singkatan), daftar pemain dipantau & pemberitahuan legal |
| `get_daily_summary` | Read-Only | Urutan pertandingan sorotan, ringkasan per tim, highlight harian, dan papan skor lengkap |
| `get_game_detail` | Read-Only | Boxscore lengkap batter/pitcher, linescore, ringkasan kedua tim, dan lini masa skor berbasis fakta |
| `get_standings` | Read-Only | Klasemen divisi, Wild Card, dan keseluruhan (dapat difilter AL/NL) |
| `get_leaders` | Read-Only | Papan peringkat individu batter dan pitcher (filter satu kategori opsional) |
| `get_team_recaps` | Read-Only | Rekor tim dan rekap laga terakhir, atau jadwal dan perkiraan pitcher pembuka dengan `include_upcoming=true` |
| `get_player_stats` | Read-Only | Statistik memukul dan melempar, catatan laga terbaru (`recent`), dan rincian per situasi (`splits`) |
| `get_postseason` | Read-Only | Rekor seri, skor, dan ID pertandingan tiap babak |
| `get_koreans` | Read-Only | Statistik musim dan penampilan terakhir pemain Korea yang dipantau |
| `compare_players` | Read-Only | Perbandingan 2–4 pemain berdasarkan nama atau ID |
| `compare_teams` | Read-Only | Rekor pertemuan dua tim, jumlah run kedua tim, dan lima pertemuan terakhir |

Pada klien yang mendukung prompt MCP, gunakan `morning-briefing` untuk ringkasan harian (`date` opsional) atau `korean-leaguers-report` untuk laporan pemain Korea. Keduanya meminta ringkasan dalam bahasa Korea.

> **Catatan Keamanan**: Seluruh alat MCP memiliki anotasi `read_only_hint=True` dan `destructive_hint=False`, berjalan eksklusif melalui `stdio` lokal, menerapkan validasi input ketat (Fail-Closed), dan tidak menulis file di luar basis data cache TTL singkat. Lihat [SECURITY.md](./SECURITY.md) untuk model ancaman dan prosedur pelaporan kerentanan.

---

## Agent Skill (`skills/boxscore/SKILL.md`)

Repositori ini menyertakan Agent Skill standar ([skills/boxscore/SKILL.md](./skills/boxscore/SKILL.md)):

- **Kombinasi MCP + Skill**: Memprioritaskan pemanggilan alat `boxscore` MCP Server yang terhubung dengan alur briefing terstruktur serta kepatuhan ketentuan MLBAM.
- **Fallback CLI**: Pada lingkungan coding agent tanpa konfigurasi MCP, skill akan otomatis menjalankan `boxscore` CLI (atau `uvx`) untuk hasil yang sama.

### Cara Memasang Skill

```bash
# Melalui skills CLI
npx skills add CMListerine/boxscore

# Atau salin langsung ke direktori skills agen Anda
cp -r skills/boxscore ~/.agents/skills/boxscore
```

---

## Variabel Lingkungan (Opsional)

| Nama Variabel | Default | Deskripsi |
|---|---|---|
| `BOXSCORE_SEASON_YEAR` | Otomatis | Pilih musim default (2020–2035) |
| `BOXSCORE_FAVORITE_TEAMS` | Kosong | Prioritaskan hingga 10 tim dalam `daily`, pisahkan dengan koma, misalnya `LAD,SF` |
| `BOXSCORE_FAVORITE_PLAYERS` | Kosong | Prioritaskan hingga 10 pemain dalam `daily` dengan ID MLB atau alias yang dikenali, misalnya `660271,이정후` |
| `BOXSCORE_CACHE_DIR` | `~/.cache/boxscore` *(Windows: `%LOCALAPPDATA%\boxscore\Cache`)* | Direktori penyimpanan cache SQLite lokal TTL singkat |

---

## Pengembangan, Pengujian & Tata Kelola GitHub

```bash
git clone https://github.com/CMListerine/boxscore.git
cd boxscore
uv venv .venv
uv pip install --python .venv/bin/python -e ".[dev]"
.venv/bin/pytest -v
uv build
```

Langkah menyiapkan dan menerbitkan paket tersedia di [panduan rilis dalam bahasa Korea](./docs/RELEASING.md).

- **CI Otomatis**: [.github/workflows/ci.yml](./.github/workflows/ci.yml) — Matriks pengujian & build Python 3.11–3.13, verifikasi handshake stdio MCP, penjaga kebijakan MCP publik & kepatuhan MLBAM, serta `pip-audit`
- **Tata Kelola & Kebijakan**: [SECURITY.md](./SECURITY.md) · [CONTRIBUTING.md](./CONTRIBUTING.md) · [AGENTS.md](./AGENTS.md) · [CODE_OF_CONDUCT.md](./CODE_OF_CONDUCT.md)
- **Manifes MCP Registry**: [server.json](./server.json) (`io.github.CMListerine/boxscore`)

---

## Lisensi & Ketentuan Penggunaan (Penting)

- **Lisensi Sumber Terbuka**: Didistribusikan di bawah **GNU General Public License v3.0 or later (GPL-3.0-or-later)**. Lihat [LICENSE](./LICENSE) untuk rincian lengkap (menggunakan `toddrob99/MLB-StatsAPI` berlisensi GNU GPLv3).
- **Proyek Tidak Resmi & Non-Komersial**: Proyek ini merupakan alat pribadi independen dan tidak berafiliasi, didukung, maupun disponsori oleh Major League Baseball (MLB), MLB Advanced Media, L.P. (MLBAM), atau klub MLB mana pun.
- **Kepatuhan Ketentuan MLB Stats API**:
  - Sesuai ketentuan MLBAM ([copyright.txt](http://gdx.mlb.com/components/copyright.txt)), penggunaan hanya diperbolehkan untuk keperluan **pribadi, non-komersial, dan non-massal (individual, non-commercial, non-bulk)** di komputer lokal Anda.
  - Untuk menghormati merek dagang dan hak cipta, proyek ini **tidak pernah** menyertakan logo klub resmi MLB (`mlbstatic.com`), foto pemain, ataupun teks narasi play-by-play bahasa Inggris MLBAM (`description`), melainkan hanya ringkasan berdasarkan angka statistik faktual.
  - Cache lokal (`mlb_cache.sqlite3`) dibatasi ketat pada **TTL maksimal 24 jam** untuk mencegah pengarsipan permanen, dengan konkurensi permintaan yang dibatasi secara konservatif (`max_workers=4`).
  - Hosting web publik atau penggunaan komersial memerlukan lisensi data komersial terpisah dari penyedia data resmi MLB.
