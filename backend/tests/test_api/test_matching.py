"""作物匹配 API 测试（M5/T5.7）：POST /api/match。"""

from __future__ import annotations


def _material_id(seeded_client) -> str:
    resp = seeded_client.get("/api/materials")
    assert resp.status_code == 200
    materials = resp.json()
    assert materials
    return materials[0]["id"]


def _layers(mid: str) -> list[dict]:
    return [{"material_id": mid, "thickness": 100.0, "unit": "μm"}]


def _record_payload(mid: str, name: str = "匹配方案") -> dict:
    return {
        "name": name,
        "layers": _layers(mid),
        "config": {"sample_points": 200},
        "thermal": {
            "total_thickness_um": 100.0,
            "density": 920.0,
            "specific_heat": 1900.0,
            "thermal_conductivity": 0.33,
            "coverage": {"PE": 1.0},
            "layer_details": [
                {"material_id": mid, "thickness_um": 100.0},
            ],
        },
        "longwave": {
            "emissivity": 0.85,
            "absorptivity": 0.85,
            "band_min_nm": 8000.0,
            "band_max_nm": 14000.0,
            "blackbody_temp_k": 300.0,
        },
        "par": {"t_par": 0.86, "t_par_w": 0.84},
        "spectral_summary": {
            "uv_mean_t": 0.50,
            "visible_mean_t": 0.86,
            "nir_mean_t": 0.80,
            "longwave_mean_t": 0.12,
        },
        "degraded": {"triggered": False, "events": []},
        "match_scores": {},
    }


def test_match_with_layers(seeded_client) -> None:
    """layers 方式：返回全部种子作物的评分结构，按综合分降序（T5.7 验收）。"""
    mid = _material_id(seeded_client)
    resp = seeded_client.post("/api/match", json={"layers": _layers(mid)})
    assert resp.status_code == 200
    data = resp.json()
    assert data["weights"] == {"spectral": 0.5, "env": 0.5}
    results = data["results"]
    assert results
    for item in results:
        assert set(item) == {
            "crop_id", "name", "spectral_score", "temperature_score",
            "humidity_score", "env_score", "total_score", "evaluated",
        }
        assert isinstance(item["name"], str)
        assert item["spectral_score"] is not None
        assert item["env_score"] is not None
        assert item["total_score"] is not None
        assert isinstance(item["evaluated"], list)
    totals = [r["total_score"] for r in results]
    assert totals == sorted(totals, reverse=True)


def test_match_with_record_id(seeded_client) -> None:
    """record_id 方式：保存记录后按记录重算匹配。"""
    mid = _material_id(seeded_client)
    saved = seeded_client.post("/api/records", json=_record_payload(mid)).json()
    resp = seeded_client.post("/api/match", json={"record_id": saved["id"]})
    assert resp.status_code == 200
    data = resp.json()
    assert data["results"]
    # 与 layers 方式排名一致（记录保存的采样点数与默认不同，分数允许微差）
    layers_resp = seeded_client.post("/api/match", json={"layers": _layers(mid)})
    assert layers_resp.status_code == 200
    assert [r["name"] for r in data["results"]] == [
        r["name"] for r in layers_resp.json()["results"]
    ]


def test_match_validation(seeded_client) -> None:
    """record_id 与 layers 必须且只能提供其一 → 都给/都不给均 422。"""
    mid = _material_id(seeded_client)
    both = {"record_id": "x", "layers": _layers(mid)}
    assert seeded_client.post("/api/match", json=both).status_code == 422
    assert seeded_client.post("/api/match", json={}).status_code == 422


def test_match_record_not_found(seeded_client) -> None:
    """不存在的记录 → 404。"""
    resp = seeded_client.post("/api/match", json={"record_id": "no-such"})
    assert resp.status_code == 404


def test_match_evaluated_subitems(seeded_client) -> None:
    """无温/湿区间的作物：evaluated 不含对应子项。"""
    mid = _material_id(seeded_client)
    resp = seeded_client.post(
        "/api/crops",
        json={"name": "无区间作物", "light_preference": "中性"},
    )
    assert resp.status_code == 201
    resp = seeded_client.post("/api/match", json={"layers": _layers(mid)})
    assert resp.status_code == 200
    by_name = {r["name"]: r for r in resp.json()["results"]}
    target = by_name["无区间作物"]
    assert "光谱" in target["evaluated"]
    assert "温度" not in target["evaluated"]
    assert "湿度" not in target["evaluated"]
    # 有温度子项缺失时 env_score 由其他已评估子项归一化（仍可评分）
    assert target["total_score"] is not None
