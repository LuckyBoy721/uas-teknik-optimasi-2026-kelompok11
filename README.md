# Studi Kasus Teknik Optimasi 2026 - Kelompok 11

Repositori ini berisi kode program Python, hasil komputasi, dan laporan tugas Take-Home Case Study mata kuliah Teknik Optimasi (Semester Gasal 2026/2027, Prodi S1 Sains Data, Universitas Negeri Surabaya).

## Identitas Kelompok 11

- **Anggota 1**: Muhammad Radifan Asyauri (NIM `23031554114`)
- **Anggota 2**: Moch Akbar Hanafi (NIM `23031554018`)
- **Dataset Tahap 2**: `Data_3` (`T = 180` siklus)
- **Skenario Bagian B**: Skenario 3 (Pembatasan Jadwal Bengkel & Kapasitas Gardu)

## Ringkasan Hasil Optimasi

| Tahap | Kondisi Normal (Bagian A) | Skenario 3 (Bagian B) | Selisih |
| :--- | :--- | :--- | :--- |
| **Tahap 1 (Penugasan)** | `Z_1A = 750` ribu Rp | `Z_1B = 975` ribu Rp (`Rute_D` -> `Dummy`) | `+225` ribu Rp (`+30,00%`) |
| **Tahap 2 (ILP `Data_3`)** | Ganti di `t = 80`, *Fast* `72/180` (`40,00%`), `Z_2A = 9.054,89` ribu Rp | Ganti di `t = 90`, *Fast* `72/180` (`40,00%`), `Z_2B = 9.144,35` ribu Rp | `+89,46` ribu Rp (`+0,99%`) |

![Profil Kapasitas Baterai Data_3](output/profil_kapasitas_data3.png)

## Cara Menjalankan

Buat virtual environment, instal dependensi dari `requirements.txt`, lalu jalankan skrip optimasi:

```bash
uv venv .venv
uv pip install --python .venv/bin/python -r requirements.txt
.venv/bin/python optimasi_ev_kelompok11.py
```

Jika ingin merender ulang laporan PDF dari sumber HTML (memerlukan `chromium` terpasang di sistem):

```bash
.venv/bin/python build_report.py
```

## Daftar Berkas

- `optimasi_ev_kelompok11.py`: Solver Assignment Problem (`scipy.optimize.linear_sum_assignment`), pelacak langkah reduksi baris-kolom Metode Hungarian, solver ILP (`scipy.optimize.milp`), pembuatan grafik, dan validasi kendala.
- `build_report.py`: Generator HTML/CSS dan render PDF ke `Laporan_UAS_Optimasi_Kelompok11.pdf`.
- `laporan_kelompok11.html`: Sumber HTML laporan.
- `Laporan_UAS_Optimasi_Kelompok11.pdf`: Laporan akhir yang sudah dirender.
- `Dataset_Optimasi_EV.xlsx` & `UAS Optimasi 2026.pdf`: Berkas dataset dan soal studi kasus.
- `output/`: Berkas grafik `profil_kapasitas_data3.png` dan ringkasan numerik `results_summary.json`.
- `assets/logo_unesa.png`: Logo UNESA untuk halaman sampul laporan.
