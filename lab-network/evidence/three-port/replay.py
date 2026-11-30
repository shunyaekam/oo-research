"""Replay two digitized hardware settings from MIT RLE Figure 4(a)."""

import hashlib
import json
from pathlib import Path


def replay():
    snapshot = Path(__file__).with_name("mit-figure4a.json").read_bytes()
    figure = json.loads(snapshot)
    axis = figure["ratio_axis_y_px"]
    span = axis["0_percent"] - axis["100_percent"]
    points = []
    for point in figure["points"]:
        ratios = [(axis["0_percent"] - y) / span for y in point["output_marker_y_px"]]
        normalized = [ratio / sum(ratios) for ratio in ratios]
        returned, other_a, other_b = normalized
        points.append({
            "straight_length_um": point["straight_length_um"],
            "normalized_output_fractions": [round(value, 2) for value in normalized],
            "single_setting_contrast": round(returned - (other_a + other_b) / 2, 2),
            "return_below_ideal_minimum": returned < 1 / 9,
        })
    return {
        "evidence_kind": figure["kind"],
        "source": figure["source"],
        "source_sha256": figure["source_sha256"],
        "snapshot_sha256": hashlib.sha256(snapshot).hexdigest(),
        "input_port": figure["input_port"],
        "waveguide_separation_um": figure["waveguide_separation_um"],
        "wavelength_nm": figure["wavelength_nm"],
        "polarization": figure["polarization"],
        "settings": points,
        "phase_average_decision": "unavailable",
        "missing": [
            "independently calibrated phase settings and phase errors",
            "input 2 relabeling control",
            "raw readings, backgrounds, repetitions, and detector response",
            "bounds on coupling imbalance, detuning, and differential loss",
        ],
    }


if __name__ == "__main__":
    print(json.dumps(replay(), indent=2))
