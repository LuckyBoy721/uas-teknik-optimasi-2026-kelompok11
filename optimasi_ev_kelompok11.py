"""Optimasi Armada & Penjadwalan Baterai EV - Kelompok 11 (Data_3, Skenario 3)."""

from pathlib import Path
import json
import math
import os

os.environ.setdefault("MPLCONFIGDIR", "/tmp/mpl_cache")

import numpy as np
import openpyxl
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from scipy import sparse
from scipy.optimize import Bounds, LinearConstraint, linear_sum_assignment, milp


BASE_DIR = Path(__file__).resolve().parent
DATA_FILE = BASE_DIR / "Dataset_Optimasi_EV.xlsx"
OUT_DIR = BASE_DIR / "output"

BATTERIES = ["Baterai_1", "Baterai_2", "Baterai_3", "Baterai_4"]
ROUTES = ["Rute_A (Ringan)", "Rute_B (Menengah)", "Rute_C (Jarak Jauh)", "Rute_D (Berat)"]
GAMMA_FAST = 0.15
CAP_MIN = 70.0
CAP_MAX = 100.0
BIG_M = 100.0
MAX_REPLACEMENTS = 2
FAST_SHARE_LIMIT = 0.40
DUMMY_PENALTY = 500.0
WORKSHOP_INTERVAL = 15


def load_dataset(path: Path) -> tuple[np.ndarray, dict[str, np.ndarray]]:
    wb = openpyxl.load_workbook(path, data_only=True)

    ws1 = wb["Matriks_Penugasan"]
    cost_rows = []
    for row in ws1.iter_rows(min_row=13, max_row=16, min_col=2, max_col=5, values_only=True):
        cost_rows.append([float(v) for v in row])
    cost_matrix = np.array(cost_rows, dtype=float)

    ws3 = wb["Data_3"]
    rows = list(ws3.iter_rows(min_row=2, values_only=True))
    rows = [r for r in rows if r[0] is not None]
    data3 = {
        "t": np.array([int(r[0]) for r in rows], dtype=int),
        "c_raw": np.array([float(r[1]) for r in rows], dtype=float),
        "delta": np.array([float(r[2]) for r in rows], dtype=float),
        "c_norm": np.array([float(r[3]) for r in rows], dtype=float),
        "c_fast": np.array([float(r[4]) for r in rows], dtype=float),
        "c_rep": np.array([float(r[5]) for r in rows], dtype=float),
    }
    return cost_matrix, data3


def _min_line_cover(zero_mask: np.ndarray) -> tuple[np.ndarray, np.ndarray, list[tuple[int, int]]]:
    """Cari penutup baris-kolom minimum menggunakan teorema Konig (max bipartite matching)."""
    n = zero_mask.shape[0]
    match_col = [-1] * n

    def bpm(u: int, seen: list[bool]) -> bool:
        for v in range(n):
            if zero_mask[u, v] and not seen[v]:
                seen[v] = True
                if match_col[v] == -1 or bpm(match_col[v], seen):
                    match_col[v] = u
                    return True
        return False

    for u in range(n):
        bpm(u, [False] * n)

    row_matched = [False] * n
    for v, u in enumerate(match_col):
        if u != -1:
            row_matched[u] = True

    marked_rows = [not row_matched[i] for i in range(n)]
    marked_cols = [False] * n
    changed = True
    while changed:
        changed = False
        for i in range(n):
            if marked_rows[i]:
                for j in range(n):
                    if zero_mask[i, j] and not marked_cols[j]:
                        marked_cols[j] = True
                        changed = True
        for j in range(n):
            if marked_cols[j] and match_col[j] != -1 and not marked_rows[match_col[j]]:
                marked_rows[match_col[j]] = True
                changed = True

    covered_rows = np.array([not m for m in marked_rows], dtype=bool)
    covered_cols = np.array(marked_cols, dtype=bool)
    matching = [(u, v) for v, u in enumerate(match_col) if u != -1]
    return covered_rows, covered_cols, matching


def hungarian_trace(cost: np.ndarray) -> dict:
    """Jalankan reduksi baris-kolom Metode Hungarian dan catat tiap langkahnya."""
    mat = cost.astype(float).copy()
    row_mins = mat.min(axis=1, keepdims=True)
    after_row = mat - row_mins

    col_mins = after_row.min(axis=0, keepdims=True)
    after_col = after_row - col_mins

    work = after_col.copy()
    adjustments = []
    n = work.shape[0]

    while True:
        zero_mask = np.isclose(work, 0.0, atol=1e-9)
        cov_r, cov_c, matching = _min_line_cover(zero_mask)
        line_count = int(cov_r.sum() + cov_c.sum())
        if line_count == n and len(matching) == n:
            break
        uncovered = work[np.ix_(~cov_r, ~cov_c)]
        theta = float(uncovered.min())
        for i in range(n):
            for j in range(n):
                if not cov_r[i] and not cov_c[j]:
                    work[i, j] -= theta
                elif cov_r[i] and cov_c[j]:
                    work[i, j] += theta
        adjustments.append({
            "covered_rows": [int(i) for i in np.where(cov_r)[0]],
            "covered_cols": [int(j) for j in np.where(cov_c)[0]],
            "line_count": line_count,
            "theta": theta,
            "matrix": work.copy().tolist(),
        })

    matching_sorted = sorted(matching, key=lambda x: x[0])
    total = float(sum(cost[i, j] for i, j in matching_sorted))
    return {
        "initial": cost.tolist(),
        "row_mins": row_mins.ravel().tolist(),
        "after_row": after_row.tolist(),
        "col_mins": col_mins.ravel().tolist(),
        "after_col": after_col.tolist(),
        "adjustments": adjustments,
        "final_reduced": work.tolist(),
        "matching": matching_sorted,
        "total_cost": total,
    }


def solve_stage1(cost_matrix: np.ndarray) -> dict:
    # Tahap 1A: kondisi normal 4x4
    r_1a, c_1a = linear_sum_assignment(cost_matrix)
    pairs_1a = [(BATTERIES[i], ROUTES[j], float(cost_matrix[i, j])) for i, j in zip(r_1a, c_1a)]
    z_1a = float(cost_matrix[r_1a, c_1a].sum())
    trace_1a = hungarian_trace(cost_matrix)

    # Tahap 1B (Skenario 3): Baterai_2 tidak tersedia, ganti baris dengan Dummy penalti M=500
    labels_1b = ["Baterai_1", "Baterai_3", "Baterai_4", "Dummy (Tidak Terlayani)"]
    cost_1b = np.vstack([
        cost_matrix[0],
        cost_matrix[2],
        cost_matrix[3],
        np.full(cost_matrix.shape[1], DUMMY_PENALTY, dtype=float),
    ])
    r_1b, c_1b = linear_sum_assignment(cost_1b)
    pairs_1b = [(labels_1b[i], ROUTES[j], float(cost_1b[i, j])) for i, j in zip(r_1b, c_1b)]
    z_1b = float(cost_1b[r_1b, c_1b].sum())
    trace_1b = hungarian_trace(cost_1b)

    return {
        "stage1a": {
            "row_labels": BATTERIES,
            "col_labels": ROUTES,
            "pairs": pairs_1a,
            "total_cost": z_1a,
            "hungarian": trace_1a,
        },
        "stage1b": {
            "row_labels": labels_1b,
            "col_labels": ROUTES,
            "pairs": pairs_1b,
            "total_cost": z_1b,
            "hungarian": trace_1b,
        },
        "delta_z1": z_1b - z_1a,
    }


def solve_stage2_ilp(data: dict[str, np.ndarray], scenario3: bool = False) -> dict:
    """Selesaikan ILP penjadwalan penggantian & mode pengisian dengan scipy.optimize.milp."""
    T = len(data["t"])
    delta = data["delta"]
    c_norm = data["c_norm"]
    c_fast = data["c_fast"]
    c_rep = data["c_rep"]

    # Urutan variabel: y_0..y_{T-1}, z_0..z_{T-1}, C_0..C_{T-1} (indeks 0 merepresentasikan siklus t=1)
    n_vars = 3 * T
    y_off, z_off, c_off = 0, T, 2 * T

    obj = np.zeros(n_vars, dtype=float)
    obj[y_off:y_off + T] = c_rep
    obj[z_off:z_off + T] = c_fast - c_norm
    const_norm = float(c_norm.sum())

    integrality = np.zeros(n_vars, dtype=int)
    integrality[:2 * T] = 1

    lb = np.zeros(n_vars, dtype=float)
    ub = np.ones(n_vars, dtype=float)
    lb[c_off:c_off + T] = CAP_MIN
    ub[c_off:c_off + T] = CAP_MAX

    if scenario3:
        # Skenario 3: penggantian hanya diizinkan pada kelipatan 15 siklus
        for idx, cycle in enumerate(data["t"]):
            if cycle % WORKSHOP_INTERVAL != 0:
                ub[y_off + idx] = 0.0

    rows, cols, vals = [], [], []
    lhs, rhs = [], []
    row_id = 0

    def add_row(entries: list[tuple[int, float]], lo: float, hi: float) -> None:
        nonlocal row_id
        for col, val in entries:
            rows.append(row_id)
            cols.append(col)
            vals.append(val)
        lhs.append(lo)
        rhs.append(hi)
        row_id += 1

    for idx in range(T):
        y_i = y_off + idx
        z_i = z_off + idx
        c_i = c_off + idx

        if idx == 0:
            # C_0 = 100 adalah konstanta
            # C_1 + 0.15 z_1 - M y_1 <= 100 - delta_1
            add_row([(c_i, 1.0), (z_i, GAMMA_FAST), (y_i, -BIG_M)], -np.inf, CAP_MAX - delta[idx])
            # C_1 + 0.15 z_1 + M y_1 >= 100 - delta_1
            add_row([(c_i, 1.0), (z_i, GAMMA_FAST), (y_i, BIG_M)], CAP_MAX - delta[idx], np.inf)
        else:
            c_prev = c_off + idx - 1
            # C_t - C_{t-1} + 0.15 z_t - M y_t <= -delta_t
            add_row([(c_i, 1.0), (c_prev, -1.0), (z_i, GAMMA_FAST), (y_i, -BIG_M)], -np.inf, -delta[idx])
            # C_t - C_{t-1} + 0.15 z_t + M y_t >= -delta_t
            add_row([(c_i, 1.0), (c_prev, -1.0), (z_i, GAMMA_FAST), (y_i, BIG_M)], -delta[idx], np.inf)

        # Pastikan saat y_t = 1, kapasitas akhir siklus tepat ter-reset ke 100%
        add_row([(c_i, 1.0), (y_i, -CAP_MAX)], 0.0, np.inf)

    # Kuota penggantian <= 2
    add_row([(y_off + i, 1.0) for i in range(T)], -np.inf, float(MAX_REPLACEMENTS))

    # Kuota fast charging <= floor(0.40 * T)
    fast_limit = math.floor(FAST_SHARE_LIMIT * T)
    add_row([(z_off + i, 1.0) for i in range(T)], -np.inf, float(fast_limit))

    if scenario3:
        # Skenario 3: dilarang fast charging pada dua siklus berurutan
        for idx in range(T - 1):
            add_row([(z_off + idx, 1.0), (z_off + idx + 1, 1.0)], -np.inf, 1.0)

    A = sparse.csc_matrix((vals, (rows, cols)), shape=(row_id, n_vars))
    res = milp(
        c=obj,
        integrality=integrality,
        bounds=Bounds(lb, ub),
        constraints=LinearConstraint(A, lhs, rhs),
    )
    if not res.success:
        raise RuntimeError(f"Solver gagal: {res.message}")

    y_sol = np.rint(res.x[y_off:y_off + T]).astype(int)
    z_sol = np.rint(res.x[z_off:z_off + T]).astype(int)
    c_sol = res.x[c_off:c_off + T]

    total_cost = const_norm + float(res.fun)
    rep_cycles = [int(data["t"][i]) for i in np.where(y_sol == 1)[0]]
    fast_cycles = [int(data["t"][i]) for i in np.where(z_sol == 1)[0]]
    fast_count = int(z_sol.sum())

    # Rincian komponen biaya
    cost_norm_total = float((c_norm * (1 - z_sol)).sum())
    cost_fast_total = float((c_fast * z_sol).sum())
    cost_rep_total = float((c_rep * y_sol).sum())

    return {
        "status": res.message,
        "total_cost": total_cost,
        "cost_normal": cost_norm_total,
        "cost_fast": cost_fast_total,
        "cost_replacement": cost_rep_total,
        "replacement_cycles": rep_cycles,
        "replacement_count": int(y_sol.sum()),
        "fast_count": fast_count,
        "fast_pct": 100.0 * fast_count / T,
        "fast_limit": fast_limit,
        "fast_cycles": fast_cycles,
        "min_capacity": float(c_sol.min()),
        "min_capacity_cycle": int(data["t"][int(np.argmin(c_sol))]),
        "final_capacity": float(c_sol[-1]),
        "y": y_sol.tolist(),
        "z": z_sol.tolist(),
        "C": c_sol.tolist(),
    }


def make_capacity_plot(data: dict[str, np.ndarray], res_2a: dict, res_2b: dict, out_path: Path) -> None:
    t = data["t"]
    c_raw = data["c_raw"]
    c_2a = np.array(res_2a["C"])
    c_2b = np.array(res_2b["C"])

    plt.rcParams.update({
        "font.family": "DejaVu Sans",
        "font.size": 9.5,
        "axes.edgecolor": "#334155",
        "axes.linewidth": 0.8,
    })

    fig, (ax1, ax2) = plt.subplots(
        2, 1, figsize=(9.2, 6.2), sharex=True, gridspec_kw={"height_ratios": [2.2, 1.0]}
    )

    ax1.plot(t, c_raw, color="#94a3b8", linestyle="--", linewidth=1.3, label="Tanpa Intervensi ($C_t^{\\mathrm{raw}}$)")
    ax1.plot(t, c_2a, color="#1d4ed8", linewidth=1.9, label="Bagian 2A: Kondisi Normal")
    ax1.plot(t, c_2b, color="#dc2626", linewidth=1.7, linestyle="-.", label="Bagian 2B: Skenario 3 (Bengkel 15-siklus & Anti-Konsekutif)")
    ax1.axhline(CAP_MIN, color="#0f172a", linestyle=":", linewidth=1.2, label="Batas Aman Minimum (70%)")

    for cyc in res_2a["replacement_cycles"]:
        idx = cyc - 1
        ax1.scatter([cyc], [c_2a[idx]], color="#1d4ed8", s=55, zorder=5, edgecolor="white", linewidth=1.0)
        ax1.axvline(cyc, color="#1d4ed8", alpha=0.22, linewidth=1.0)
        ax1.annotate(
            f"Ganti 2A (t={cyc})",
            xy=(cyc, c_2a[idx]),
            xytext=(cyc - 33, 98.5),
            fontsize=8.5,
            fontweight="bold",
            color="#1e3a8a",
            bbox={"boxstyle": "round,pad=0.25", "facecolor": "white", "edgecolor": "#93c5fd", "alpha": 0.92},
            arrowprops={"arrowstyle": "->", "color": "#1d4ed8", "lw": 0.9},
        )

    for cyc in res_2b["replacement_cycles"]:
        idx = cyc - 1
        ax1.scatter([cyc], [c_2b[idx]], color="#dc2626", marker="D", s=48, zorder=6, edgecolor="white", linewidth=1.0)
        ax1.axvline(cyc, color="#dc2626", alpha=0.22, linestyle="--", linewidth=1.0)
        ax1.annotate(
            f"Ganti 2B (t={cyc})",
            xy=(cyc, c_2b[idx]),
            xytext=(cyc + 9, 98.5),
            fontsize=8.5,
            fontweight="bold",
            color="#991b1b",
            bbox={"boxstyle": "round,pad=0.25", "facecolor": "white", "edgecolor": "#fca5a5", "alpha": 0.92},
            arrowprops={"arrowstyle": "->", "color": "#dc2626", "lw": 0.9},
        )

    ax1.set_ylabel("Kapasitas Efektif (%)")
    ax1.set_ylim(52, 105)
    ax1.grid(True, linestyle="--", alpha=0.35)
    ax1.legend(loc="lower left", frameon=True, facecolor="white", framealpha=0.92, fontsize=8.5)
    ax1.set_title("Profil Kapasitas Baterai Data_3 (T = 180 Siklus): Bagian 2A vs Bagian 2B", fontsize=11, fontweight="bold", pad=8)

    # Panel bawah: posisi siklus Fast Charging
    z_2a = np.array(res_2a["z"])
    z_2b = np.array(res_2b["z"])
    fast_t_2a = t[z_2a == 1]
    fast_t_2b = t[z_2b == 1]

    ax2.vlines(fast_t_2a, 0.55, 0.95, color="#1d4ed8", linewidth=1.4, label=f"Fast Charging 2A ({len(fast_t_2a)} siklus)")
    ax2.vlines(fast_t_2b, 0.05, 0.45, color="#dc2626", linewidth=1.4, label=f"Fast Charging 2B ({len(fast_t_2b)} siklus)")
    ax2.set_yticks([0.25, 0.75])
    ax2.set_yticklabels(["Skenario 3 (2B)", "Normal (2A)"])
    ax2.set_ylim(0, 1.0)
    ax2.set_xlim(1, 180)
    ax2.set_xlabel("Siklus Operasi (t)")
    ax2.grid(True, axis="x", linestyle="--", alpha=0.35)
    ax2.legend(loc="upper right", frameon=True, facecolor="white", framealpha=0.92, fontsize=8)

    fig.tight_layout()
    fig.savefig(out_path, dpi=220)
    plt.close(fig)


def verify_solutions(data: dict[str, np.ndarray], res_stage1: dict, res_2a: dict, res_2b: dict) -> None:
    """Validasi seluruh kendala matematis Tahap 1 dan Tahap 2."""
    for key in ("stage1a", "stage1b"):
        s = res_stage1[key]
        assert abs(s["total_cost"] - s["hungarian"]["total_cost"]) < 1e-6
        assert len({p[0] for p in s["pairs"]}) == 4
        assert len({p[1] for p in s["pairs"]}) == 4

    T = len(data["t"])
    for label, res, is_s3 in [("2A", res_2a, False), ("2B", res_2b, True)]:
        y, z, c = res["y"], res["z"], res["C"]
        assert sum(y) <= MAX_REPLACEMENTS, f"{label}: kuota ganti terlampaui"
        assert sum(z) <= math.floor(FAST_SHARE_LIMIT * T), f"{label}: kuota fast charging terlampaui"
        for idx in range(T):
            assert CAP_MIN - 1e-6 <= c[idx] <= CAP_MAX + 1e-6, f"{label}: kapasitas t={idx+1} di luar [70, 100]"
            prev_c = CAP_MAX if idx == 0 else c[idx - 1]
            expected_c = CAP_MAX if y[idx] == 1 else prev_c - data["delta"][idx] - GAMMA_FAST * z[idx]
            assert abs(c[idx] - expected_c) < 1e-6, f"{label}: dinamika kapasitas t={idx+1} tidak cocok"
            if is_s3 and (idx + 1) % WORKSHOP_INTERVAL != 0:
                assert y[idx] == 0, f"{label}: penggantian di luar kelipatan 15 pada t={idx+1}"
        if is_s3:
            for idx in range(T - 1):
                assert z[idx] + z[idx + 1] <= 1, f"{label}: fast charging berurutan di t={idx+1}"


def main() -> None:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    cost_matrix, data3 = load_dataset(DATA_FILE)

    # Verifikasi konsistensi delta_t terhadap C_raw_{t-1} - C_raw_t
    calc_delta = np.zeros_like(data3["c_raw"])
    calc_delta[1:] = data3["c_raw"][:-1] - data3["c_raw"][1:]
    max_delta_diff = float(np.max(np.abs(calc_delta - data3["delta"])))

    res_stage1 = solve_stage1(cost_matrix)
    res_2a = solve_stage2_ilp(data3, scenario3=False)
    res_2b = solve_stage2_ilp(data3, scenario3=True)
    verify_solutions(data3, res_stage1, res_2a, res_2b)

    make_capacity_plot(data3, res_2a, res_2b, OUT_DIR / "profil_kapasitas_data3.png")

    summary = {
        "max_delta_diff": max_delta_diff,
        "stage1": res_stage1,
        "stage2a": res_2a,
        "stage2b": res_2b,
        "delta_z2": res_2b["total_cost"] - res_2a["total_cost"],
    }
    (OUT_DIR / "results_summary.json").write_text(json.dumps(summary, indent=2), encoding="utf-8")

    print(f"Verifikasi delta_t max diff: {max_delta_diff:.6f}")
    print("\n=== TAHAP 1A (Normal) ===")
    for b, r, c in res_stage1["stage1a"]["pairs"]:
        print(f"  {b} -> {r} : {c:.0f}")
    print(f"  Total Z_1A = {res_stage1['stage1a']['total_cost']:.0f} (Hungarian = {res_stage1['stage1a']['hungarian']['total_cost']:.0f})")

    print("\n=== TAHAP 1B (Skenario 3: Baterai_2 Absen, Dummy M=500) ===")
    for b, r, c in res_stage1["stage1b"]["pairs"]:
        print(f"  {b} -> {r} : {c:.0f}")
    print(f"  Total Z_1B = {res_stage1['stage1b']['total_cost']:.0f} (Hungarian = {res_stage1['stage1b']['hungarian']['total_cost']:.0f})")
    print(f"  Delta Z_1 = {res_stage1['delta_z1']:.0f}")

    print("\n=== TAHAP 2A (Data_3 Normal) ===")
    print(f"  Siklus Ganti (y_t=1): {res_2a['replacement_cycles']}")
    print(f"  Jumlah Fast Charging: {res_2a['fast_count']}/{len(data3['t'])} ({res_2a['fast_pct']:.2f}%, batas {res_2a['fast_limit']})")
    print(f"  Kapasitas min: {res_2a['min_capacity']:.2f}% (t={res_2a['min_capacity_cycle']}), akhir: {res_2a['final_capacity']:.2f}%")
    print(f"  Biaya Normal={res_2a['cost_normal']:.2f}, Fast={res_2a['cost_fast']:.2f}, Ganti={res_2a['cost_replacement']:.2f}, Total Z_2A={res_2a['total_cost']:.2f}")

    print("\n=== TAHAP 2B (Data_3 Skenario 3) ===")
    print(f"  Siklus Ganti (y_t=1): {res_2b['replacement_cycles']}")
    print(f"  Jumlah Fast Charging: {res_2b['fast_count']}/{len(data3['t'])} ({res_2b['fast_pct']:.2f}%, batas {res_2b['fast_limit']})")
    print(f"  Kapasitas min: {res_2b['min_capacity']:.2f}% (t={res_2b['min_capacity_cycle']}), akhir: {res_2b['final_capacity']:.2f}%")
    print(f"  Biaya Normal={res_2b['cost_normal']:.2f}, Fast={res_2b['cost_fast']:.2f}, Ganti={res_2b['cost_replacement']:.2f}, Total Z_2B={res_2b['total_cost']:.2f}")
    print(f"  Delta Z_2 = {summary['delta_z2']:.2f}")


if __name__ == "__main__":
    main()
