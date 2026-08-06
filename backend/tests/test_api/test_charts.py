"""图表 API 测试（T3.8）：4 类图表生成与文件访问。"""

from __future__ import annotations

import matplotlib

from app.config import CHARTS_DIR

matplotlib.use("Agg")


def _spectrum_payload() -> dict:
    wl = [400.0, 500.0, 600.0, 700.0, 800.0]
    return {
        "wavelengths_nm": wl,
        "transmittance": [0.80, 0.84, 0.88, 0.86, 0.82],
        "reflectance": [0.10, 0.08, 0.06, 0.07, 0.09],
        "absorptance": [0.10, 0.08, 0.06, 0.07, 0.09],
        "language": "zh",
        "par_mean_t": 0.85,
        "emissivity": 0.12,
    }


def _comparison_payload() -> dict:
    return {
        "scheme_names": ["方案A", "方案B"],
        "metrics": {
            "thermal_conductivity": [0.33, 0.24],
            "emissivity_short": [0.82, 0.90],
            "par_t": [0.86, 0.80],
        },
        "language": "zh",
    }


def _match_payload(n: int = 2) -> dict:
    return {
        "crops": [f"作物{i}" for i in range(n)],
        "spectrum_scores": [0.9, 0.8][:n],
        "temperature_scores": [0.8, 0.7][:n],
        "humidity_scores": [0.7, 0.9][:n],
        "language": "zh",
    }


def _structure_payload() -> dict:
    return {
        "layers": [
            {"name": "PE 外膜", "thickness_um": 100.0},
            {"name": "EVA 保温层", "thickness_um": 200.0},
            {"name": "PVC 内膜", "thickness_um": 150.0},
        ],
        "language": "zh",
    }


def _cleanup(files: list[dict]) -> None:
    for entry in files:
        (CHARTS_DIR / entry["url"].rsplit("/", 1)[-1]).unlink(missing_ok=True)


def test_spectrum_chart_endpoint(client) -> None:
    resp = client.post("/api/charts/spectrum", json=_spectrum_payload())
    assert resp.status_code == 200
    data = resp.json()
    assert len(data["files"]) == 2
    formats = {f["format"] for f in data["files"]}
    assert formats == {"png", "svg"}
    assert all(f["type"] == "spectrum" for f in data["files"])
    try:
        for entry in data["files"]:
            file_resp = client.get(entry["url"])
            assert file_resp.status_code == 200
            assert len(file_resp.content) > 0
    finally:
        _cleanup(data["files"])


def test_comparison_chart_endpoint(client) -> None:
    resp = client.post("/api/charts/comparison", json=_comparison_payload())
    assert resp.status_code == 200
    data = resp.json()
    assert len(data["files"]) == 2
    assert all(f["type"] == "comparison" for f in data["files"])
    _cleanup(data["files"])


def test_match_chart_endpoint_radar(client) -> None:
    resp = client.post("/api/charts/match", json=_match_payload(2))
    assert resp.status_code == 200
    data = resp.json()
    assert len(data["files"]) == 2
    _cleanup(data["files"])


def test_match_chart_single_crop(client) -> None:
    resp = client.post("/api/charts/match", json=_match_payload(1))
    assert resp.status_code == 200
    _cleanup(resp.json()["files"])


def test_structure_chart_endpoint(client) -> None:
    resp = client.post("/api/charts/structure", json=_structure_payload())
    assert resp.status_code == 200
    data = resp.json()
    assert len(data["files"]) == 2
    assert all(f["type"] == "structure" for f in data["files"])
    _cleanup(data["files"])


def test_chart_invalid_payload(client) -> None:
    """少于 2 方案 → 422。"""
    payload = _comparison_payload()
    payload["scheme_names"] = ["仅一个"]
    resp = client.post("/api/charts/comparison", json=payload)
    assert resp.status_code == 422


def test_chart_invalid_language(client) -> None:
    """非法语言 → 422。"""
    payload = _structure_payload()
    payload["language"] = "fr"
    resp = client.post("/api/charts/structure", json=payload)
    assert resp.status_code == 422
