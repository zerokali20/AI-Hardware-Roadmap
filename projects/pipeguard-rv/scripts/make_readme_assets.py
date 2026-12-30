#!/usr/bin/env python3
"""Generate README visual assets for PipeGuard-RV from measured project data.

Every number drawn here is read from committed result files or produced by a
real Verilator simulation; nothing is hard-coded.

Outputs:
  docs/assets/hero_banner.png                   - headline banner (extended campaign + synthesis)
  docs/assets/fault_detection_waveform.png      - real Verilator VCD: M2 misses / M3 catches a branch fault
  results/figures/fig7_verilator_c_outcomes.png - real-C campaign outcome breakdown per config
  results/figures/fig8_verilator_c_heatmap.png  - real-C campaign coverage per benchmark x config

Usage (WSL, from projects/pipeguard-rv):
  python3 scripts/make_readme_assets.py [--synth-json PATH] [--skip-waveform]
"""

import argparse
import json
import subprocess
import tempfile
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
from matplotlib.patches import FancyBboxPatch  # noqa: E402

CONFIGS = ["b0", "m0", "m1", "m2", "m3"]
NAMES = {"b0": "B0 Baseline", "m0": "M0 PC", "m1": "M1 Branch", "m2": "M2 Pipeline", "m3": "M3 Full"}
COLORS = {"b0": "#64748b", "m0": "#3b82f6", "m1": "#f59e0b", "m2": "#10b981", "m3": "#8b5cf6"}


# --------------------------------------------------------------------------- #
# Hero banner
# --------------------------------------------------------------------------- #
def make_banner(proj: Path, synth: dict, out: Path) -> None:
    ext = json.loads((proj / "results/processed/campaign_summary_extended.json").read_text())
    vc = json.loads((proj / "results/processed/verilator_c_campaign_summary.json").read_text())
    m3 = ext["by_config"]["m3"]
    m3_cov = 100.0 * m3["detection_coverage"]
    m3_rel = m3["relevant_deviations"]
    max_fpr = max(100.0 * ext["by_config"][c]["false_positive_rate"] for c in CONFIGS)
    m3_ovh = synth["m3"]["overhead_pct"]
    vc_m3 = vc["configs"]["m3"]
    vc_b0 = vc["configs"]["b0"]

    fig = plt.figure(figsize=(16, 4.6), dpi=110)
    ax = fig.add_axes([0, 0, 1, 1])
    ax.set_xlim(0, 16)
    ax.set_ylim(0, 4.6)
    ax.axis("off")

    # Vertical navy gradient background
    import numpy as np

    grad = np.linspace(0, 1, 256).reshape(-1, 1)
    ax.imshow(grad, extent=[0, 16, 0, 4.6], aspect="auto", cmap=matplotlib.colors.LinearSegmentedColormap.from_list(
        "pg", ["#0f172a", "#1e1b4b"]), zorder=0)

    # Pipeline motif: five stage boxes
    stages = ["IF", "ID", "EX", "MEM", "WB"]
    for i, s in enumerate(stages):
        x = 0.6 + i * 0.95
        ax.add_patch(FancyBboxPatch((x, 3.35), 0.78, 0.5, boxstyle="round,pad=0.02,rounding_size=0.08",
                                    fc="#1e293b", ec="#38bdf8", lw=1.4, zorder=2))
        ax.text(x + 0.39, 3.6, s, color="#e2e8f0", ha="center", va="center", fontsize=11, weight="bold", zorder=3)
        if i < 4:
            ax.annotate("", xy=(x + 0.93, 3.6), xytext=(x + 0.8, 3.6),
                        arrowprops=dict(arrowstyle="->", color="#38bdf8", lw=1.3), zorder=3)
    ax.plot([0.6, 5.18], [3.2, 3.2], color="#a78bfa", lw=1.2, ls=(0, (4, 3)), zorder=2)
    ax.text(2.9, 3.0, "passive monitor tap  \u2192  fault_detected / fault_sticky / fault_class",
            color="#c4b5fd", ha="center", va="center", fontsize=9.5, zorder=3)

    ax.text(0.6, 2.25, "PipeGuard-RV", color="white", fontsize=40, weight="bold", va="center", zorder=3)
    ax.text(0.62, 1.45, "Lightweight hardware runtime monitors for control-flow and\n"
                        "pipeline integrity in a 5-stage RV32I processor",
            color="#cbd5e1", fontsize=13.5, va="center", linespacing=1.4, zorder=3)
    ax.text(0.62, 0.55, "SystemVerilog  \u2022  cocotb  \u2022  Verilator  \u2022  Yosys BMC  \u2022  RISC-V GCC",
            color="#94a3b8", fontsize=11, va="center", zorder=3)

    tiles = [
        (f"{m3_cov:.0f}%", "M3 fault coverage", f"{m3['detected_deviation']}/{m3_rel} relevant deviations"),
        (f"{max_fpr:.2f}%", "false-positive rate", "all configs, fault-free runs"),
        (f"+{m3_ovh:.2f}%", "M3 cell overhead", "Yosys generic cells vs. B0"),
        (f"{vc_m3['undetected_sdc']} vs {vc_b0['undetected_sdc']}", "silent data corruptions",
         "M3 vs. B0, real C programs"),
    ]
    for i, (big, label, sub) in enumerate(tiles):
        col, row = i % 2, i // 2
        x = 8.55 + col * 3.6
        y = 2.45 - row * 1.95
        ax.add_patch(FancyBboxPatch((x, y), 3.3, 1.65, boxstyle="round,pad=0.02,rounding_size=0.15",
                                    fc="#111827", ec="#334155", lw=1.2, alpha=0.92, zorder=2))
        ax.text(x + 0.22, y + 1.12, big, color="#a78bfa" if i == 0 else "#34d399", fontsize=25,
                weight="bold", va="center", zorder=3)
        ax.text(x + 0.24, y + 0.58, label, color="#f1f5f9", fontsize=12, va="center", zorder=3)
        ax.text(x + 0.24, y + 0.27, sub, color="#94a3b8", fontsize=9.5, va="center", zorder=3)

    out.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(out, dpi=110, facecolor="#0f172a")
    plt.close(fig)


# --------------------------------------------------------------------------- #
# Verilator real-C campaign figures
# --------------------------------------------------------------------------- #
def make_vc_outcomes(proj: Path, out: Path) -> None:
    vc = json.loads((proj / "results/processed/verilator_c_campaign_summary.json").read_text())["configs"]
    labels = [NAMES[c] for c in CONFIGS]
    det = [vc[c]["detected_deviations"] for c in CONFIGS]
    sdc = [vc[c]["undetected_sdc"] for c in CONFIGS]
    crash = [vc[c]["undetected_crash_hang"] for c in CONFIGS]
    cf = [vc[c]["undetected_cf_only"] for c in CONFIGS]
    n = vc["b0"]["relevant_deviations"]

    fig, ax = plt.subplots(figsize=(9.0, 4.6), dpi=150)
    y = range(len(CONFIGS))[::-1]
    left = [0] * len(CONFIGS)
    segs = [
        (det, "Detected by monitor", "#10b981"),
        (sdc, "Undetected: silent data corruption", "#ef4444"),
        (crash, "Undetected: crash / hang", "#f97316"),
        (cf, "Undetected: control-flow only", "#cbd5e1"),
    ]
    for vals, lab, col in segs:
        ax.barh(list(y), vals, left=left, color=col, edgecolor="white", linewidth=0.8, label=lab, height=0.62)
        for yi, l, v in zip(y, left, vals):
            if v >= 8:
                ax.text(l + v / 2, yi, str(v), ha="center", va="center", fontsize=9,
                        color="white" if col != "#cbd5e1" else "#334155", weight="bold")
        left = [a + b for a, b in zip(left, vals)]
    for yi, c in zip(y, CONFIGS):
        ax.text(n + 3, yi, f"{vc[c]['coverage_pct']:.1f}%", va="center", fontsize=10.5, weight="bold",
                color=COLORS[c])
    ax.set_yticks(list(y))
    ax.set_yticklabels(labels, fontsize=10)
    ax.set_xlim(0, n * 1.13)
    ax.set_xlabel(f"Fault trials that changed program behaviour (N={n} per config)")
    ax.set_title("Real C programs on Verilator: what happens to each injected fault", fontsize=12, pad=10)
    ax.legend(loc="upper center", bbox_to_anchor=(0.5, -0.17), ncol=2, frameon=False, fontsize=9)
    ax.spines[["top", "right"]].set_visible(False)
    ax.grid(axis="x", alpha=0.25)
    fig.tight_layout()
    fig.savefig(out)
    plt.close(fig)


def make_vc_heatmap(proj: Path, out: Path) -> None:
    js = json.loads((proj / "results/processed/verilator_c_campaign_summary.json").read_text())
    vc = js["configs"]
    benches = js["benchmarks"]
    data = [[vc[c]["by_bench"][b]["coverage_pct"] for c in CONFIGS] for b in benches]

    fig, ax = plt.subplots(figsize=(7.6, 3.9), dpi=150)
    im = ax.imshow(data, cmap="viridis", vmin=0, vmax=100, aspect="auto")
    for i in range(len(benches)):
        for j in range(len(CONFIGS)):
            v = data[i][j]
            ax.text(j, i, f"{v:.0f}%", ha="center", va="center", fontsize=10,
                    color="white" if v < 60 else "#0f172a", weight="bold")
    ax.set_xticks(range(len(CONFIGS)))
    ax.set_xticklabels([NAMES[c] for c in CONFIGS], fontsize=9)
    ax.set_yticks(range(len(benches)))
    ax.set_yticklabels([f"{b}.c" for b in benches], fontsize=9.5)
    ax.set_title("Detection coverage per compiled C benchmark (Verilator campaign)", fontsize=11.5, pad=10)
    cb = fig.colorbar(im, ax=ax, fraction=0.04, pad=0.02)
    cb.set_label("coverage (%)")
    fig.tight_layout()
    fig.savefig(out)
    plt.close(fig)


# --------------------------------------------------------------------------- #
# Waveform from a real Verilator VCD
# --------------------------------------------------------------------------- #
def parse_vcd(path: Path, wanted: set[str]) -> dict:
    """Minimal VCD parser: returns {name: [(time, int_value), ...]} for top-scope signals."""
    id_to_name = {}
    depth = 0
    changes = {}
    t = 0
    in_defs = True
    with path.open() as f:
        for raw in f:
            line = raw.strip()
            if not line:
                continue
            if in_defs:
                if line.startswith("$scope"):
                    depth += 1
                elif line.startswith("$upscope"):
                    depth -= 1
                elif line.startswith("$var") and depth == 1:
                    parts = line.split()
                    code, name = parts[3], parts[4]
                    if name in wanted and name not in changes:
                        id_to_name[code] = name
                        changes[name] = []
                elif line.startswith("$enddefinitions"):
                    in_defs = False
                continue
            if line[0] == "#":
                t = int(line[1:])
            elif line[0] == "b":
                val, code = line[1:].split()
                if code in id_to_name:
                    v = int(val.replace("x", "0").replace("z", "0"), 2)
                    changes[id_to_name[code]].append((t, v))
            elif line[0] in "01xz":
                code = line[1:]
                if code in id_to_name:
                    changes[id_to_name[code]].append((t, 1 if line[0] == "1" else 0))
    return changes


def value_at(chg: list, t: int) -> int:
    v = 0
    for ct, cv in chg:
        if ct > t:
            break
        v = cv
    return v


def run_json(exe: Path, proj: Path, bench: str, extra: list[str]) -> dict:
    sw = proj / "sw" / "build"
    cmd = [str(exe), f"+IMEM={sw / (bench + '.imem.hex')}", f"+DMEM={sw / (bench + '.dmem.hex')}",
           "--name", bench, "--max-cycles", "5000", "--json"] + extra
    return json.loads(subprocess.check_output(cmd, cwd=proj, text=True).strip().splitlines()[-1])


def make_waveform(proj: Path, out: Path, bench: str = "crc8") -> None:
    build = proj / "sim" / "verilator" / "build"
    exe = {c: build / f"Vpipeguard_{c}" for c in ("b0", "m2", "m3")}
    for e in exe.values():
        if not e.is_file():
            raise SystemExit(f"Missing {e}; run `make verilator-c` first.")

    golden = run_json(exe["b0"], proj, bench, [])
    chosen = None
    fallback = None
    for cyc in range(40, golden["cycles"] - 40, 3):
        fi = ["--fault-target", "2", "--fault-cycle", str(cyc), "--fault-mask", "0x1", "--fault-dur", "1"]
        r2 = run_json(exe["m2"], proj, bench, fi)
        cf_dev = r2["pc_hash"] != golden["pc_hash"]
        sdc = r2["completed"] and (r2["result"] != golden["result"])
        if (cf_dev or sdc) and r2["fault_sticky"] == 0:
            r3 = run_json(exe["m3"], proj, bench, fi)
            if r3["fault_sticky"] == 1:
                if sdc:
                    chosen = (cyc, fi, r2, r3, True)
                    break
                if fallback is None:
                    fallback = (cyc, fi, r2, r3, False)
    if chosen is None:
        chosen = fallback
    if chosen is None:
        raise SystemExit("No branch_taken fault found where M2 misses and M3 detects.")
    cyc, fi, r2, r3, is_sdc = chosen

    wanted = {"clk", "fi_enable", "fetch_pc", "branch_redirect", "fault_detected", "fault_sticky"}
    traces = {}
    with tempfile.TemporaryDirectory() as tmp:
        for c in ("m2", "m3"):
            vcd = Path(tmp) / f"{c}.vcd"
            sw = proj / "sw" / "build"
            subprocess.run([str(exe[c]), f"+IMEM={sw / (bench + '.imem.hex')}", f"+DMEM={sw / (bench + '.dmem.hex')}",
                            "--name", bench, "--max-cycles", str(cyc + 40), "--json", "--vcd", str(vcd)] + fi,
                           cwd=proj, check=True, capture_output=True, text=True)
            traces[c] = parse_vcd(vcd, wanted)

    fi_rise = next(t for t, v in traces["m3"]["fi_enable"] if v == 1)
    period = 10
    t0 = fi_rise - 4 * period
    t1 = fi_rise + 11 * period
    samples = list(range(t0, t1 + 1, 1))

    rows = [
        ("clk", "m3", "clk", "#475569"),
        ("fault injected\n(branch_taken flip)", "m3", "fi_enable", "#ef4444"),
        ("fetch_pc", "m3", "fetch_pc", "#0ea5e9"),
        ("branch_redirect", "m3", "branch_redirect", "#0ea5e9"),
        ("M2 fault_detected", "m2", "fault_detected", COLORS["m2"]),
        ("M2 fault_sticky", "m2", "fault_sticky", COLORS["m2"]),
        ("M3 fault_detected", "m3", "fault_detected", COLORS["m3"]),
        ("M3 fault_sticky", "m3", "fault_sticky", COLORS["m3"]),
    ]

    fig, ax = plt.subplots(figsize=(12, 5.4), dpi=150)
    h = 0.62
    for i, (label, cfg, sig, col) in enumerate(rows):
        base = (len(rows) - 1 - i) * 1.0
        chg = traces[cfg][sig]
        if sig == "fetch_pc":
            # bus: draw hexagon-ish segments with value labels
            seg_start = t0
            cur = value_at(chg, t0)
            pts = [t for t, _ in chg if t0 < t <= t1] + [t1]
            for tp in pts:
                ax.fill_between([seg_start, tp], base, base + h, color=col, alpha=0.13, step="post")
                ax.plot([seg_start, tp], [base, base], color=col, lw=1.1)
                ax.plot([seg_start, tp], [base + h, base + h], color=col, lw=1.1)
                ax.plot([tp, tp], [base, base + h], color=col, lw=0.8)
                if tp - seg_start >= period * 0.9:
                    ax.text((seg_start + tp) / 2, base + h / 2, f"{cur:03x}", ha="center", va="center",
                            fontsize=7.5, color="#0c4a6e", family="monospace")
                seg_start = tp
                cur = value_at(chg, tp)
        else:
            ys = [base + h * value_at(chg, s) for s in samples]
            ax.step(samples, ys, where="post", color=col, lw=1.8 if sig != "clk" else 1.0)
            if sig != "clk":
                ax.fill_between(samples, base, ys, step="post", color=col, alpha=0.18)
        ax.text(t0 - 2, base + h / 2, label, ha="right", va="center", fontsize=9.5,
                color="#1e293b", weight="bold" if label.startswith(("M2", "M3")) else "normal")

    ax.axvline(fi_rise, color="#ef4444", lw=1.1, ls="--", alpha=0.8)
    m3_det = next((t for t, v in traces["m3"]["fault_detected"] if v == 1 and t >= fi_rise - period), None)
    m3_stk = next((t for t, v in traces["m3"]["fault_sticky"] if v == 1 and t >= fi_rise - period), None)
    if m3_det is not None and abs(m3_det - fi_rise) < period:
        ax.text(fi_rise - 1.5, len(rows) - 0.22, "fault injected ", color="#ef4444",
                fontsize=9, ha="right", va="bottom", weight="bold")
        ax.text(fi_rise + 1.5, len(rows) - 0.22, " M3 alarm (0-cyc)", color=COLORS["m3"],
                fontsize=9, ha="left", va="bottom", weight="bold")
    else:
        ax.text(fi_rise, len(rows) - 0.22, " fault", color="#ef4444", fontsize=9, va="bottom", weight="bold")
        if m3_det is not None:
            ax.axvline(m3_det, color=COLORS["m3"], lw=1.1, ls="--", alpha=0.8)
            ax.text(m3_det, len(rows) - 0.22, " M3 alarm", color=COLORS["m3"], fontsize=9, va="bottom", weight="bold")
    if m3_stk is not None:
        ax.axvline(m3_stk, color=COLORS["m3"], lw=0.9, ls=":", alpha=0.65)
        ax.text(m3_stk + 0.8, 0.72, "sticky latched", color=COLORS["m3"], fontsize=7.5, va="bottom")

    ax.set_xlim(t0 - 1, t1)
    ax.set_ylim(-0.3, len(rows) + 0.2)
    ax.set_yticks([])
    ax.set_xticks([t for t in range(t0, t1 + 1, period)])
    ax.set_xticklabels([str((t - fi_rise) // period) for t in range(t0, t1 + 1, period)], fontsize=8)
    ax.set_xlabel("clock cycles relative to fault injection")
    ax.spines[["top", "right", "left"]].set_visible(False)
    ax.grid(axis="x", alpha=0.2)
    outcome_note = (
        f"M2 stays silent (corrupted result {r2['result']} vs. golden {golden['result']})"
        if is_sdc
        else f"M2 stays silent (control-flow corrupted; final result {r2['result']})"
    )
    ax.set_title(
        f"Real Verilator waveform ({bench}.c): an EX-stage branch_taken flip at cycle {cyc} corrupts control flow.\n"
        f"{outcome_note}; M3's independent branch recomputation raises the alarm.",
        fontsize=10.5, loc="left")
    fig.subplots_adjust(left=0.17, right=0.98, top=0.86, bottom=0.11)
    out.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(out)
    plt.close(fig)
    print(f"  waveform: {bench} branch_taken flip @ cycle {cyc} (sdc={is_sdc}, M2 sticky={r2['fault_sticky']}, "
          f"M3 sticky={r3['fault_sticky']}, golden={golden['result']}, M2={r2['result']})")


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--proj-dir", type=Path, default=Path(__file__).resolve().parent.parent)
    ap.add_argument("--synth-json", type=Path, default=None)
    ap.add_argument("--skip-waveform", action="store_true")
    args = ap.parse_args()
    proj = args.proj_dir.resolve()
    synth_path = args.synth_json or (proj / "results/synthesis/synth_summary.json")
    synth = json.loads(synth_path.read_text())

    assets = proj / "docs" / "assets"
    figs = proj / "results" / "figures"
    make_banner(proj, synth, assets / "hero_banner.png")
    make_vc_outcomes(proj, figs / "fig7_verilator_c_outcomes.png")
    make_vc_heatmap(proj, figs / "fig8_verilator_c_heatmap.png")
    if not args.skip_waveform:
        make_waveform(proj, assets / "fault_detection_waveform.png")
    print("README assets generated.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
