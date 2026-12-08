"""Bangun laporan HTML dan render ke PDF menggunakan Chromium headless."""

from pathlib import Path
import html
import json
import subprocess


BASE_DIR = Path(__file__).resolve().parent
SUMMARY_PATH = BASE_DIR / "output" / "results_summary.json"
CODE_PATH = BASE_DIR / "optimasi_ev_kelompok11.py"
HTML_PATH = BASE_DIR / "laporan_kelompok11.html"
PDF_PATH = BASE_DIR / "Laporan_UAS_Optimasi_Kelompok11.pdf"

MEMBERS = [
    {"name": "Muhammad Radifan Asyauri", "nim": "23031554114"},
    {"name": "Moch Akbar Hanafi", "nim": "23031554018"},
]


def fmt_num(val: float, decimals: int = 2) -> str:
    formatted = f"{val:,.{decimals}f}"
    return formatted.replace(",", "_").replace(".", ",").replace("_", ".")


def render_matrix_table(matrix: list[list[float]], row_labels: list[str], col_labels: list[str], caption: str, highlight_pairs: list[tuple[int, int]] | None = None) -> str:
    pair_set = set(tuple(p) for p in highlight_pairs) if highlight_pairs else set()
    headers = "".join(f"<th>{html.escape(c)}</th>" for c in col_labels)
    body_rows = []
    for i, r_label in enumerate(row_labels):
        cells = []
        for j, val in enumerate(matrix[i]):
            cls = ' class="hl-cell"' if (i, j) in pair_set else ""
            txt = f"{val:.0f}" if abs(val - round(val)) < 1e-6 else f"{val:.2f}"
            cells.append(f"<td{cls}>{txt}</td>")
        body_rows.append(f"<tr><th>{html.escape(r_label)}</th>{''.join(cells)}</tr>")
    return (
        f'<div class="matrix-box">'
        f'<div class="matrix-cap">{caption}</div>'
        f'<table class="mat-tbl"><thead><tr><th>Unit / Rute</th>{headers}</tr></thead>'
        f'<tbody>{"".join(body_rows)}</tbody></table></div>'
    )


def build_html(summary: dict, source_code: str) -> str:
    s1a = summary["stage1"]["stage1a"]
    s1b = summary["stage1"]["stage1b"]
    h1a = s1a["hungarian"]
    h1b = s1b["hungarian"]
    s2a = summary["stage2a"]
    s2b = summary["stage2b"]
    delta_z1 = summary["stage1"]["delta_z1"]
    delta_z2 = summary["delta_z2"]
    pct_z1 = 100.0 * delta_z1 / s1a["total_cost"]
    pct_z2 = 100.0 * delta_z2 / s2a["total_cost"]

    short_routes = ["Rute_A", "Rute_B", "Rute_C", "Rute_D"]
    short_rows_1a = ["Baterai_1", "Baterai_2", "Baterai_3", "Baterai_4"]
    short_rows_1b = ["Baterai_1", "Baterai_3", "Baterai_4", "Dummy"]

    mat_1a_html = (
        '<p class="mat-group-title"><b>Ringkasan Langkah Reduksi Metode Hungarian: Bagian 1A (Kondisi Normal)</b></p>'
        '<div class="matrix-grid">'
        + render_matrix_table(h1a["initial"], short_rows_1a, short_routes, "1. Matriks Awal (<i>c<sub>ij</sub></i>)")
        + render_matrix_table(h1a["after_row"], short_rows_1a, short_routes, f"2. Reduksi Baris (min: {', '.join(str(int(x)) for x in h1a['row_mins'])})")
        + render_matrix_table(h1a["after_col"], short_rows_1a, short_routes, f"3. Reduksi Kolom (min: {', '.join(str(int(x)) for x in h1a['col_mins'])})")
        + render_matrix_table(h1a["final_reduced"], short_rows_1a, short_routes, f"4. Akhir (3 garis, &theta; = {h1a['adjustments'][0]['theta']:.0f})", h1a["matching"])
        + "</div>"
    )

    mat_1b_html = (
        '<p class="mat-group-title"><b>Ringkasan Langkah Reduksi Metode Hungarian: Bagian 1B (Skenario 3, Dummy M = 500)</b></p>'
        '<div class="matrix-grid">'
        + render_matrix_table(h1b["initial"], short_rows_1b, short_routes, "1. Matriks Awal Skenario 3 (M = 500)")
        + render_matrix_table(h1b["after_row"], short_rows_1b, short_routes, f"2. Reduksi Baris (min: {', '.join(str(int(x)) for x in h1b['row_mins'])})")
        + render_matrix_table(h1b["adjustments"][0]["matrix"], short_rows_1b, short_routes, f"3. Iterasi 1 (2 garis, &theta; = {h1b['adjustments'][0]['theta']:.0f})")
        + render_matrix_table(h1b["final_reduced"], short_rows_1b, short_routes, f"4. Akhir (3 garis, &theta; = {h1b['adjustments'][1]['theta']:.0f})", h1b["matching"])
        + "</div>"
    )

    pairs_1a_map = {p[0]: (p[1], p[2]) for p in s1a["pairs"]}
    pairs_1b_map = {p[0]: (p[1], p[2]) for p in s1b["pairs"]}

    stage1_rows = []
    for unit in ["Baterai_1", "Baterai_2", "Baterai_3", "Baterai_4", "Dummy (Tidak Terlayani)"]:
        r1a, c1a = pairs_1a_map.get(unit, ("Tidak dipakai", None))
        r1b, c1b = pairs_1b_map.get(unit, ("Perawatan Darurat", None))
        c1a_str = fmt_num(c1a, 0) if c1a is not None else "-"
        c1b_str = fmt_num(c1b, 0) if c1b is not None else "-"
        stage1_rows.append(
            f"<tr><td>{html.escape(unit)}</td><td>{html.escape(r1a)}</td><td class='num'>{c1a_str}</td>"
            f"<td>{html.escape(r1b)}</td><td class='num'>{c1b_str}</td></tr>"
        )

    diff_norm = s2b["cost_normal"] - s2a["cost_normal"]
    diff_fast = s2b["cost_fast"] - s2a["cost_fast"]
    diff_rep = s2b["cost_replacement"] - s2a["cost_replacement"]

    code_escaped = html.escape(source_code)

    return f"""<!DOCTYPE html>
<html lang="id">
<head>
<meta charset="utf-8">
<title>Laporan UAS Teknik Optimasi - Kelompok 11</title>
<style>
  @page {{
    size: A4;
    margin: 20mm 20mm 20mm 20mm;
    @bottom-center {{
      content: "Halaman " counter(page);
      font-family: "Liberation Serif", "Times New Roman", Georgia, serif;
      font-size: 9pt;
      color: #475569;
    }}
  }}
  @page :first {{
    @bottom-center {{ content: none; }}
  }}
  * {{ box-sizing: border-box; }}
  body {{
    font-family: "Liberation Serif", "Times New Roman", Georgia, serif;
    font-size: 10.5pt;
    line-height: 1.5;
    color: #0f172a;
    margin: 0;
  }}
  .cover {{
    page-break-after: always;
    display: flex;
    flex-direction: column;
    align-items: center;
    justify-content: space-between;
    min-height: 252mm;
    text-align: center;
    padding: 8mm 6mm;
  }}
  .cover-top h3 {{
    margin: 0;
    font-size: 13pt;
    letter-spacing: 0.4px;
    text-transform: uppercase;
  }}
  .cover-top p {{
    margin: 4px 0 0 0;
    font-size: 10.5pt;
    color: #334155;
  }}
  .cover-title {{
    margin: 12mm 0;
  }}
  .cover-title .tag {{
    display: inline-block;
    border: 1px solid #1e3a8a;
    color: #1e3a8a;
    padding: 3px 12px;
    font-size: 9.5pt;
    font-weight: bold;
    letter-spacing: 0.6px;
    margin-bottom: 10px;
  }}
  .cover-title h1 {{
    font-size: 16pt;
    line-height: 1.35;
    margin: 0 auto;
    max-width: 155mm;
    color: #0f172a;
  }}
  .cover-title .sub {{
    margin-top: 8px;
    font-size: 11pt;
    color: #334155;
  }}
  .cover-logo img {{
    width: 44mm;
    height: auto;
  }}
  .cover-meta {{
    width: 100%;
    max-width: 140mm;
    border-top: 1.5px solid #0f172a;
    border-bottom: 1.5px solid #0f172a;
    padding: 10px 0;
    text-align: left;
    font-size: 10.5pt;
  }}
  .cover-meta table {{
    width: 100%;
    border-collapse: collapse;
  }}
  .cover-meta td {{
    padding: 3px 6px;
    vertical-align: top;
  }}
  .cover-meta td.lbl {{
    width: 44mm;
    font-weight: bold;
  }}
  .cover-bottom {{
    font-size: 11pt;
    font-weight: bold;
    line-height: 1.4;
  }}

  h1.sec {{
    font-size: 13pt;
    color: #0f172a;
    border-bottom: 1.5px solid #1e3a8a;
    padding-bottom: 3px;
    margin: 16px 0 8px 0;
    page-break-after: avoid;
  }}
  h2.subsec {{
    font-size: 11pt;
    color: #1e3a8a;
    margin: 12px 0 6px 0;
    page-break-after: avoid;
  }}
  p {{
    margin: 0 0 8px 0;
    text-align: justify;
  }}
  ul, ol {{
    margin: 4px 0 10px 0;
    padding-left: 18px;
  }}
  li {{ margin-bottom: 3px; }}
  .math-block {{
    background: #f8fafc;
    border-left: 3px solid #1e3a8a;
    padding: 7px 12px;
    margin: 6px 0 10px 0;
    font-size: 10pt;
    page-break-inside: avoid;
  }}
  .math-line {{
    margin: 3px 0;
  }}
  table.data-tbl {{
    width: 100%;
    border-collapse: collapse;
    margin: 8px 0 12px 0;
    font-size: 9.5pt;
    page-break-inside: avoid;
  }}
  table.data-tbl th, table.data-tbl td {{
    border: 1px solid #cbd5e1;
    padding: 5px 7px;
  }}
  table.data-tbl thead th {{
    background: #eff6ff;
    color: #0f172a;
    text-align: left;
  }}
  table.data-tbl td.num, table.data-tbl th.num {{
    text-align: right;
    font-variant-numeric: tabular-nums;
  }}
  table.data-tbl tr.tot-row td {{
    font-weight: bold;
    background: #f8fafc;
  }}
  .mat-group-title {{
    margin: 10px 0 4px 0;
    font-size: 9.5pt;
    color: #0f172a;
    page-break-after: avoid;
  }}
  .matrix-grid {{
    display: grid;
    grid-template-columns: 1fr 1fr;
    gap: 8px;
    margin: 6px 0 10px 0;
    page-break-inside: avoid;
  }}
  .matrix-box {{
    border: 1px solid #cbd5e1;
    padding: 5px;
    background: #ffffff;
  }}
  .matrix-cap {{
    font-size: 8.5pt;
    font-weight: bold;
    color: #1e3a8a;
    margin-bottom: 4px;
  }}
  table.mat-tbl {{
    width: 100%;
    border-collapse: collapse;
    font-size: 8.5pt;
    text-align: center;
  }}
  table.mat-tbl th, table.mat-tbl td {{
    border: 1px solid #e2e8f0;
    padding: 2.5px 4px;
  }}
  table.mat-tbl thead th, table.mat-tbl tbody th {{
    background: #f1f5f9;
    font-weight: bold;
  }}
  table.mat-tbl td.hl-cell {{
    background: #dbeafe;
    font-weight: bold;
    color: #1e3a8a;
  }}
  .fig-box {{
    margin: 10px 0;
    text-align: center;
    page-break-inside: avoid;
  }}
  .fig-box img {{
    width: 100%;
    max-width: 168mm;
    border: 1px solid #cbd5e1;
  }}
  .fig-cap {{
    font-size: 9pt;
    color: #334155;
    margin-top: 4px;
  }}
  .page-break {{ page-break-before: always; }}
  pre.code-box {{
    font-family: "DejaVu Sans Mono", "Liberation Mono", monospace;
    font-size: 7.4pt;
    line-height: 1.35;
    background: #f8fafc;
    border: 1px solid #cbd5e1;
    padding: 8px 10px;
    white-space: pre-wrap;
    word-break: break-word;
  }}
  .note-small {{
    font-size: 8.8pt;
    color: #475569;
  }}
</style>
</head>
<body>

<section class="cover">
  <div class="cover-top">
    <h3>Universitas Negeri Surabaya</h3>
    <p>Fakultas Matematika dan Ilmu Pengetahuan Alam &bull; Program Studi S1 Sains Data</p>
  </div>

  <div class="cover-title">
    <div class="tag">TAKE-HOME CASE STUDY &bull; SEMESTER GASAL 2026/2027</div>
    <h1>Optimasi Penugasan Armada dan Penjadwalan Penggantian serta Mode Pengisian Baterai Kendaraan Listrik (EV)</h1>
    <div class="sub">Studi Kasus Kelompok 11: Dataset <code>Data_3</code> dan Skenario 3 (Pembatasan Jadwal Bengkel dan Kapasitas Gardu)</div>
  </div>

  <div class="cover-logo">
    <img src="assets/logo_unesa.png" alt="Logo UNESA">
  </div>

  <div class="cover-meta">
    <table>
      <tr><td class="lbl">Mata Kuliah</td><td>: Teknik Optimasi</td></tr>
      <tr><td class="lbl">Dosen Pengampu</td><td>: Dr. Belgis Ainatul Iza, S.Si., M.Mat.</td></tr>
      <tr><td class="lbl">Kelompok</td><td>: Kelompok 11 (Skenario 3, Dataset <code>Data_3</code>)</td></tr>
      <tr><td class="lbl">Anggota 1</td><td>: {html.escape(MEMBERS[0]['name'])} (NIM: {html.escape(MEMBERS[0]['nim'])})</td></tr>
      <tr><td class="lbl">Anggota 2</td><td>: {html.escape(MEMBERS[1]['name'])} (NIM: {html.escape(MEMBERS[1]['nim'])})</td></tr>
    </table>
  </div>

  <div class="cover-bottom">
    PROGRAM STUDI S1 SAINS DATA<br>
    UNIVERSITAS NEGERI SURABAYA<br>
    2026
  </div>
</section>

<h1 class="sec">Bab I. Formulasi Model Matematis</h1>

<h2 class="subsec">1.1 Tahap 1: Masalah Penugasan Armada (Assignment Problem)</h2>
<p>
  Tahap 1 memasangkan empat unit paket baterai <i>i</i> &isin; {{1, 2, 3, 4}} (<code>Baterai_1</code> sampai <code>Baterai_4</code>) ke empat rute pengiriman <i>j</i> &isin; {{1, 2, 3, 4}} (<code>Rute_A</code> sampai <code>Rute_D</code>) berdasarkan biaya operasional <i>c<sub>ij</sub></i> (dalam ribu Rupiah) pada sheet <code>Matriks_Penugasan</code>.
</p>
<div class="math-block">
  <div class="math-line"><b>Variabel Keputusan (1A):</b> <i>x<sub>ij</sub></i> &isin; {{0, 1}}, bernilai 1 jika <code>Baterai_i</code> ditugaskan ke <code>Rute_j</code>, dan 0 jika tidak.</div>
  <div class="math-line"><b>Fungsi Tujuan (1A):</b> min <i>Z</i><sub>1A</sub> = &sum;<sub><i>i</i>=1..4</sub> &sum;<sub><i>j</i>=1..4</sub> <i>c<sub>ij</sub> x<sub>ij</sub></i></div>
  <div class="math-line"><b>Kendala Penugasan Satu-ke-Satu (1A):</b> &sum;<sub><i>j</i>=1..4</sub> <i>x<sub>ij</sub></i> = 1 (&forall;<i>i</i> &isin; {{1..4}}) dan &sum;<sub><i>i</i>=1..4</sub> <i>x<sub>ij</sub></i> = 1 (&forall;<i>j</i> &isin; {{1..4}}).</div>
</div>
<p>
  Pada <b>Bagian 1B (Skenario 3)</b>, unit <code>Baterai_2</code> menjalani perawatan darurat sehingga hanya tiga unit aktif yang tersedia (<code>Baterai_1</code>, <code>Baterai_3</code>, <code>Baterai_4</code>). Untuk mempertahankan matriks bujursangkar 4 &times; 4, baris <code>Baterai_2</code> diganti dengan satu baris semu (<code>Dummy</code>) berbiaya penalti tidak terlayani <i>c</i><sub>Dummy,<i>j</i></sub> = <i>M</i> = 500 untuk seluruh <i>j</i> &isin; {{1, 2, 3, 4}}, sedangkan fungsi tujuan <i>Z</i><sub>1B</sub> dan kendala satu-ke-satu tetap mengikuti struktur Bagian 1A.
</p>

<h2 class="subsec">1.2 Tahap 2: Penjadwalan Penggantian &amp; Mode Pengisian Baterai (ILP)</h2>
<p>
  Tahap 2 memodelkan operasi unit fokus <code>Data_3</code> selama <i>T</i> = 180 siklus (<i>t</i> = 1, ..., 180). Parameter tiap siklus terdiri atas penurunan kapasitas dasar &delta;<sub><i>t</i></sub> = <i>C</i><sub><i>t</i>&minus;1</sub><sup>raw</sup> &minus; <i>C</i><sub><i>t</i></sub><sup>raw</sup> (dengan &delta;<sub>1</sub> = 0), biaya pengisian normal <i>c</i><sub><i>t</i></sub><sup>norm</sup>, biaya pengisian cepat <i>c</i><sub><i>t</i></sub><sup>fast</sup>, dan biaya penggantian baterai <i>c</i><sub><i>t</i></sub><sup>rep</sup> (ribu Rupiah), dengan penalti degradasi pengisian cepat &gamma; = 0,15% per siklus dan kapasitas awal <i>C</i><sub>0</sub> = 100%.
</p>
<div class="math-block">
  <div class="math-line"><b>Variabel Keputusan (2A):</b> <i>y<sub>t</sub></i> &isin; {{0, 1}} (1 jika baterai diganti pada awal siklus <i>t</i>), <i>z<sub>t</sub></i> &isin; {{0, 1}} (1 jika memilih <i>Fast Charging</i> pada siklus <i>t</i>, 0 jika <i>Normal Charging</i>), dan <i>C<sub>t</sub></i> &isin; [0, 100] (kapasitas efektif akhir siklus <i>t</i> dalam %).</div>
  <div class="math-line"><b>Fungsi Tujuan (2A):</b> min <i>Z</i><sub>2</sub> = &sum;<sub><i>t</i>=1..180</sub> [ <i>c<sub>t</sub></i><sup>norm</sup>(1 &minus; <i>z<sub>t</sub></i>) + <i>c<sub>t</sub></i><sup>fast</sup> <i>z<sub>t</sub></i> + <i>c<sub>t</sub></i><sup>rep</sup> <i>y<sub>t</sub></i> ]</div>
  <div class="math-line"><b>Linearisasi Dinamika Kapasitas (Big-<i>M</i>, <i>M</i> = 100):</b></div>
  <div class="math-line">&bull; <i>C<sub>t</sub></i> &le; <i>C</i><sub><i>t</i>&minus;1</sub> &minus; &delta;<sub><i>t</i></sub> &minus; 0,15 <i>z<sub>t</sub></i> + 100 <i>y<sub>t</sub></i>, &nbsp; <i>C<sub>t</sub></i> &ge; <i>C</i><sub><i>t</i>&minus;1</sub> &minus; &delta;<sub><i>t</i></sub> &minus; 0,15 <i>z<sub>t</sub></i> &minus; 100 <i>y<sub>t</sub></i> &nbsp; (&forall;<i>t</i> = 1..180)</div>
  <div class="math-line">&bull; <i>C<sub>t</sub></i> &le; 100 dan <i>C<sub>t</sub></i> &ge; 100 <i>y<sub>t</sub></i> (memastikan kapasitas tepat ter-reset ke 100% saat <i>y<sub>t</sub></i> = 1)</div>
  <div class="math-line"><b>Kendala Operasional (2A):</b></div>
  <div class="math-line">&bull; Batas aman kapasitas: <i>C<sub>t</sub></i> &ge; 70 (&forall;<i>t</i> = 1..180)</div>
  <div class="math-line">&bull; Kuota penggantian baterai: &sum;<sub><i>t</i>=1..180</sub> <i>y<sub>t</sub></i> &le; 2</div>
  <div class="math-line">&bull; Kuota <i>Fast Charging</i>: &sum;<sub><i>t</i>=1..180</sub> <i>z<sub>t</sub></i> &le; &lfloor;0,40 &times; 180&rfloor; = 72</div>
</div>
<p>
  Pada <b>Bagian 2B (Skenario 3)</b>, dua kendala tambahan diberlakukan pada model 2A:
</p>
<ul>
  <li>Pembatasan jadwal bengkel kelipatan 15 siklus: <i>y<sub>t</sub></i> = 0 untuk seluruh <i>t</i> &notin; {{15, 30, 45, ..., 180}}.</li>
  <li>Larangan <i>Fast Charging</i> pada dua siklus berturut-turut: <i>z<sub>t</sub></i> + <i>z</i><sub><i>t</i>+1</sub> &le; 1 untuk seluruh <i>t</i> = 1, ..., 179.</li>
</ul>

<h1 class="sec">Bab II. Hasil Komputasi dan Analisis Sensitivitas</h1>

<h2 class="subsec">2.1 Hasil Tahap 1 dan Verifikasi Metode Hungarian</h2>
<p>
  Penyelesaian dengan <code>scipy.optimize.linear_sum_assignment</code> dan verifikasi reduksi baris-kolom Metode Hungarian sama-sama menghasilkan total biaya minimum <b><i>Z</i><sub>1A</sub> = 750</b> ribu Rupiah pada kondisi normal dan <b><i>Z</i><sub>1B</sub> = 975</b> ribu Rupiah pada Skenario 3. Selisih biaya akibat gangguan adalah <b>&Delta;<i>Z</i><sub>1</sub> = +225</b> ribu Rupiah (naik <b>30,00%</b>).
</p>
<table class="data-tbl">
  <thead>
    <tr>
      <th>Unit Baterai</th>
      <th>Rute Optimal 1A (Normal)</th>
      <th class="num">Biaya 1A (rb Rp)</th>
      <th>Rute Optimal 1B (Skenario 3)</th>
      <th class="num">Biaya 1B (rb Rp)</th>
    </tr>
  </thead>
  <tbody>
    {''.join(stage1_rows)}
    <tr class="tot-row">
      <td colspan="2">Total Biaya Penugasan Tahap 1</td>
      <td class="num">{fmt_num(s1a['total_cost'], 0)}</td>
      <td>Selisih &Delta;<i>Z</i><sub>1</sub> = +{fmt_num(delta_z1, 0)} (+{fmt_num(pct_z1)}%)</td>
      <td class="num">{fmt_num(s1b['total_cost'], 0)}</td>
    </tr>
  </tbody>
</table>
<p>
  Pada matriks tereduksi akhir 1A, terdapat empat kombinasi solusi optimal alternatif dengan total biaya identik 750 (pasangan {{<code>Baterai_1</code>, <code>Baterai_3</code>}} dapat bertukar antara <code>Rute_C</code> dan <code>Rute_D</code>, serta {{<code>Baterai_2</code>, <code>Baterai_4</code>}} dapat bertukar antara <code>Rute_A</code> dan <code>Rute_B</code> karena selisih biaya antar-rute pada kedua pasang tersebut sama). Pada 1B, hal serupa terjadi antara <code>Baterai_1</code> dan <code>Baterai_4</code> pada <code>Rute_A</code> dan <code>Rute_B</code> (total tetap 975).
</p>
<p>
  Secara operasional, ketika <code>Baterai_2</code> keluar dari layanan, model mengorbankan <code>Rute_D (Berat)</code> kepada baris <code>Dummy</code> (penalti 500). Keputusan ini meminimalkan kerugian karena biaya layanan <code>Rute_D</code> oleh unit aktif berkisar 245 sampai 275, sedangkan selisih penalti bersih jika <code>Dummy</code> ditempatkan di <code>Rute_A</code> (500 &minus; 120 = 380) jauh lebih besar dibanding selisih pada <code>Rute_D</code> (500 &minus; 260 = 240). Tiga unit aktif otomatis mengisi rute berbiaya lebih rendah (<code>Rute_A</code>, <code>Rute_B</code>, <code>Rute_C</code>) dengan jumlah biaya riil 475 ribu Rupiah.
</p>

{mat_1a_html}
{mat_1b_html}

<div class="page-break"></div>
<h2 class="subsec">2.2 Hasil Tahap 2 (ILP) dan Analisis Sensitivitas Skenario 3</h2>
<p>
  Kedua model ILP untuk <code>Data_3</code> (180 siklus) diselesaikan hingga optimal global menggunakan <code>scipy.optimize.milp</code> (solver HiGHS) dan seluruh kendala diverifikasi bernilai benar. Ringkasan kuantitatif Bagian 2A dan 2B disajikan pada tabel berikut.
</p>
<table class="data-tbl">
  <thead>
    <tr>
      <th>Metrik Keputusan &amp; Biaya</th>
      <th class="num">Bagian 2A (Normal)</th>
      <th class="num">Bagian 2B (Skenario 3)</th>
      <th class="num">Perubahan (&Delta;)</th>
    </tr>
  </thead>
  <tbody>
    <tr><td>Siklus Penggantian Baterai (<i>y<sub>t</sub></i> = 1)</td><td class="num"><i>t</i> = 80 (1 kali)</td><td class="num"><i>t</i> = 90 (1 kali)</td><td class="num">+10 siklus</td></tr>
    <tr><td>Jumlah Siklus <i>Fast Charging</i> (<i>z<sub>t</sub></i> = 1)</td><td class="num">{s2a['fast_count']} / 180 ({fmt_num(s2a['fast_pct'])}%)</td><td class="num">{s2b['fast_count']} / 180 ({fmt_num(s2b['fast_pct'])}%)</td><td class="num">0 siklus</td></tr>
    <tr><td>Distribusi <i>Fast Charging</i> (Sebelum / Mulai Siklus Ganti)</td><td class="num">44 / 28 siklus</td><td class="num">32 / 40 siklus</td><td class="num">&minus;12 / +12 siklus</td></tr>
    <tr><td>Kapasitas Sebelum Penggantian (<i>C</i><sub><i>t</i>* &minus; 1</sub>)</td><td class="num">75,65% (<i>t</i> = 79)</td><td class="num">74,98% (<i>t</i> = 89)</td><td class="num">&minus;0,67 poin %</td></tr>
    <tr><td>Kapasitas Minimum / Akhir Siklus (<i>t</i> = 180)</td><td class="num">{fmt_num(s2a['min_capacity'])}%</td><td class="num">{fmt_num(s2b['min_capacity'])}%</td><td class="num">+0,10 poin %</td></tr>
    <tr><td>Biaya <i>Normal Charging</i> (ribu Rupiah)</td><td class="num">{fmt_num(s2a['cost_normal'])}</td><td class="num">{fmt_num(s2b['cost_normal'])}</td><td class="num">{fmt_num(diff_norm)}</td></tr>
    <tr><td>Biaya <i>Fast Charging</i> (ribu Rupiah)</td><td class="num">{fmt_num(s2a['cost_fast'])}</td><td class="num">{fmt_num(s2b['cost_fast'])}</td><td class="num">+{fmt_num(diff_fast)}</td></tr>
    <tr><td>Biaya Penggantian Baterai (ribu Rupiah)</td><td class="num">{fmt_num(s2a['cost_replacement'])}</td><td class="num">{fmt_num(s2b['cost_replacement'])}</td><td class="num">+{fmt_num(diff_rep)}</td></tr>
    <tr class="tot-row"><td>Total Biaya Siklus Hidup <i>Z</i><sub>2</sub> (ribu Rupiah)</td><td class="num">{fmt_num(s2a['total_cost'])}</td><td class="num">{fmt_num(s2b['total_cost'])}</td><td class="num">+{fmt_num(delta_z2)} (+{fmt_num(pct_z2)}%)</td></tr>
  </tbody>
</table>

<div class="fig-box">
  <img src="output/profil_kapasitas_data3.png" alt="Profil Kapasitas Baterai Data_3">
  <div class="fig-cap"><b>Gambar 1.</b> Profil kapasitas efektif <i>C<sub>t</sub></i> terhadap siklus <i>t</i> (atas) dan jadwal pemilihan <i>Fast Charging</i> (bawah) pada Bagian 2A dan Bagian 2B.</div>
</div>

<p>
  Pada <code>Data_3</code>, tarif <i>Fast Charging</i> lebih murah daripada <i>Normal Charging</i> di seluruh horizon (selisih hemat 12,96 ribu Rupiah pada <i>t</i> = 1 hingga 15,58 ribu Rupiah pada <i>t</i> = 180). Karena itu, kedua skenario memanfaatkan seluruh kuota 72 siklus <i>Fast Charging</i> (40,00%) dan hanya melakukan 1 kali penggantian baterai meski kuota mengizinkan 2 kali. Pada kondisi normal (2A), penggantian di <i>t</i> = 80 dipilih karena degradasi dasar pasca-penggantian (<i>t</i> = 81..180) sebesar 25,94% menyisakan margin 4,06% di atas batas aman 70%, cukup untuk menampung 27 penalti <i>Fast Charging</i> (4,05%) dengan kapasitas akhir tepat 70,01%.
</p>
<p>
  Pada Skenario 3 (2B), siklus <i>t</i> = 80 terlarang karena bukan kelipatan 15. Alih-alih memajukan penggantian ke <i>t</i> = 75, solver menggeser penggantian ke <b><i>t</i> = 90</b>. Jika penggantian dimajukan ke <i>t</i> = 75, degradasi dasar pada <i>t</i> = 76..180 mencapai 27,11%, sehingga margin kapasitas di atas 70% menyusut menjadi 2,89% dan hanya cukup untuk 19 siklus <i>Fast Charging</i> setelah <i>t</i> = 75 (total 57 siklus <i>Fast Charging</i>: 37 siklus sebelum <i>t</i> = 75 dan 20 siklus mulai <i>t</i> = 75, dengan total biaya 9.305,96 ribu Rupiah atau lebih mahal 161,61 ribu Rupiah dibanding <i>t</i> = 90). Sebaliknya, menggeser penggantian ke <i>t</i> = 90 memangkas degradasi pasca-penggantian menjadi 24,04%, sehingga 40 siklus <i>Fast Charging</i> dapat ditempatkan pada paruh kedua dan total kuota 72 siklus tetap terpenuhi.
</p>
<p>
  Secara finansial, pembatasan bengkel dan larangan pengisian cepat berurutan menaikkan total biaya sebesar <b>&Delta;<i>Z</i><sub>2</sub> = +89,46 ribu Rupiah</b> (+0,99%). Kenaikan ini terutama bersumber dari tarif penggantian yang lebih mahal saat baterai diganti pada <i>t</i> = 90 dibanding <i>t</i> = 80 (<i>c</i><sub>90</sub><sup>rep</sup> &minus; <i>c</i><sub>80</sub><sup>rep</sup> = 2.018,90 &minus; 1.951,15 = +67,75 ribu Rupiah), ditambah selisih komposisi tarif pengisian akibat pergeseran 12 slot <i>Fast Charging</i> ke paruh kedua (+32,00 &minus; 10,29 = +21,71 ribu Rupiah).
</p>

<h1 class="sec">Bab III. Kesimpulan</h1>
<p>
  Optimasi dua tahap pada Kelompok 11 menunjukkan bahwa gangguan operasional Skenario 3 meningkatkan biaya pada kedua tahap, tetapi tidak mengubah kapasitas penggunaan <i>Fast Charging</i> secara keseluruhan. Pada Tahap 1, absennya <code>Baterai_2</code> menaikkan biaya penugasan dari <i>Z</i><sub>1A</sub> = 750 menjadi <i>Z</i><sub>1B</sub> = 975 ribu Rupiah (&Delta;<i>Z</i><sub>1</sub> = +225 ribu Rupiah atau +30,00%) karena <code>Rute_D (Berat)</code> tidak dapat dilayani oleh armada tersisa. Pada Tahap 2 (<code>Data_3</code>), aturan bengkel kelipatan 15 siklus menggeser penggantian tunggal dari <i>t</i> = 80 (<i>Z</i><sub>2A</sub> = 9.054,89 ribu Rupiah) ke <i>t</i> = 90 (<i>Z</i><sub>2B</sub> = 9.144,35 ribu Rupiah), sehingga menimbulkan tambahan biaya siklus hidup &Delta;<i>Z</i><sub>2</sub> = +89,46 ribu Rupiah (+0,99%) sambil tetap menjaga kapasitas akhir di atas ambang 70% (70,11%) dan kuota <i>Fast Charging</i> pada 72 siklus (40,00%).
</p>
<p>
  Sebagai rekomendasi operasional, manajemen disarankan menyiapkan unit cadangan atau kontrak sewa baterai khusus rute berat selama periode perawatan darurat apabila biaya pengadaan sementara di bawah selisih penalti bersih <i>M</i> &minus; <i>c</i><sub><i>i</i>,4</sub> = 225 hingga 255 ribu Rupiah agar <code>Rute_D</code> tetap beroperasi. Untuk penjadwalan pengisian baterai tipe <code>Data_3</code> di bawah aturan gardu anti-konsekutif dan bengkel 15-siklus, penggantian sebaiknya dijadwalkan pada <i>t</i> = 90 (bukan <i>t</i> = 75) dengan pola <i>Fast Charging</i> selang-seling yang lebih padat setelah penggantian (40 siklus pada <i>t</i> = 90..180) guna menjaga penghematan tarif pengisian tanpa melanggar batas aman kapasitas 70%.
</p>

<div class="page-break"></div>
<h1 class="sec">Lampiran 1. Tabel Kontribusi Pembagian Tugas Kelompok</h1>
<p><b>Keterangan Identitas Anggota Kelompok 11 (2 Anggota):</b></p>
<ul>
  <li><b>Agt. 1</b> : {html.escape(MEMBERS[0]['name'])} (NIM: {html.escape(MEMBERS[0]['nim'])})</li>
  <li><b>Agt. 2</b> : {html.escape(MEMBERS[1]['name'])} (NIM: {html.escape(MEMBERS[1]['nim'])})</li>
</ul>
<table class="data-tbl">
  <thead>
    <tr>
      <th>No.</th>
      <th>Komponen Tugas dan Tanggung Jawab</th>
      <th class="num">Agt. 1</th>
      <th class="num">Agt. 2</th>
      <th class="num">Total</th>
    </tr>
  </thead>
  <tbody>
    <tr><td>1</td><td>Formulasi Model Matematis (Tahap 1 &amp; 2)</td><td class="num">50%</td><td class="num">50%</td><td class="num">100%</td></tr>
    <tr><td>2</td><td>Pemrograman Python (Solver ILP &amp; Visualisasi)</td><td class="num">50%</td><td class="num">50%</td><td class="num">100%</td></tr>
    <tr><td>3</td><td>Eksperimen Skenario &amp; Analisis Sensitivitas</td><td class="num">50%</td><td class="num">50%</td><td class="num">100%</td></tr>
    <tr><td>4</td><td>Penyusunan Laporan (Bab I&ndash;III &amp; Lampiran)</td><td class="num">50%</td><td class="num">50%</td><td class="num">100%</td></tr>
    <tr><td>5</td><td>Verifikasi Numerik &amp; Pemeriksaan Akhir Kode</td><td class="num">50%</td><td class="num">50%</td><td class="num">100%</td></tr>
    <tr class="tot-row">
      <td colspan="2">Rata-Rata Kontribusi Keseluruhan per Anggota</td>
      <td class="num">50%</td>
      <td class="num">50%</td>
      <td class="num">100%</td>
    </tr>
  </tbody>
</table>
<p class="note-small">Catatan: Kelompok 11 pada kelas ini beranggotakan 2 orang, sehingga kolom kontribusi disesuaikan untuk Agt. 1 dan Agt. 2 dengan jumlah tiap baris dan rata-rata keseluruhan tepat 100%.</p>

<div class="page-break"></div>
<h1 class="sec">Lampiran 2. Kode Sumber Python (<code>optimasi_ev_kelompok11.py</code>)</h1>
<pre class="code-box">{code_escaped}</pre>

</body>
</html>
"""


def main() -> None:
    summary = json.loads(SUMMARY_PATH.read_text(encoding="utf-8"))
    source_code = CODE_PATH.read_text(encoding="utf-8")
    html_text = build_html(summary, source_code)
    HTML_PATH.write_text(html_text, encoding="utf-8")

    cmd = [
        "chromium",
        "--headless",
        "--disable-gpu",
        "--user-data-dir=/tmp/chromium_pdf_profile",
        "--no-pdf-header-footer",
        f"--print-to-pdf={PDF_PATH}",
        HTML_PATH.resolve().as_uri(),
    ]
    subprocess.run(cmd, check=True)
    print(f"HTML ditulis ke: {HTML_PATH.name}")
    print(f"PDF dirender ke: {PDF_PATH.name}")


if __name__ == "__main__":
    main()
