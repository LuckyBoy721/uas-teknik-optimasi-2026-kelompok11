"""Bangun laporan HTML akademis dan render ke PDF menggunakan Chromium headless."""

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


def sigma_html(top: str, bot: str) -> str:
    return (
        f'<span class="sigma-box">'
        f'<span class="sig-top">{top}</span>'
        f'<span class="sig-sym">&sum;</span>'
        f'<span class="sig-bot">{bot}</span>'
        f'</span>'
    )


def render_matrix_table(
    matrix: list[list[float]],
    row_labels: list[str],
    col_labels: list[str],
    caption: str,
    highlight_pairs: list[tuple[int, int]] | None = None,
) -> str:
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


def render_numbered_code(source_code: str) -> str:
    lines = source_code.rstrip("\n").splitlines()
    rows = []
    for idx, line in enumerate(lines, 1):
        escaped = html.escape(line) if line else "&nbsp;"
        rows.append(
            f'<div class="code-line">'
            f'<span class="ln">{idx}</span>'
            f'<span class="lc">{escaped}</span>'
            f'</div>'
        )
    return '<div class="code-wrap">' + "".join(rows) + "</div>"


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
        '<p class="mat-group-title"><b>Langkah Reduksi Metode Hungarian pada Bagian 1A (Kondisi Normal)</b></p>'
        '<div class="matrix-grid">'
        + render_matrix_table(h1a["initial"], short_rows_1a, short_routes, "1. Matriks Awal (<i>c<sub>ij</sub></i>)")
        + render_matrix_table(h1a["after_row"], short_rows_1a, short_routes, f"2. Reduksi Baris (min: {', '.join(str(int(x)) for x in h1a['row_mins'])})")
        + render_matrix_table(h1a["after_col"], short_rows_1a, short_routes, f"3. Reduksi Kolom (min: {', '.join(str(int(x)) for x in h1a['col_mins'])})")
        + render_matrix_table(h1a["final_reduced"], short_rows_1a, short_routes, f"4. Akhir (3 garis, &theta; = {h1a['adjustments'][0]['theta']:.0f})", h1a["matching"])
        + "</div>"
    )

    mat_1b_html = (
        '<p class="mat-group-title"><b>Langkah Reduksi Metode Hungarian pada Bagian 1B (Skenario 3, Dummy M = 500)</b></p>'
        '<div class="matrix-grid">'
        + render_matrix_table(h1b["initial"], short_rows_1b, short_routes, "1. Matriks Awal Skenario 3 (<i>M</i> = 500)")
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

    code_html = render_numbered_code(source_code)

    return f"""<!DOCTYPE html>
<html lang="id">
<head>
<meta charset="utf-8">
<title>Laporan UAS Teknik Optimasi - Kelompok 11</title>
<style>
  @page {{
    size: A4;
    margin: 22mm 22mm 20mm 22mm;
    @top-left {{
      content: "Laporan Studi Kasus Teknik Optimasi";
      font-family: "Liberation Serif", "Times New Roman", Georgia, serif;
      font-size: 8.5pt;
      color: #64748b;
    }}
    @top-right {{
      content: "Kelompok 11 (Data_3 | Skenario 3)";
      font-family: "Liberation Serif", "Times New Roman", Georgia, serif;
      font-size: 8.5pt;
      color: #64748b;
    }}
    @bottom-center {{
      content: "Halaman " counter(page);
      font-family: "Liberation Serif", "Times New Roman", Georgia, serif;
      font-size: 9pt;
      color: #475569;
    }}
  }}
  @page :first {{
    margin: 22mm 24mm 20mm 24mm;
    @top-left {{ content: none; }}
    @top-right {{ content: none; }}
    @bottom-center {{ content: none; }}
  }}
  * {{ box-sizing: border-box; }}
  body {{
    font-family: "Liberation Serif", "Times New Roman", Georgia, serif;
    font-size: 10.5pt;
    line-height: 1.55;
    color: #0f172a;
    margin: 0;
  }}

  /* Halaman Sampul Klasik Akademis */
  .cover {{
    page-break-after: always;
    display: flex;
    flex-direction: column;
    align-items: center;
    justify-content: space-between;
    min-height: 250mm;
    text-align: center;
    padding: 4mm 0;
  }}
  .cover-top .label {{
    font-size: 12pt;
    font-weight: bold;
    letter-spacing: 0.8px;
    text-transform: uppercase;
    margin: 0;
  }}
  .cover-top .course {{
    font-size: 11pt;
    margin: 4px 0 0 0;
    color: #1e293b;
  }}
  .cover-title {{
    margin: 6mm 0;
  }}
  .cover-title h1 {{
    font-size: 15.5pt;
    line-height: 1.4;
    margin: 0 auto;
    max-width: 154mm;
    text-transform: uppercase;
    letter-spacing: 0.2px;
  }}
  .cover-title .sub {{
    margin-top: 10px;
    font-size: 11pt;
    font-style: italic;
    color: #334155;
  }}
  .cover-logo img {{
    width: 46mm;
    height: auto;
  }}
  .cover-authors {{
    width: 100%;
    max-width: 128mm;
    font-size: 11pt;
  }}
  .cover-authors .by {{
    font-weight: bold;
    margin-bottom: 8px;
    text-transform: uppercase;
    font-size: 10pt;
    letter-spacing: 0.5px;
  }}
  .cover-authors table {{
    width: 100%;
    border-collapse: collapse;
    margin: 0 auto 12px auto;
  }}
  .cover-authors td {{
    padding: 3px 6px;
    text-align: left;
  }}
  .cover-authors td.nim {{
    text-align: right;
    font-variant-numeric: tabular-nums;
    width: 34mm;
  }}
  .cover-lecturer {{
    margin-top: 10px;
    padding-top: 8px;
    border-top: 1px solid #94a3b8;
    font-size: 10pt;
    color: #1e293b;
  }}
  .cover-bottom {{
    font-size: 11pt;
    font-weight: bold;
    line-height: 1.45;
    text-transform: uppercase;
  }}

  /* Heading dan Paragraf */
  h1.sec {{
    font-size: 13pt;
    color: #0f172a;
    border-bottom: 1.5px solid #1e3a8a;
    padding-bottom: 3px;
    margin: 14px 0 8px 0;
    page-break-after: avoid;
  }}
  h2.subsec {{
    font-size: 11pt;
    color: #1e3a8a;
    margin: 12px 0 5px 0;
    page-break-after: avoid;
  }}
  p {{
    margin: 0 0 8px 0;
    text-align: justify;
  }}
  ul, ol {{
    margin: 4px 0 10px 0;
    padding-left: 20px;
  }}
  li {{ margin-bottom: 3px; }}
  code {{
    font-family: "DejaVu Sans Mono", "Liberation Mono", monospace;
    font-size: 9pt;
    background: #f1f5f9;
    padding: 1px 3px;
    border-radius: 2px;
  }}

  /* Matematika ala LaTeX */
  .math-sym {{
    font-family: "DejaVu Sans", "Liberation Sans", sans-serif;
    font-size: 9.8pt;
  }}
  .eq-box {{
    background: #f8fafc;
    border-left: 2.5px solid #1e3a8a;
    padding: 8px 12px;
    margin: 8px 0 10px 0;
    page-break-inside: avoid;
  }}
  .eq-row {{
    display: flex;
    justify-content: space-between;
    align-items: center;
    margin: 5px 0;
    gap: 10px;
  }}
  .eq-expr {{
    flex: 1;
    text-align: center;
    font-size: 10.5pt;
  }}
  .eq-expr-left {{
    flex: 1;
    text-align: left;
    font-size: 10pt;
  }}
  .eq-num {{
    width: 28px;
    text-align: right;
    font-size: 9.5pt;
    color: #475569;
  }}
  .sigma-box {{
    display: inline-flex;
    flex-direction: column;
    align-items: center;
    vertical-align: middle;
    line-height: 1.0;
    margin: 0 2px;
  }}
  .sig-top, .sig-bot {{
    font-size: 7pt;
    font-style: normal;
  }}
  .sig-sym {{
    font-size: 13pt;
    line-height: 0.95;
  }}
  .cases-wrap {{
    display: inline-flex;
    align-items: center;
    vertical-align: middle;
    text-align: left;
  }}
  .cases-brace {{
    font-family: "DejaVu Sans", sans-serif;
    font-size: 25pt;
    font-weight: 200;
    line-height: 1;
    margin: 0 5px 0 3px;
  }}
  .cases-lines {{
    display: flex;
    flex-direction: column;
    gap: 2px;
    font-size: 10pt;
  }}

  /* Tabel Ilmiah (Judul di Atas) */
  .tbl-cap {{
    font-size: 9.5pt;
    font-weight: bold;
    color: #0f172a;
    margin: 8px 0 4px 0;
    page-break-after: avoid;
  }}
  table.data-tbl {{
    width: 100%;
    border-collapse: collapse;
    margin: 0 0 10px 0;
    font-size: 9.3pt;
    page-break-inside: avoid;
  }}
  table.data-tbl th, table.data-tbl td {{
    border-top: 1px solid #cbd5e1;
    border-bottom: 1px solid #cbd5e1;
    padding: 5px 7px;
  }}
  table.data-tbl thead th {{
    border-top: 1.5px solid #0f172a;
    border-bottom: 1.5px solid #0f172a;
    background: #f8fafc;
    color: #0f172a;
    text-align: left;
  }}
  table.data-tbl td.num, table.data-tbl th.num {{
    text-align: right;
    font-variant-numeric: tabular-nums;
  }}
  table.data-tbl tr.tot-row td {{
    font-weight: bold;
    border-top: 1.5px solid #0f172a;
    border-bottom: 1.5px solid #0f172a;
    background: #f8fafc;
  }}

  /* Matriks Hungarian */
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
    margin: 4px 0 10px 0;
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

  /* Gambar */
  .fig-box {{
    margin: 10px 0;
    text-align: center;
    page-break-inside: avoid;
  }}
  .fig-box img {{
    width: 100%;
    max-width: 164mm;
    border: 1px solid #cbd5e1;
  }}
  .fig-cap {{
    font-size: 9pt;
    color: #334155;
    margin-top: 4px;
  }}
  .page-break {{ page-break-before: always; }}

  /* Lampiran Kode Bernomor Baris */
  .code-wrap {{
    border: 1px solid #cbd5e1;
    background: #f8fafc;
    padding: 6px 0;
    font-family: "DejaVu Sans Mono", "Liberation Mono", monospace;
    font-size: 6.9pt;
    line-height: 1.35;
  }}
  .code-line {{
    display: flex;
    padding: 0 8px 0 0;
  }}
  .code-line:nth-child(even) {{
    background: #f1f5f9;
  }}
  .ln {{
    width: 28px;
    flex-shrink: 0;
    text-align: right;
    padding-right: 7px;
    color: #64748b;
    border-right: 1px solid #cbd5e1;
    margin-right: 8px;
    user-select: none;
  }}
  .lc {{
    white-space: pre-wrap;
    word-break: break-word;
    flex: 1;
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
    <p class="label">Laporan Take-Home Case Study</p>
    <p class="course">Mata Kuliah Teknik Optimasi &bull; Semester Gasal 2026/2027</p>
  </div>

  <div class="cover-title">
    <h1>Optimasi Penugasan Armada dan Penjadwalan Penggantian serta Mode Pengisian Baterai Kendaraan Listrik (EV)</h1>
    <div class="sub">Kelompok 11: Dataset <code>Data_3</code> dan Skenario 3 (Pembatasan Jadwal Bengkel dan Kapasitas Gardu)</div>
  </div>

  <div class="cover-logo">
    <img src="assets/logo_unesa.png" alt="Logo UNESA">
  </div>

  <div class="cover-authors">
    <div class="by">Disusun oleh Kelompok 11</div>
    <table>
      <tr><td>1. {html.escape(MEMBERS[0]['name'])}</td><td class="nim">NIM {html.escape(MEMBERS[0]['nim'])}</td></tr>
      <tr><td>2. {html.escape(MEMBERS[1]['name'])}</td><td class="nim">NIM {html.escape(MEMBERS[1]['nim'])}</td></tr>
    </table>
    <div class="cover-lecturer">
      Dosen Pengampu: <b>Dr. Belgis Ainatul Iza, S.Si., M.Mat.</b>
    </div>
  </div>

  <div class="cover-bottom">
    Program Studi S1 Sains Data<br>
    Fakultas Matematika dan Ilmu Pengetahuan Alam<br>
    Universitas Negeri Surabaya<br>
    2026
  </div>
</section>

<h1 class="sec">Bab I. Formulasi Model Matematis</h1>

<h2 class="subsec">1.1 Tahap 1: Masalah Penugasan Armada (Assignment Problem)</h2>
<p>
  Pada Tahap 1, kami memasangkan empat unit paket baterai <i>i</i> &isin; {{1, 2, 3, 4}} (<code>Baterai_1</code> sampai <code>Baterai_4</code>) ke empat rute pengiriman <i>j</i> &isin; {{1, 2, 3, 4}} (<code>Rute_A</code> sampai <code>Rute_D</code>). Biaya operasional <i>c<sub>ij</sub></i> (dalam ribu Rupiah) diambil langsung dari sheet <code>Matriks_Penugasan</code>. Variabel keputusan biner <i>x<sub>ij</sub></i> &isin; {{0, 1}} bernilai 1 jika <code>Baterai_i</code> melayani <code>Rute_j</code>, dan 0 jika tidak.
</p>
<div class="eq-box">
  <div class="eq-row">
    <div class="eq-expr">
      min <i>Z</i><sub>1A</sub> = {sigma_html("4", "<i>i</i>=1")} {sigma_html("4", "<i>j</i>=1")} <i>c<sub>ij</sub> x<sub>ij</sub></i>
    </div>
    <div class="eq-num">(1)</div>
  </div>
  <div class="eq-row">
    <div class="eq-expr">
      {sigma_html("4", "<i>j</i>=1")} <i>x<sub>ij</sub></i> = 1 &nbsp;(&forall;<i>i</i> &isin; {{1, 2, 3, 4}}), &nbsp;&nbsp;&nbsp;
      {sigma_html("4", "<i>i</i>=1")} <i>x<sub>ij</sub></i> = 1 &nbsp;(&forall;<i>j</i> &isin; {{1, 2, 3, 4}})
    </div>
    <div class="eq-num">(2)</div>
  </div>
</div>
<p>
  Pada <b>Bagian 1B (Skenario 3)</b>, unit <code>Baterai_2</code> masuk perawatan darurat sehingga armada yang beroperasi tinggal tiga unit (<code>Baterai_1</code>, <code>Baterai_3</code>, dan <code>Baterai_4</code>). Agar matriks penugasan tetap bujursangkar 4 &times; 4, kami mengganti baris <code>Baterai_2</code> dengan satu baris semu (<code>Dummy</code>) berbiaya penalti <i>c</i><sub>Dummy,<i>j</i></sub> = <i>M</i> = 500 untuk seluruh rute <i>j</i>, sedangkan bentuk fungsi tujuan <i>Z</i><sub>1B</sub> dan kendala (2) tetap sama.
</p>

<h2 class="subsec">1.2 Tahap 2: Penjadwalan Penggantian &amp; Mode Pengisian Baterai (ILP)</h2>
<p>
  Tahap 2 memodelkan unit baterai pada sheet <code>Data_3</code> selama <i>T</i> = 180 siklus (<i>t</i> = 1, ..., 180). Tiap siklus memiliki laju penurunan kapasitas dasar &delta;<sub><i>t</i></sub> = <i>C</i><sub><i>t</i>&minus;1</sub><sup>raw</sup> &minus; <i>C</i><sub><i>t</i></sub><sup>raw</sup> (dengan &delta;<sub>1</sub> = 0), biaya pengisian normal <i>c<sub>t</sub></i><sup>norm</sup>, biaya pengisian cepat <i>c<sub>t</sub></i><sup>fast</sup>, dan biaya ganti baterai <i>c<sub>t</sub></i><sup>rep</sup> (ribu Rupiah). Kapasitas awal ditetapkan <i>C</i><sub>0</sub> = 100%, dengan penalti degradasi <i>Fast Charging</i> &gamma; = 0,15% per siklus.
</p>
<p>
  Kami mendefinisikan tiga variabel per siklus: <i>y<sub>t</sub></i> &isin; {{0, 1}} bernilai 1 jika baterai diganti pada awal siklus <i>t</i>, <i>z<sub>t</sub></i> &isin; {{0, 1}} bernilai 1 jika menggunakan <i>Fast Charging</i> (0 jika <i>Normal Charging</i>), serta <i>C<sub>t</sub></i> &isin; [0, 100] sebagai kapasitas efektif baterai (%) pada akhir siklus <i>t</i>.
</p>
<div class="eq-box">
  <div class="eq-row">
    <div class="eq-expr">
      min <i>Z</i><sub>2</sub> = {sigma_html("180", "<i>t</i>=1")} &nbsp;[ <i>c<sub>t</sub></i><sup>norm</sup>(1 &minus; <i>z<sub>t</sub></i>) + <i>c<sub>t</sub></i><sup>fast</sup> <i>z<sub>t</sub></i> + <i>c<sub>t</sub></i><sup>rep</sup> <i>y<sub>t</sub></i> ]
    </div>
    <div class="eq-num">(3)</div>
  </div>
  <div class="eq-row">
    <div class="eq-expr">
      <i>C<sub>t</sub></i> =
      <span class="cases-wrap">
        <span class="cases-brace">&#123;</span>
        <span class="cases-lines">
          <span>100, &nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp; jika <i>y<sub>t</sub></i> = 1</span>
          <span><i>C</i><sub><i>t</i>&minus;1</sub> &minus; &delta;<sub><i>t</i></sub> &minus; 0,15 <i>z<sub>t</sub></i>, &nbsp;&nbsp;&nbsp; jika <i>y<sub>t</sub></i> = 0</span>
        </span>
      </span>
    </div>
    <div class="eq-num">(4)</div>
  </div>
  <div class="eq-row">
    <div class="eq-expr-left">
      <b>Linearisasi Big-<i>M</i> (<i>M</i> = 100) untuk (4):</b>
      <i>C<sub>t</sub></i> &le; <i>C</i><sub><i>t</i>&minus;1</sub> &minus; &delta;<sub><i>t</i></sub> &minus; 0,15 <i>z<sub>t</sub></i> + 100 <i>y<sub>t</sub></i>, &nbsp;
      <i>C<sub>t</sub></i> &ge; <i>C</i><sub><i>t</i>&minus;1</sub> &minus; &delta;<sub><i>t</i></sub> &minus; 0,15 <i>z<sub>t</sub></i> &minus; 100 <i>y<sub>t</sub></i>, &nbsp;
      <i>C<sub>t</sub></i> &le; 100, &nbsp; dan &nbsp; <i>C<sub>t</sub></i> &ge; 100 <i>y<sub>t</sub></i>.
    </div>
    <div class="eq-num">(5)</div>
  </div>
  <div class="eq-row">
    <div class="eq-expr-left">
      <b>Kendala Operasional (2A):</b> &nbsp;
      <i>C<sub>t</sub></i> &ge; 70 (&forall;<i>t</i>), &nbsp;&nbsp;
      {sigma_html("180", "<i>t</i>=1")} <i>y<sub>t</sub></i> &le; 2, &nbsp;&nbsp;
      {sigma_html("180", "<i>t</i>=1")} <i>z<sub>t</sub></i> &le; <span class="math-sym">&lfloor;</span>0,40 &times; 180<span class="math-sym">&rfloor;</span> = 72.
    </div>
    <div class="eq-num">(6)</div>
  </div>
</div>
<p>
  Pada <b>Bagian 2B (Skenario 3)</b>, kami menambahkan dua kendala jadwal bengkel dan kapasitas gardu:
</p>
<div class="eq-box">
  <div class="eq-row">
    <div class="eq-expr">
      <i>y<sub>t</sub></i> = 0 &nbsp;(&forall;<i>t</i> &notin; {{15, 30, 45, ..., 180}}), &nbsp;&nbsp;&nbsp;
      <i>z<sub>t</sub></i> + <i>z</i><sub><i>t</i>+1</sub> &le; 1 &nbsp;(&forall;<i>t</i> = 1, ..., 179)
    </div>
    <div class="eq-num">(7)</div>
  </div>
</div>

<h1 class="sec">Bab II. Hasil Komputasi dan Analisis Sensitivitas</h1>

<h2 class="subsec">2.1 Hasil Tahap 1 dan Verifikasi Metode Hungarian</h2>
<p>
  Kami menyelesaikan model Tahap 1 dengan <code>scipy.optimize.linear_sum_assignment</code> dan memverifikasi setiap langkahnya lewat reduksi baris-kolom Metode Hungarian. Kedua cara memberikan hasil sama persis: biaya minimum <b><i>Z</i><sub>1A</sub> = 750</b> ribu Rupiah pada kondisi normal dan <b><i>Z</i><sub>1B</sub> = 975</b> ribu Rupiah pada Skenario 3, naik <b>&Delta;<i>Z</i><sub>1</sub> = +225</b> ribu Rupiah (<b>+30,00%</b>).
</p>
<div class="tbl-cap">Tabel 1. Perbandingan Alokasi Optimal dan Biaya Penugasan Armada (Tahap 1A vs Tahap 1B)</div>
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
  Jika dilihat pada matriks akhir Bagian 1A, terdapat empat kombinasi pasangan optimal bernilai total 750 karena selisih biaya antarrute pada pasangan {{<code>Baterai_1</code>, <code>Baterai_3</code>}} di <code>Rute_C</code>/<code>Rute_D</code> dan pasangan {{<code>Baterai_2</code>, <code>Baterai_4</code>}} di <code>Rute_A</code>/<code>Rute_B</code> bernilai sama. Pola serupa muncul di Bagian 1B antara <code>Baterai_1</code> dan <code>Baterai_4</code> pada <code>Rute_A</code> dan <code>Rute_B</code> dengan total biaya tetap 975.
</p>
<p>
  Ketika <code>Baterai_2</code> masuk perawatan darurat, model memilih melepaskan <code>Rute_D (Berat)</code> ke baris <code>Dummy</code> (penalti 500) dan mengisi <code>Rute_A</code>, <code>Rute_B</code>, serta <code>Rute_C</code> dengan total biaya riil 475 ribu Rupiah. Mengorbankan <code>Rute_D</code> memberi kerugian terkecil karena biaya layanan unit aktif di <code>Rute_D</code> sudah tinggi (245 sampai 275), sehingga selisih penalti bersihnya (500 &minus; 260 = 240) jauh lebih rendah daripada membuang <code>Rute_A</code> (500 &minus; 120 = 380).
</p>

{mat_1a_html}
{mat_1b_html}

<div class="page-break"></div>
<h2 class="subsec">2.2 Hasil Tahap 2 (ILP) dan Analisis Sensitivitas Skenario 3</h2>
<p>
  Model ILP pada sheet <code>Data_3</code> (180 siklus) kami selesaikan hingga optimal global menggunakan <code>scipy.optimize.milp</code> (solver HiGHS), lalu seluruh kendala pada persamaan (4) hingga (7) kami uji ulang secara numerik. Tabel 2 merangkum keputusan dan rincian biaya kedua skenario.
</p>
<div class="tbl-cap">Tabel 2. Perbandingan Keputusan Optimal dan Rincian Biaya Siklus Hidup (Bagian 2A vs Bagian 2B)</div>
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
  Pada <code>Data_3</code>, tarif <i>Fast Charging</i> selalu lebih murah daripada <i>Normal Charging</i> sepanjang 180 siklus, dengan selisih hemat 12,96 ribu Rupiah di <i>t</i> = 1 sampai 15,58 ribu Rupiah di <i>t</i> = 180. Karena itulah kedua skenario menghabiskan penuh kuota 72 siklus <i>Fast Charging</i> (40,00%) dan cukup mengganti baterai 1 kali saja meski kuota mengizinkan 2 kali. Pada kondisi normal (2A), penggantian jatuh di <i>t</i> = 80 karena degradasi dasar sesudah ganti (<i>t</i> = 81..180) sebesar 25,94% masih menyisakan ruang 4,06% di atas batas aman 70%, cukup untuk menanggung 27 penalti <i>Fast Charging</i> (4,05%) hingga kapasitas akhir berhenti di 70,01%.
</p>
<p>
  Di Skenario 3 (2B), siklus <i>t</i> = 80 tertutup karena bengkel hanya buka tiap kelipatan 15 siklus. Mengapa solver menggeser penggantian ke <b><i>t</i> = 90</b> alih-alih memajukannya ke <i>t</i> = 75? Kami menguji simulasi paksa di <i>t</i> = 75 dan menemukan bahwa degradasi dasar pada <i>t</i> = 76..180 mencapai 27,11%, sehingga sisa ruang di atas batas 70% menyusut menjadi 2,89% atau hanya cukup untuk 19 siklus <i>Fast Charging</i> sesudah <i>t</i> = 75. Bersama batas anti-konsekutif di paruh awal (37 siklus), total <i>Fast Charging</i> jika mengganti di <i>t</i> = 75 turun menjadi 57 siklus dengan biaya 9.305,96 ribu Rupiah, lebih mahal 161,61 ribu Rupiah dibanding <i>t</i> = 90. Sebaliknya, menunda penggantian ke <i>t</i> = 90 memangkas degradasi dasar paruh kedua menjadi 24,04% sehingga kuota penuh 72 siklus tetap terpakai (32 sebelum <i>t</i> = 90 dan 40 mulai <i>t</i> = 90).
</p>
<p>
  Dari perhitungan kami, aturan Skenario 3 menaikkan total biaya sebesar <b>&Delta;<i>Z</i><sub>2</sub> = +89,46 ribu Rupiah</b> (+0,99%). Tambahan biaya ini terutama berasal dari naiknya tarif penggantian baterai dari <i>t</i> = 80 ke <i>t</i> = 90 sebesar 2.018,90 &minus; 1.951,15 = +67,75 ribu Rupiah, ditambah selisih biaya pengisian sebesar +32,00 &minus; 10,29 = +21,71 ribu Rupiah akibat bergesernya 12 slot <i>Fast Charging</i> ke siklus akhir yang bertarif sedikit lebih tinggi.
</p>

<h1 class="sec">Bab III. Kesimpulan</h1>
<p>
  Dari hasil optimasi dua tahap untuk Kelompok 11, aturan Skenario 3 menaikkan biaya pada kedua tahap tanpa mengurangi pemanfaatan kuota <i>Fast Charging</i>. Pada Tahap 1, absennya <code>Baterai_2</code> menaikkan biaya penugasan dari <i>Z</i><sub>1A</sub> = 750 menjadi <i>Z</i><sub>1B</sub> = 975 ribu Rupiah (&Delta;<i>Z</i><sub>1</sub> = +225 ribu Rupiah atau +30,00%) karena <code>Rute_D (Berat)</code> tidak dapat terlayani oleh tiga baterai tersisa. Pada Tahap 2 (<code>Data_3</code>), pembatasan jadwal bengkel kelipatan 15 siklus menggeser penggantian baterai dari <i>t</i> = 80 (<i>Z</i><sub>2A</sub> = 9.054,89 ribu Rupiah) ke <i>t</i> = 90 (<i>Z</i><sub>2B</sub> = 9.144,35 ribu Rupiah) dengan tambahan biaya &Delta;<i>Z</i><sub>2</sub> = +89,46 ribu Rupiah (+0,99%), sementara kapasitas akhir tetap aman di 70,11% dan <i>Fast Charging</i> tetap 72 siklus (40,00%).
</p>
<p>
  Untuk menekan penalti rute tidak terlayani saat perawatan darurat, pengelola armada sebaiknya menyiapkan unit sewa sementara untuk <code>Rute_D</code> selama biaya sewanya di bawah selisih penalti bersih <i>M</i> &minus; <i>c</i><sub><i>i</i>,4</sub>, yakni 225 sampai 255 ribu Rupiah. Untuk pengelolaan baterai tipe <code>Data_3</code> di bawah jadwal bengkel 15-siklus dan gardu anti-konsekutif, penggantian lebih hemat ditempatkan pada <i>t</i> = 90 daripada <i>t</i> = 75 dengan pengisian cepat selang-seling yang lebih rapat setelah penggantian (40 siklus pada <i>t</i> = 90..180).
</p>

<div class="page-break"></div>
<h1 class="sec">Lampiran 1. Tabel Kontribusi Pembagian Tugas Kelompok</h1>
<p><b>Identitas Anggota Kelompok 11 (2 Anggota):</b></p>
<ul>
  <li><b>Agt. 1</b> : {html.escape(MEMBERS[0]['name'])} (NIM: {html.escape(MEMBERS[0]['nim'])})</li>
  <li><b>Agt. 2</b> : {html.escape(MEMBERS[1]['name'])} (NIM: {html.escape(MEMBERS[1]['nim'])})</li>
</ul>
<div class="tbl-cap">Tabel 3. Pembagian Tugas dan Persentase Kontribusi Anggota Kelompok 11</div>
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
    <tr><td>4</td><td>Penyusunan Laporan (Bab I sampai III &amp; Lampiran)</td><td class="num">50%</td><td class="num">50%</td><td class="num">100%</td></tr>
    <tr><td>5</td><td>Verifikasi Numerik &amp; Pemeriksaan Akhir Kode</td><td class="num">50%</td><td class="num">50%</td><td class="num">100%</td></tr>
    <tr class="tot-row">
      <td colspan="2">Rata-Rata Kontribusi Keseluruhan per Anggota</td>
      <td class="num">50%</td>
      <td class="num">50%</td>
      <td class="num">100%</td>
    </tr>
  </tbody>
</table>
<p class="note-small">Catatan: Kelompok 11 beranggotakan 2 orang, sehingga kolom kontribusi disesuaikan untuk Agt. 1 dan Agt. 2 dengan jumlah tiap baris dan rata-rata keseluruhan tepat 100%.</p>

<div class="page-break"></div>
<h1 class="sec">Lampiran 2. Kode Sumber Python (<code>optimasi_ev_kelompok11.py</code>)</h1>
{code_html}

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
