"""JFET Self-Bias Analyzer (N-channel, DC, Shockley model).

CLI program:
- accepts VDD, RD, RS, IDSS, VP (units: V, kOhm, kOhm, mA, V)
- computes transfer curve and self-bias Q-point
- prints graph scale calculation
- shows circuit drawing + transfer graph using matplotlib

Usage:
  py -3 main.py
  py -3 main.py --vdd 15 --rd 2 --rs 1 --idss 8 --vp -4
"""

from __future__ import annotations

import math
import os
import sys
from pathlib import Path

# Allow running as: py -3 main.py
ROOT = Path(__file__).resolve().parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from src.jfet_model import (  # noqa: E402
    axis_scale,
    format_scale,
    shockley_id,
    transfer_points,
    validate_inputs,
)
from src.self_bias import solve_self_bias_qpoint  # noqa: E402


def prompt_float(label: str) -> float:
    while True:
        raw = input(f"{label}: ").strip()
        try:
            value = float(raw)
        except ValueError:
            print("  ค่าไม่ถูกต้อง กรุณากรอกตัวเลข เช่น -4 หรือ 8.0")
            continue
        if not math.isfinite(value):
            print("  ค่าไม่ถูกต้อง (NaN/Infinity)")
            continue
        return value


def print_header() -> None:
    print("=" * 72)
    print(" N-channel JFET Self-Bias Analyzer (DC, Shockley Model)")
    print(" Units: VDD[V], RD[kOhm], RS[kOhm], IDSS[mA], VP[V]")
    print("=" * 72)


def print_inputs(vdd: float, rd: float, rs: float, rg: float, idss: float, vp: float) -> None:
    print("\n[Input]")
    print(f"  VDD  = {vdd:g} V")
    print(f"  RD   = {rd:g} kOhm")
    print(f"  RS   = {rs:g} kOhm")
    print(f"  RG   = {rg:g} kOhm")
    print(f"  IDSS = {idss:g} mA")
    print(f"  VP   = {vp:g} V  (N-channel, VP < 0)")


def print_scale(vp: float, idss: float) -> tuple[dict[str, object], dict[str, object]]:
    print("\n[Graph Scale Calculation]")
    x_scale = axis_scale(vp, 0.0, target_ticks=8)
    y_scale = axis_scale(0.0, idss, target_ticks=8)
    print(format_scale("แกน X: VGS", "V", x_scale))
    print()
    print(format_scale("แกน Y: ID", "mA", y_scale))
    return x_scale, y_scale


def print_qpoint(result: dict[str, object]) -> None:
    print("\n[Self-Bias Q-Point Calculation]")
    notes = result.get("notes", [])
    if isinstance(notes, list):
        for note in notes:
            print(f"  - {note}")

    warnings = result.get("warnings", [])
    if isinstance(warnings, list) and warnings:
        print("\n[Warnings]")
        for w in warnings:
            print(f"  ! {w}")

    print("\n[Result]")
    vgsq = result.get("vgsq_v")
    idq = result.get("idq_ma")
    vdsq = result.get("vdsq_v")
    status = result.get("status", "")

    def fmt(v: object, unit: str) -> str:
        if isinstance(v, (int, float)):
            return f"{v:.6g} {unit}"
        return "N/A"

    print(f"  VGSQ = {fmt(vgsq, 'V')}")
    print(f"  IDQ  = {fmt(idq, 'mA')}")
    print(f"  VDSQ = {fmt(vdsq, 'V')}")
    print(f"  Status: {status}")


def draw_circuit(ax, vdd: float, rd: float, rs: float, rg: float, idss: float, vp: float, q: dict[str, object]) -> None:
    """Draw a simple N-channel JFET self-bias circuit schematic."""
    ax.clear()
    ax.set_xlim(0, 10)
    ax.set_ylim(0, 10)
    ax.axis("off")
    ax.set_title("N-channel JFET Self-Bias Circuit", fontsize=12, fontweight="bold")

    line_kw = dict(color="#2f4f66", linewidth=2)
    x_vdd = 6.5
    y_top = 8.8
    y_rd_top = 8.2
    y_rd_bot = 6.6
    y_drain = 6.0
    y_gate = 5.2
    y_source = 4.2
    y_rs_top = 3.6
    y_rs_bot = 2.0
    y_gnd = 1.4
    x_gate = 3.2

    # VDD
    ax.plot([x_vdd, x_vdd], [y_top, y_rd_top], **line_kw)
    ax.plot([x_vdd - 0.35, x_vdd + 0.35], [y_top, y_top], **line_kw)
    ax.text(x_vdd, y_top + 0.2, f"VDD = {vdd:g} V", ha="center", va="bottom", fontsize=10, color="#103658")

    # RD
    ax.plot([x_vdd, x_vdd], [y_rd_top, y_rd_top - 0.1], **line_kw)
    ax.plot([x_vdd, x_vdd], [y_rd_bot + 0.1, y_rd_bot], **line_kw)
    rd_x = [x_vdd, x_vdd + 0.25, x_vdd - 0.25, x_vdd + 0.25, x_vdd - 0.25, x_vdd]
    rd_y = [y_rd_top - 0.1, y_rd_top - 0.35, y_rd_top - 0.75, y_rd_top - 1.15, y_rd_top - 1.45, y_rd_bot + 0.1]
    ax.plot(rd_x, rd_y, **line_kw)
    ax.text(x_vdd + 0.45, (y_rd_top + y_rd_bot) / 2, f"RD\n{rd:g} kΩ", va="center", ha="left", fontsize=10)

    # Drain / channel / source
    ax.plot([x_vdd, x_vdd], [y_rd_bot, y_drain], **line_kw)
    ax.text(x_vdd + 0.15, y_drain + 0.1, "D", fontsize=10, fontweight="bold")
    ax.plot([x_vdd, x_vdd], [y_drain, y_source], color="#2f4f66", linewidth=3)
    ax.plot([x_gate + 1.2, x_vdd], [y_gate, y_gate], **line_kw)
    ax.annotate("", xy=(x_vdd, y_gate), xytext=(x_vdd - 0.45, y_gate),
                arrowprops=dict(arrowstyle="->", color="#2f4f66", lw=2))
    ax.text(x_gate + 1.0, y_gate + 0.15, "G", fontsize=10, fontweight="bold")
    ax.text(x_vdd + 0.2, y_gate - 0.45, "N-JFET", fontsize=9, color="#486275")
    ax.text(x_vdd + 0.15, y_source - 0.1, "S", fontsize=10, fontweight="bold")
    ax.plot([x_vdd, x_vdd], [y_source, y_rs_top], **line_kw)

    # RS
    ax.plot([x_vdd, x_vdd], [y_rs_top, y_rs_top - 0.1], **line_kw)
    ax.plot([x_vdd, x_vdd], [y_rs_bot + 0.1, y_rs_bot], **line_kw)
    rs_x = [x_vdd, x_vdd + 0.25, x_vdd - 0.25, x_vdd + 0.25, x_vdd - 0.25, x_vdd]
    rs_y = [y_rs_top - 0.1, y_rs_top - 0.35, y_rs_top - 0.75, y_rs_top - 1.05, y_rs_top - 1.35, y_rs_bot + 0.1]
    ax.plot(rs_x, rs_y, **line_kw)
    ax.text(x_vdd + 0.45, (y_rs_top + y_rs_bot) / 2, f"RS\n{rs:g} kΩ", va="center", ha="left", fontsize=10)

    # Ground
    ax.plot([x_vdd, x_vdd], [y_rs_bot, y_gnd], **line_kw)
    ax.plot([x_vdd - 0.45, x_vdd + 0.45], [y_gnd, y_gnd], **line_kw)
    ax.plot([x_vdd - 0.28, x_vdd + 0.28], [y_gnd - 0.18, y_gnd - 0.18], **line_kw)
    ax.plot([x_vdd - 0.12, x_vdd + 0.12], [y_gnd - 0.36, y_gnd - 0.36], **line_kw)
    ax.text(x_vdd, y_gnd - 0.6, "GND", ha="center", va="top", fontsize=9, color="#486275")

    # RG
    ax.plot([x_gate, x_gate + 1.2], [y_gate, y_gate], **line_kw)
    ax.plot([x_gate, x_gate], [y_gate, y_rs_top], **line_kw)
    ax.plot([x_gate, x_gate], [y_rs_top, y_rs_top - 0.1], **line_kw)
    ax.plot([x_gate, x_gate], [y_rs_bot + 0.1, y_rs_bot], **line_kw)
    rg_x = [x_gate, x_gate + 0.25, x_gate - 0.25, x_gate + 0.25, x_gate - 0.25, x_gate]
    rg_y = [y_rs_top - 0.1, y_rs_top - 0.35, y_rs_top - 0.75, y_rs_top - 1.05, y_rs_top - 1.35, y_rs_bot + 0.1]
    ax.plot(rg_x, rg_y, **line_kw)
    ax.text(x_gate - 0.55, (y_rs_top + y_rs_bot) / 2, f"RG\n{rg:g} kΩ", va="center", ha="right", fontsize=9)
    ax.plot([x_gate, x_gate], [y_rs_bot, y_gnd], **line_kw)
    ax.plot([x_gate, x_vdd], [y_gnd, y_gnd], **line_kw)
    ax.plot([x_gate], [y_gate], marker="o", color="#2f4f66", markersize=4)
    for x, y in [(x_vdd, y_drain), (x_vdd, y_source), (x_gate, y_gnd)]:
        ax.plot([x], [y], marker="o", color="#2f4f66", markersize=4)

    ax.text(1.2, 7.8, "IG ~= 0", fontsize=10, color="#486275",
            bbox=dict(boxstyle="round,pad=0.2", fc="#f6fafc", ec="#c7dae5"))

    vgsq = q.get("vgsq_v")
    idq = q.get("idq_ma")
    vdsq = q.get("vdsq_v")
    status = str(q.get("status", ""))

    def f(v: object, unit: str) -> str:
        return f"{v:.4g} {unit}" if isinstance(v, (int, float)) else "N/A"

    lines = [
        f"IDSS={idss:g} mA, VP={vp:g} V",
        f"VGSQ = {f(vgsq, 'V')}",
        f"IDQ  = {f(idq, 'mA')}",
        f"VDSQ = {f(vdsq, 'V')}",
        f"Status: {status}",
    ]
    ax.text(0.4, 1.15, "\n".join(lines), fontsize=8.8, va="top", ha="left", color="#17344b",
            bbox=dict(boxstyle="round,pad=0.35", fc="#f6fafc", ec="#c7dae5"))


def plot_results(vdd: float, rd: float, rs: float, rg: float, idss: float, vp: float,
                 q: dict[str, object], x_scale: dict[str, object], y_scale: dict[str, object],
                 save_path: Path) -> None:
    try:
        import matplotlib
        # Use Agg only when no display backend is likely available (still saves PNG).
        if os.name == "nt" and not os.environ.get("DISPLAY"):
            # On Windows this is usually fine; keep default backend.
            pass
        import matplotlib.pyplot as plt
    except Exception as e:
        print("\n[Plot] ไม่สามารถ import matplotlib ได้:", e)
        print("ติดตั้งด้วย: py -3 -m pip install matplotlib")
        return

    fig, (ax_circuit, ax_plot) = plt.subplots(1, 2, figsize=(14, 7))
    fig.suptitle("JFET Self-Bias Analyzer (N-channel, Shockley DC Model)", fontsize=13, fontweight="bold")

    draw_circuit(ax_circuit, vdd, rd, rs, rg, idss, vp, q)

    points = transfer_points(idss, vp, step=0.02)
    xs = [float(p["vgs_v"]) for p in points]
    ys = [float(p["id_ma"]) for p in points]
    ax_plot.plot(xs, ys, color="#07766e", linewidth=2.2, label="Shockley: ID = IDSS(1-VGS/VP)^2")

    # Load line: VGS = -ID*RS => ID = -VGS/RS
    vgs_line = [vp, 0.0]
    id_line = [(-vp) / rs, 0.0]
    ax_plot.plot(vgs_line, id_line, color="#a65a2c", linestyle="--", linewidth=1.8,
                 label=f"Self-bias load line: ID=-VGS/RS (RS={rs:g}kΩ)")

    vgsq = q.get("vgsq_v")
    idq = q.get("idq_ma")
    if isinstance(vgsq, (int, float)) and isinstance(idq, (int, float)):
        ax_plot.plot([vgsq], [idq], marker="o", markersize=8, color="#d62728", label="Q-point")
        ax_plot.annotate(
            f"Q({vgsq:.3g} V, {idq:.3g} mA)",
            xy=(vgsq, idq), xytext=(min(0.0, vgsq + 0.3), min(float(y_scale["axis_max"]) * 0.95, idq + 0.6)),
            arrowprops=dict(arrowstyle="->", color="#444"),
            fontsize=9, color="#8b1e1e",
        )

    ax_plot.axvspan(float(vp), 0.0, color="#eaf6f2", alpha=0.45, label="ช่วงโมเดล: VP <= VGS <= 0")
    ax_plot.axvline(0.0, color="#888888", linewidth=0.8)
    ax_plot.axhline(0.0, color="#888888", linewidth=0.8)
    ax_plot.axvline(float(vp), color="#999999", linewidth=0.8, linestyle=":")

    x_ticks = x_scale.get("ticks", [])
    y_ticks = y_scale.get("ticks", [])
    if isinstance(x_ticks, list) and x_ticks:
        ax_plot.set_xticks([float(t) for t in x_ticks])
    if isinstance(y_ticks, list) and y_ticks:
        ax_plot.set_yticks([float(t) for t in y_ticks])
    ax_plot.set_xlim(float(x_scale["axis_min"]), float(x_scale["axis_max"]))
    ax_plot.set_ylim(float(y_scale["axis_min"]), float(y_scale["axis_max"]))

    ax_plot.set_xlabel("VGS (V)")
    ax_plot.set_ylabel("ID (mA)")
    ax_plot.set_title("JFET Transfer Characteristic + Self-Bias Load Line")
    ax_plot.grid(True, alpha=0.3)
    ax_plot.legend(loc="upper left", fontsize=8)

    note = (
        f"Scale X: {x_scale['axis_min']:g}..{x_scale['axis_max']:g} V, step {x_scale['step']:g} V\n"
        f"Scale Y: {y_scale['axis_min']:g}..{y_scale['axis_max']:g} mA, step {y_scale['step']:g} mA"
    )
    ax_plot.text(0.98, 0.02, note, transform=ax_plot.transAxes, fontsize=8,
                 ha="right", va="bottom", bbox=dict(boxstyle="round,pad=0.25", fc="white", ec="#c7dae5"))

    fig.tight_layout()
    save_path.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(save_path, dpi=150, bbox_inches="tight")
    print(f"\n[Plot] บันทึกกราฟที่: {save_path}")

    # Try to show window when running interactively.
    try:
        plt.show()
    except Exception:
        print("[Plot] ไม่สามารถแสดงหน้าต่างกราฟได้ แต่ไฟล์ PNG ถูกบันทึกแล้ว")


def parse_args() -> tuple[float, float, float, float, float, float] | None:
    args = sys.argv[1:]
    if not args:
        return None
    keys = {"--vdd": None, "--rd": None, "--rs": None, "--rg": None, "--idss": None, "--vp": None}
    i = 0
    while i < len(args):
        if args[i] in keys and i + 1 < len(args):
            keys[args[i]] = float(args[i + 1])
            i += 2
        else:
            raise SystemExit("Usage: py -3 main.py [--vdd V --rd kOhm --rs kOhm --rg kOhm --idss mA --vp V]")
    # RG is optional for backward compatibility; default 1000 kOhm
    if keys["--rg"] is None:
        keys["--rg"] = 1000.0
    if any(v is None for v in keys.values()):
        raise SystemExit("ต้องระบุครบ --vdd --rd --rs --idss --vp (และ --rg ถ้าต้องการ)")
    return (float(keys["--vdd"]), float(keys["--rd"]), float(keys["--rs"]), float(keys["--rg"]),
            float(keys["--idss"]), float(keys["--vp"]))


def main() -> None:
    # Avoid Windows console encoding crashes (cp874/cp1252) with Thai/Unicode symbols.
    for stream_name in ("stdout", "stderr"):
        stream = getattr(sys, stream_name, None)
        if stream is not None and hasattr(stream, "reconfigure"):
            try:
                stream.reconfigure(encoding="utf-8", errors="replace")
            except Exception:
                pass
    print_header()
    parsed = parse_args()
    if parsed is None:
        print("กรอกค่าพารามิเตอร์ (หน่วยตามที่ระบุ)")
        vdd = prompt_float("VDD (V)")
        rd = prompt_float("RD (kOhm)")
        rs = prompt_float("RS (kOhm)")
        rg = prompt_float("RG (kOhm)")
        idss = prompt_float("IDSS (mA)")
        vp = prompt_float("VP (V, ต้องเป็นค่าลบ)")
    else:
        vdd, rd, rs, rg, idss, vp = parsed

    print_inputs(vdd, rd, rs, rg, idss, vp)

    validation = validate_inputs(vdd, rd, rs, idss, vp, rg=rg)
    if validation.warnings:
        print("\n[Input Warnings]")
        for w in validation.warnings:
            print(f"  ! {w}")
    if not validation.ok:
        print("\n[Input Errors]")
        for err in validation.errors:
            print(f"  - {err}")
        print("\nยกเลิกการคำนวณเนื่องจากอินพุตไม่ถูกต้อง")
        sys.exit(1)

    print("\n[Model Scope Check]")
    print("  ใช้สมการ Shockley เฉพาะช่วง VP <= VGS <= 0")
    print("  ถ้า VGS <= VP -> Cutoff (ID = 0)")
    print("  ถ้า VGS > 0  -> นอกขอบเขตของ Lab นี้ (ไม่ใช้สมการกำลังสอง)")
    print("  หมายเหตุ: RG เป็นส่วนของวงจร แต่ในโมเดล DC นี้ IG ~= 0 จึงไม่เปลี่ยนค่า Q-point")

    x_scale, y_scale = print_scale(vp, idss)

    sample_checks = [vp, 0.0, vp - 1.0, 0.5]
    print("\n[Range Check Examples]")
    for vgs in sample_checks:
        id_val, status = shockley_id(vgs, idss, vp)
        print(f"  VGS={vgs:g} V -> ID={id_val:.6g} mA ({status})")

    q = solve_self_bias_qpoint(vdd, rd, rs, idss, vp)
    print_qpoint(q)

    save_path = ROOT / "outputs" / "result.png"
    plot_results(vdd, rd, rs, rg, idss, vp, q, x_scale, y_scale, save_path)


if __name__ == "__main__":
    main()
