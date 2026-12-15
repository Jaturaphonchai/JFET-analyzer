"""JFET transfer characteristic model (N-channel, Shockley equation).

Units convention (fixed for this project):
- ID, IDSS : mA
- VGS, VP, VDD, VDS : V
- RD, RS : kOhm
With this convention, mA * kOhm = V.
"""

from __future__ import annotations

import math
from dataclasses import dataclass


@dataclass
class ValidationResult:
    ok: bool
    errors: list[str]
    warnings: list[str]


def validate_inputs(vdd: float, rd: float, rs: float, idss: float, vp: float, rg: float | None = None) -> ValidationResult:
    """Validate user inputs for N-channel JFET self-bias analysis."""
    errors: list[str] = []
    warnings: list[str] = []

    if not math.isfinite(vdd):
        errors.append("VDD ต้องเป็นตัวเลขปกติ (ไม่ใช่ NaN/Infinity)")
    if not math.isfinite(rd):
        errors.append("RD ต้องเป็นตัวเลขปกติ (ไม่ใช่ NaN/Infinity)")
    if not math.isfinite(rs):
        errors.append("RS ต้องเป็นตัวเลขปกติ (ไม่ใช่ NaN/Infinity)")
    if rg is not None and not math.isfinite(rg):
        errors.append("RG ต้องเป็นตัวเลขปกติ (ไม่ใช่ NaN/Infinity)")
    if not math.isfinite(idss):
        errors.append("IDSS ต้องเป็นตัวเลขปกติ (ไม่ใช่ NaN/Infinity)")
    if not math.isfinite(vp):
        errors.append("VP ต้องเป็นตัวเลขปกติ (ไม่ใช่ NaN/Infinity)")

    if math.isfinite(vdd) and vdd <= 0:
        errors.append("VDD ต้องมากกว่า 0 V")
    if math.isfinite(rd) and rd < 0:
        errors.append("RD ต้องไม่ติดลบ (kOhm)")
    if math.isfinite(rs) and rs <= 0:
        errors.append("RS ต้องมากกว่า 0 kOhm (ถ้า RS=0 จะไม่เกิด self-bias)")
    if rg is not None and math.isfinite(rg) and rg <= 0:
        errors.append("RG ต้องมากกว่า 0 kOhm")
    if math.isfinite(idss) and idss <= 0:
        errors.append("IDSS ต้องมากกว่า 0 mA")
    if math.isfinite(vp) and vp >= 0:
        errors.append("VP ต้องน้อยกว่า 0 V สำหรับ N-channel JFET (ตามสัญลักษณ์ใน Lab นี้)")

    if math.isfinite(vdd) and math.isfinite(rd) and math.isfinite(rs) and (rd + rs) == 0:
        warnings.append("RD+RS = 0 ทำให้ไม่สามารถกำหนดจุดทำงาน self-bias ได้ตามปกติ")
    if rg is not None and math.isfinite(rg):
        warnings.append("RG ไม่กระทบ Q-point ในโมเดล DC อุดมคติ (IG ~= 0) แต่เป็นส่วนของวงจรจริง")

    return ValidationResult(ok=len(errors) == 0, errors=errors, warnings=warnings)


def shockley_id(vgs: float, idss: float, vp: float) -> tuple[float, str]:
    """Compute drain current ID (mA) from Shockley equation.

    Returns (id_ma, status).
    status:
      - "active"      : VP < VGS <= 0, use Shockley equation
      - "cutoff"      : VGS <= VP, ID = 0
      - "out_of_scope": VGS > 0, outside this lab's model (do not use quadratic)
      - "invalid"     : invalid parameters
    """
    if idss <= 0 or vp >= 0:
        return 0.0, "invalid"

    if vgs > 0:
        # Out of lab scope: do not apply Shockley quadratic beyond checked range.
        return 0.0, "out_of_scope"
    if vgs <= vp:
        return 0.0, "cutoff"

    id_ma = idss * (1.0 - (vgs / vp)) ** 2
    # Numerical guard
    if id_ma < 0:
        id_ma = 0.0
    return id_ma, "active"


def transfer_points(idss: float, vp: float, step: float = 0.05) -> list[dict[str, float | str]]:
    """Generate transfer-curve points from VGS=VP to VGS=0."""
    if vp >= 0 or idss <= 0 or step <= 0:
        return []

    points: list[dict[str, float | str]] = []
    # include VP and 0 endpoints
    n_steps = int(math.floor((0.0 - vp) / step))
    vgs_values = [vp + i * step for i in range(n_steps + 1)]
    if not vgs_values or vgs_values[-1] < -1e-9:
        vgs_values.append(0.0)
    # Ensure last is exactly 0.0
    if abs(vgs_values[-1]) > 1e-9:
        vgs_values.append(0.0)
    else:
        vgs_values[-1] = 0.0

    seen: set[float] = set()
    for vgs in vgs_values:
        # clamp small floating drift
        if vgs > 0:
            vgs = 0.0
        if vgs < vp:
            vgs = vp
        key = round(vgs, 9)
        if key in seen:
            continue
        seen.add(key)
        id_ma, status = shockley_id(vgs, idss, vp)
        points.append({
            "vgs_v": round(vgs, 6),
            "id_ma": round(id_ma, 6),
            "status": status,
        })
    return points


def nice_step(data_range: float, target_ticks: int = 8) -> float:
    """Choose a human-friendly tick step."""
    if data_range <= 0 or target_ticks <= 0:
        return 1.0
    raw = data_range / target_ticks
    exponent = math.floor(math.log10(raw))
    base = raw / (10 ** exponent)
    if base <= 1.0:
        nice_base = 1.0
    elif base <= 2.0:
        nice_base = 2.0
    elif base <= 5.0:
        nice_base = 5.0
    else:
        nice_base = 10.0
    return nice_base * (10 ** exponent)


def axis_scale(vmin: float, vmax: float, target_ticks: int = 8) -> dict[str, object]:
    """Calculate axis min/max/step/ticks and show the calculation."""
    data_range = vmax - vmin
    step = nice_step(data_range, target_ticks=target_ticks)
    # For min/max aligned to step when sensible
    if vmin == 0.0:
        axis_min = 0.0
    else:
        axis_min = math.floor(vmin / step) * step
    axis_max = math.ceil(vmax / step) * step
    if axis_max < vmax:
        axis_max = vmax

    ticks: list[float] = []
    t = axis_min
    # guard against floating accumulation
    for _ in range(500):
        if t > axis_max + step * 0.5:
            break
        ticks.append(round(t, 6))
        t += step
    # ensure endpoints included
    if not ticks or ticks[0] > vmin + 1e-9:
        ticks.insert(0, round(axis_min, 6))
    if ticks[-1] < vmax - 1e-9:
        ticks.append(round(axis_max, 6))

    tick_count = len(ticks) - 1 if len(ticks) > 1 else 0
    return {
        "data_min": vmin,
        "data_max": vmax,
        "range": data_range,
        "step": step,
        "axis_min": axis_min,
        "axis_max": axis_max,
        "ticks": ticks,
        "tick_count": tick_count,
    }


def format_scale(name: str, unit: str, scale: dict[str, object]) -> str:
    """Format scale calculation as readable CLI text."""
    ticks = scale["ticks"]
    assert isinstance(ticks, list)
    ticks_str = ", ".join(f"{t:g}" for t in ticks)
    return (
        f"{name} ({unit}):\n"
        f"  data min = {scale['data_min']:g} {unit}, data max = {scale['data_max']:g} {unit}\n"
        f"  range = max - min = {scale['data_max']:g} - ({scale['data_min']:g}) = {scale['range']:g} {unit}\n"
        f"  chosen step = {scale['step']:g} {unit} (nice step)\n"
        f"  axis min/max = {scale['axis_min']:g} .. {scale['axis_max']:g} {unit}\n"
        f"  tick count = {scale['tick_count']} intervals\n"
        f"  ticks = [{ticks_str}]"
    )
