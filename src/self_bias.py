"""Self-bias Q-point solver for N-channel JFET.

Units convention (fixed):
- VDD, VGS, VDS, VP : V
- ID, IDSS : mA
- RD, RS : kOhm
"""

from __future__ import annotations

import math

from .jfet_model import shockley_id


def solve_self_bias_qpoint(
    vdd: float,
    rd: float,
    rs: float,
    idss: float,
    vp: float,
) -> dict[str, object]:
    """Solve N-channel JFET self-bias operating point.

    Equations:
      VG ~= 0 (gate through RG to ground, IG ~= 0)
      VS = ID * RS
      VGS = VG - VS = -ID * RS
      Shockley (valid region): ID = IDSS * (1 - VGS/VP)^2, for VP <= VGS <= 0, VP < 0

    Returns a dict with calculation details and status.
    """
    result: dict[str, object] = {
        "valid": False,
        "vdd_v": vdd,
        "rd_kohm": rd,
        "rs_kohm": rs,
        "idss_ma": idss,
        "vp_v": vp,
        "idq_ma": None,
        "vgsq_v": None,
        "vdsq_v": None,
        "vs_v": None,
        "vd_v": None,
        "status": "",
        "warnings": [],
        "notes": [],
        "roots_vgs": [],
    }
    warnings: list[str] = []
    notes: list[str] = []

    if vp >= 0:
        result["status"] = "Invalid input: VP must be < 0 for N-channel JFET"
        result["warnings"] = warnings
        result["notes"] = notes
        return result
    if idss <= 0:
        result["status"] = "Invalid input: IDSS must be > 0"
        result["warnings"] = warnings
        result["notes"] = notes
        return result
    if rs <= 0:
        result["status"] = "Invalid input: RS must be > 0 for self-bias"
        result["warnings"] = warnings
        result["notes"] = notes
        return result
    if vdd <= 0:
        result["status"] = "Invalid input: VDD must be > 0"
        result["warnings"] = warnings
        result["notes"] = notes
        return result
    if rd < 0:
        result["status"] = "Invalid input: RD must be >= 0"
        result["warnings"] = warnings
        result["notes"] = notes
        return result

    # Quadratic in VGS:
    # A*VGS^2 + B*VGS + C = 0
    # A = IDSS / VP^2
    # B = (-2*IDSS/VP) + (1/RS)
    # C = IDSS
    a = idss / (vp ** 2)
    b = (-2.0 * idss / vp) + (1.0 / rs)
    c = idss
    discriminant = b * b - 4.0 * a * c

    notes.append("Self-bias: VGS = -ID*RS (เพราะ VG ~= 0, IG ~= 0)")
    notes.append("แทนใน Shockley: IDSS*(1 - VGS/VP)^2 = -VGS/RS")
    notes.append(f"สมการกำลังสอง: ({a:g})*VGS^2 + ({b:g})*VGS + ({c:g}) = 0")
    notes.append(f"Discriminant = {discriminant:g}")

    if discriminant < 0:
        result["status"] = "No real solution (ตรวจสอบพารามิเตอร์)"
        result["warnings"] = warnings
        result["notes"] = notes
        return result

    sqrt_disc = math.sqrt(discriminant)
    vgs1 = (-b + sqrt_disc) / (2.0 * a)
    vgs2 = (-b - sqrt_disc) / (2.0 * a)
    roots = [vgs1, vgs2]
    result["roots_vgs"] = [round(vgs1, 9), round(vgs2, 9)]
    notes.append(f"ราก VGS ที่ได้: {vgs1:.6g} V, {vgs2:.6g} V")

    # Select physically valid root: VP <= VGS <= 0
    valid_roots = [r for r in roots if (vp - 1e-9) <= r <= 1e-9]
    if not valid_roots:
        result["status"] = "No physically valid root in range VP <= VGS <= 0"
        warnings.append("รากทั้งหมดอยู่นอกช่วง VP <= VGS <= 0")
        result["warnings"] = warnings
        result["notes"] = notes
        return result

    # Prefer root strictly inside range; if both valid pick the one closer to 0? usually one is outside.
    # Choose the root with larger VGS (closer to 0, less negative) when both in range is unlikely,
    # but better choose the one that also gives valid non-negative small ID and satisfies equations.
    def root_score(r: float) -> tuple[int, float]:
        # score: in preferred open range first, then by abs distance from midpoint
        in_strict = 1 if (vp < r < 0) else 0
        return (in_strict, -abs(r))

    valid_roots.sort(key=root_score, reverse=True)
    vgsq = valid_roots[0]
    # clamp tiny float noise
    if vgsq > 0:
        vgsq = 0.0
    if vgsq < vp:
        vgsq = vp

    idq = -vgsq / rs  # mA because V/kOhm = mA
    # Cross-check with Shockley
    id_shockley, id_status = shockley_id(vgsq, idss, vp)
    notes.append(f"เลือก Physical Root: VGSQ = {vgsq:.6g} V (อยู่ในช่วง {vp:g} <= VGS <= 0)")
    notes.append(f"IDQ จาก self-bias: ID = -VGS/RS = -({vgsq:.6g})/({rs:g}) = {idq:.6g} mA")
    notes.append(f"ID จาก Shockley ที่ VGSQ: {id_shockley:.6g} mA (status={id_status})")

    if abs(idq - id_shockley) > max(0.01, abs(idq) * 0.001):
        warnings.append("ค่ากระแสจากสองสมการไม่ตรงกัน (อาจมีปัญหาทางตัวเลข)")

    vs = idq * rs
    vd = vdd - idq * rd
    vds = vdd - idq * (rd + rs)

    result["vgsq_v"] = vgsq
    result["idq_ma"] = idq
    result["vs_v"] = vs
    result["vd_v"] = vd
    result["vdsq_v"] = vds

    # Region checks
    status_parts: list[str] = []
    is_valid = True

    if id_status == "out_of_scope":
        is_valid = False
        status_parts.append("Out of scope (VGS > 0)")
        warnings.append("VGS > 0 อยู่นอกขอบเขตของ Lab นี้")
    elif id_status == "cutoff":
        status_parts.append("Cutoff (ID ≈ 0)")
        warnings.append("จุดทำงานอยู่ที่ cutoff")

    # Saturation condition for N-channel JFET: VDS >= VGS - VP
    saturation_limit = vgsq - vp  # since VP negative, VGS-VP is >=0
    notes.append(f"เงื่อนไข Saturation (N-JFET): VDS >= VGS - VP")
    notes.append(f"VGS - VP = ({vgsq:.6g}) - ({vp:g}) = {saturation_limit:.6g} V")
    notes.append(f"VDS = VDD - ID*(RD+RS) = {vdd:g} - {idq:.6g}*({rd:g}+{rs:g}) = {vds:.6g} V")

    if vds < 0:
        is_valid = False
        warnings.append("VDS ติดลบ: การตั้งค่า bias ไม่สมเหตุผลสำหรับวงจรนี้")
        status_parts.append("Invalid bias (VDS < 0)")
    elif vds < saturation_limit - 1e-9:
        is_valid = False
        warnings.append(
            "VDS < VGS - VP: ไม่ผ่านเงื่อนไข Saturation ของโมเดล Shockley "
            "(Model not applicable / อาจอยู่ใน Ohmic region)"
        )
        status_parts.append("WARNING: Model not applicable (not in saturation)")
    else:
        status_parts.append("Saturation region (Shockley valid)")

    # Extra sanity
    if idq < -1e-9:
        is_valid = False
        warnings.append("IDQ ติดลบ ซึ่งไม่สมเหตุผลทางกายภาพ")
        status_parts.append("Invalid (negative ID)")

    result["valid"] = is_valid and len(valid_roots) > 0 and vds >= saturation_limit - 1e-9 and vds >= 0
    result["status"] = " | ".join(status_parts) if status_parts else "OK"
    result["warnings"] = warnings
    result["notes"] = notes
    return result
