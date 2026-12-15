"""Flask Web Application for JFET Self-Bias Analyzer.

Run:
  py -3 app.py
Then open http://127.0.0.1:5000
"""

from __future__ import annotations

import math
from pathlib import Path

from flask import Flask, jsonify, request, send_from_directory

from src.jfet_model import axis_scale, format_scale, shockley_id, transfer_points, validate_inputs
from src.self_bias import solve_self_bias_qpoint

ROOT = Path(__file__).resolve().parent
WEB_DIR = ROOT / "web"

app = Flask(__name__, static_folder=str(WEB_DIR), static_url_path="")


@app.get("/")
def index():
    return send_from_directory(WEB_DIR, "index.html")


@app.get("/api/calculate")
def api_calculate():
    """Optional API endpoint (the web UI also calculates in real-time on client side)."""
    try:
        vdd = float(request.args.get("vdd", ""))
        rd = float(request.args.get("rd", ""))
        rs = float(request.args.get("rs", ""))
        rg = float(request.args.get("rg", "1000"))
        idss = float(request.args.get("idss", ""))
        vp = float(request.args.get("vp", ""))
    except ValueError:
        return jsonify({"ok": False, "errors": ["พารามิเตอร์ต้องเป็นตัวเลข"]}), 400

    validation = validate_inputs(vdd, rd, rs, idss, vp, rg=rg)
    x_scale = axis_scale(vp if vp < 0 else -4, 0.0, target_ticks=8)
    y_scale = axis_scale(0.0, idss if idss > 0 else 8, target_ticks=8)
    payload = {
        "ok": validation.ok,
        "errors": validation.errors,
        "warnings": validation.warnings,
        "inputs": {"vdd": vdd, "rd": rd, "rs": rs, "rg": rg, "idss": idss, "vp": vp},
        "scale": {
            "x": x_scale,
            "y": y_scale,
            "x_text": format_scale("แกน X: VGS", "V", x_scale),
            "y_text": format_scale("แกน Y: ID", "mA", y_scale),
        },
    }

    if not validation.ok:
        return jsonify(payload), 400

    q = solve_self_bias_qpoint(vdd, rd, rs, idss, vp)
    points = transfer_points(idss, vp, step=0.05)
    # Make result JSON-safe
    q_safe = {}
    for k, v in q.items():
        if isinstance(v, float):
            q_safe[k] = v if math.isfinite(v) else None
        elif isinstance(v, list):
            q_safe[k] = [x if not isinstance(x, float) or math.isfinite(x) else None for x in v]
        else:
            q_safe[k] = v
    payload["qpoint"] = q_safe
    payload["transfer_points"] = points
    payload["model_scope"] = {
        "shockley_range": "VP <= VGS <= 0",
        "cutoff_rule": "VGS <= VP -> ID = 0",
        "out_of_scope_rule": "VGS > 0 -> out of scope (do not use quadratic)",
    }
    return jsonify(payload)


if __name__ == "__main__":
    # Use 0.0.0.0 only if needed; localhost is safer for local lab use.
    app.run(host="127.0.0.1", port=5000, debug=False)
