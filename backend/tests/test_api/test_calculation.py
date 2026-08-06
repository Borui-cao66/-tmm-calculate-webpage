"""计算 API 接口测试：执行计算 / 校验接口正反例。"""

from __future__ import annotations

from app.seed_data import seed_id


def _pe_layer() -> dict:
    return {"material_id": seed_id("material", "聚乙烯膜（PE）"), "thickness": 100.0, "unit": "μm"}


def _valid_payload() -> dict:
    return {
        "layers": [_pe_layer()],
        "config": {"sample_points": 40, "wavelength_min_nm": 400.0, "wavelength_max_nm": 10000.0},
    }


def test_run_calculation(seeded_client) -> None:
    resp = seeded_client.post("/api/calculation", json=_valid_payload())
    assert resp.status_code == 200
    data = resp.json()
    assert "thermal" in data
    assert "optical" in data
    assert len(data["optical"]["wavelengths_nm"]) == 40
    assert len(data["optical"]["transmittance"]) == 40
    assert "emissivity" in data["longwave"]
    assert "t_par" in data["par"]
    assert "spectral_summary" in data
    assert "degraded" in data


def test_validate_endpoint(seeded_client) -> None:
    resp = seeded_client.post("/api/calculation/validate", json=_valid_payload())
    assert resp.status_code == 200
    assert resp.json() == {"valid": True}


def test_validate_empty_layers(seeded_client) -> None:
    resp = seeded_client.post("/api/calculation/validate", json={"layers": []})
    assert resp.status_code == 422
    assert resp.json()["code"] == "VALIDATION_ERROR"


def test_validate_too_many_layers(seeded_client) -> None:
    payload = {"layers": [_pe_layer()] * 11}
    resp = seeded_client.post("/api/calculation/validate", json=payload)
    assert resp.status_code == 422


def test_calculation_material_not_found(seeded_client) -> None:
    payload = {
        "layers": [{"material_id": "不存在", "thickness": 1.0}],
        "config": {},
    }
    resp = seeded_client.post("/api/calculation", json=payload)
    assert resp.status_code == 404
    assert resp.json()["code"] == "MATERIAL_NOT_FOUND"
    assert resp.json()["message"] == "材料不存在"


def test_calculation_invalid_config(seeded_client) -> None:
    payload = _valid_payload()
    payload["config"]["wavelength_min_nm"] = 2000.0
    payload["config"]["wavelength_max_nm"] = 1000.0
    resp = seeded_client.post("/api/calculation", json=payload)
    assert resp.status_code == 422
    assert "波长范围非法" in resp.json()["message"]


def test_calculation_invalid_thickness(seeded_client) -> None:
    payload = {
        "layers": [{"material_id": seed_id("material", "聚乙烯膜（PE）"), "thickness": -5.0}],
        "config": {},
    }
    resp = seeded_client.post("/api/calculation", json=payload)
    assert resp.status_code == 422


def test_calculation_invalid_polarization(seeded_client) -> None:
    payload = _valid_payload()
    payload["config"]["polarization"] = "x"
    resp = seeded_client.post("/api/calculation", json=payload)
    assert resp.status_code == 422
