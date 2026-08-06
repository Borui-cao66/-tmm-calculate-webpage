"""记录 API 测试（M4）：保存、管理、两两/汇总对比。"""

from __future__ import annotations

import pytest

from app.config import CHARTS_DIR


def _first_material_id(client) -> str:
    resp = client.get("/api/materials")
    assert resp.status_code == 200
    return resp.json()[0]["id"]


def _save_payload(material_id: str, name: str = "方案A") -> dict:
    return {
        "name": name,
        "layers": [
            {"material_id": material_id, "thickness": 100.0, "unit": "μm"},
            {"material_id": material_id, "thickness": 50.0, "unit": "μm"},
        ],
        "config": {"sample_points": 200},
        "thermal": {
            "total_thickness_um": 150.0,
            "density": 920.0,
            "specific_heat": 1900.0,
            "thermal_conductivity": 0.33,
            "coverage": {"PE": 1.0},
            "layer_details": [
                {"material_id": material_id, "thickness_um": 100.0},
                {"material_id": material_id, "thickness_um": 50.0},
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
        "match_scores": {"best": {"crop": "番茄", "score": 0.88}},
    }


def test_save_and_read_record(seeded_client) -> None:
    """保存后可按 id 完整读回结构与汇总（T4.1 验收）。"""
    mid = _first_material_id(seeded_client)
    resp = seeded_client.post("/api/records", json=_save_payload(mid))
    assert resp.status_code == 201
    created = resp.json()
    assert created["name"] == "方案A"
    record_id = created["id"]
    assert len(created["layers"]) == 2
    assert created["layers"][0]["material_name"]
    assert created["longwave"]["emissivity"] == 0.85
    assert created["par"]["t_par"] == 0.86

    detail = seeded_client.get(f"/api/records/{record_id}")
    assert detail.status_code == 200
    data = detail.json()
    assert data["id"] == record_id
    assert data["name"] == "方案A"
    assert data["config"]["sample_points"] == 200
    assert data["thermal"]["total_thickness_um"] == 150.0
    assert data["spectral_summary"]["visible_mean_t"] == 0.86
    assert data["degraded"]["triggered"] is False
    assert [layer["thickness"] for layer in data["layers"]] == [100.0, 50.0]


def test_save_record_missing_material(seeded_client) -> None:
    """引用不存在的材料 → 422。"""
    payload = _save_payload("not-exist-material")
    resp = seeded_client.post("/api/records", json=payload)
    assert resp.status_code == 422


def test_get_record_not_found(seeded_client) -> None:
    """不存在的记录 → 404。"""
    resp = seeded_client.get("/api/records/no-such-id")
    assert resp.status_code == 404


def test_save_record_saves_layers_only(seeded_client) -> None:
    """全光谱数组不落库：optical 输出仅含汇总指标。"""
    mid = _first_material_id(seeded_client)
    resp = seeded_client.post("/api/records", json=_save_payload(mid))
    assert resp.status_code == 201
    data = resp.json()
    assert "wavelengths_nm" not in data
    assert "transmittance" not in data


# ---- T4.2 记录管理 ------------------------------------------------------------


def _create(seeded_client, mid: str, name: str) -> str:
    resp = seeded_client.post("/api/records", json=_save_payload(mid, name))
    assert resp.status_code == 201
    return resp.json()["id"]


def test_list_records_with_summary(seeded_client) -> None:
    """列表含公共指标摘要与最佳匹配。"""
    mid = _first_material_id(seeded_client)
    _create(seeded_client, mid, "方案A")
    _create(seeded_client, mid, "方案B")
    resp = seeded_client.get("/api/records")
    assert resp.status_code == 200
    items = resp.json()
    assert len(items) == 2
    first = items[0]
    assert first["summary"]["total_thickness"] == 150.0
    assert first["summary"]["emissivity_short"] == 0.85
    assert first["summary"]["visible_t"] == 0.86
    assert first["best_match"] == {"crop": "番茄", "score": 0.88}


def test_list_records_keyword(seeded_client) -> None:
    """按名称关键字过滤。"""
    mid = _first_material_id(seeded_client)
    _create(seeded_client, mid, "温室A")
    _create(seeded_client, mid, "大棚B")
    resp = seeded_client.get("/api/records", params={"keyword": "温室"})
    assert resp.status_code == 200
    items = resp.json()
    assert len(items) == 1
    assert items[0]["name"] == "温室A"


def test_rename_record(seeded_client) -> None:
    """重命名后详情返回新名称。"""
    mid = _first_material_id(seeded_client)
    record_id = _create(seeded_client, mid, "旧名")
    resp = seeded_client.put(
        f"/api/records/{record_id}", json={"name": "新名"}
    )
    assert resp.status_code == 200
    assert resp.json()["name"] == "新名"
    detail = seeded_client.get(f"/api/records/{record_id}").json()
    assert detail["name"] == "新名"


def test_delete_record(seeded_client) -> None:
    """删除后详情 404，列表不再包含。"""
    mid = _first_material_id(seeded_client)
    record_id = _create(seeded_client, mid, "待删除")
    resp = seeded_client.delete(f"/api/records/{record_id}")
    assert resp.status_code == 204
    assert seeded_client.get(f"/api/records/{record_id}").status_code == 404
    assert seeded_client.get("/api/records").json() == []


def test_delete_record_removes_chart_files(seeded_client) -> None:
    """删除记录同时清理其关联图表文件（T4.2 验收）。"""
    mid = _first_material_id(seeded_client)
    # 先生成一张结构图，拿到落盘 URL
    chart_resp = seeded_client.post(
        "/api/charts/structure",
        json={
            "layers": [
                {"name": "PE", "thickness_um": 100.0},
                {"name": "EVA", "thickness_um": 200.0},
            ],
            "language": "zh",
        },
    )
    assert chart_resp.status_code == 200
    chart_url = chart_resp.json()["files"][0]["url"]

    payload = _save_payload(mid, "带图记录")
    payload["charts"] = [{"type": "structure", "format": "png", "url": chart_url}]
    record_id = seeded_client.post("/api/records", json=payload).json()["id"]

    # 记录关联的图表文件存在
    file_resp = seeded_client.get(chart_url)
    assert file_resp.status_code == 200

    seeded_client.delete(f"/api/records/{record_id}")
    assert seeded_client.get(chart_url).status_code == 404


def test_delete_record_releases_material_reference(seeded_client) -> None:
    """删除记录后其层引用一并清理，材料可再删除（T8.12 回归）。"""
    created = seeded_client.post(
        "/api/materials",
        json={
            "name": "回归测试膜",
            "category": "膜材",
            "optical": [
                {"wavelength_nm": 400.0, "n": 1.5, "k": 0.0001},
                {"wavelength_nm": 800.0, "n": 1.5, "k": 0.001},
            ],
        },
    )
    assert created.status_code == 201
    mid = created.json()["id"]

    record_id = _create(seeded_client, mid, "引用材料记录")
    # 记录引用期间材料不可删除
    blocked = seeded_client.delete(f"/api/materials/{mid}")
    assert blocked.status_code == 409

    seeded_client.delete(f"/api/records/{record_id}")
    assert seeded_client.delete(f"/api/materials/{mid}").status_code == 204


# ---- T4.4 两两对比 ------------------------------------------------------------


def _merge(dest: dict, src: object) -> None:
    if not isinstance(src, dict):
        return
    for key, value in src.items():
        if isinstance(value, dict) and isinstance(dest.get(key), dict):
            _merge(dest[key], value)  # type: ignore[arg-type]
        else:
            dest[key] = value


def _create_variant(seeded_client, mid: str, name: str, **overrides: object) -> str:
    payload = _save_payload(mid, name)
    _merge(payload, dict(overrides))
    resp = seeded_client.post("/api/records", json=payload)
    assert resp.status_code == 201
    return resp.json()["id"]


def _cleanup_charts(data: dict) -> None:
    for entry in data["charts"]:
        (CHARTS_DIR / entry["url"].rsplit("/", 1)[-1]).unlink(missing_ok=True)


def test_compare_pair(seeded_client) -> None:
    """两两对比：差异值与差异百分比正确，对比图生成成功。"""
    mid = _first_material_id(seeded_client)
    id1 = _create(seeded_client, mid, "方案A")
    id2 = _create_variant(
        seeded_client,
        mid,
        "方案B",
        thermal={"total_thickness_um": 100.0},
        longwave={"emissivity": 0.90},
        par={"t_par": 0.80},
    )
    resp = seeded_client.post("/api/records/compare/pair", json=[id1, id2])
    assert resp.status_code == 200
    data = resp.json()
    assert len(data["rows"]) == 12
    rows = {row["key"]: row for row in data["rows"]}

    total = rows["total_thickness"]
    assert total["value1"] == 150.0
    assert total["value2"] == 100.0
    assert total["diff"] == pytest.approx(-50.0)
    assert total["diff_pct"] == pytest.approx(-33.333, abs=0.01)

    emiss = rows["emissivity_short"]
    assert emiss["diff"] == pytest.approx(0.05)
    assert emiss["diff_pct"] == pytest.approx(5.882, abs=0.01)
    assert rows["par_t"]["value2"] == 0.80

    # 图例标签使用记录名
    assert len(data["charts"]) == 2
    assert all(f["type"] == "comparison" for f in data["charts"])
    try:
        for entry in data["charts"]:
            assert seeded_client.get(entry["url"]).status_code == 200
    finally:
        _cleanup_charts(data)


def test_compare_pair_not_found(seeded_client) -> None:
    """对比的任一记录不存在 → 404。"""
    mid = _first_material_id(seeded_client)
    id1 = _create(seeded_client, mid, "存在")
    resp = seeded_client.post(
        "/api/records/compare/pair", json=[id1, "no-such-id"]
    )
    assert resp.status_code == 404


def test_compare_pair_tiny_base_pct_none(seeded_client) -> None:
    """基数过小（比例指标 <0.001）时差异百分比返回 null（T8.12 回归）。"""
    mid = _first_material_id(seeded_client)
    id1 = _create_variant(
        seeded_client,
        mid,
        "极小基",
        spectral_summary={"uv_mean_t": 1e-6, "visible_mean_t": 0.86},
    )
    id2 = _create_variant(
        seeded_client,
        mid,
        "正常基",
        spectral_summary={"uv_mean_t": 0.4, "visible_mean_t": 0.86},
    )
    resp = seeded_client.post("/api/records/compare/pair", json=[id1, id2])
    assert resp.status_code == 200
    rows = {row["key"]: row for row in resp.json()["rows"]}
    uv = rows["uv_t"]
    assert uv["value1"] == 1e-6
    assert uv["diff"] == pytest.approx(0.4 - 1e-6)
    assert uv["diff_pct"] is None  # 近零基数不计算百分比
    assert rows["visible_t"]["diff_pct"] == pytest.approx(0.0)


def test_compare_pair_invalid_body(seeded_client) -> None:
    """id 数量非 2 → 422。"""
    mid = _first_material_id(seeded_client)
    id1 = _create(seeded_client, mid, "方案A")
    resp = seeded_client.post(
        "/api/records/compare/pair", json=[id1]
    )
    assert resp.status_code == 422


# ---- T4.5 多记录汇总对比 -------------------------------------------------------


def test_compare_multi_all(seeded_client) -> None:
    """空数组=全部记录：指标矩阵完整、汇总图生成成功。"""
    mid = _first_material_id(seeded_client)
    _create(seeded_client, mid, "方案A")
    _create(seeded_client, mid, "方案B")
    _create(seeded_client, mid, "方案C")
    resp = seeded_client.post("/api/records/compare/multi", json=[])
    assert resp.status_code == 200
    data = resp.json()
    assert len(data["records"]) == 3
    names = {r["name"] for r in data["records"]}
    assert names == {"方案A", "方案B", "方案C"}
    first = data["records"][0]
    assert first["summary"]["total_thickness"] == 150.0
    assert data["sort_by"] is None
    assert len(data["charts"]) == 2
    try:
        for entry in data["charts"]:
            assert seeded_client.get(entry["url"]).status_code == 200
    finally:
        _cleanup_charts(data)


def test_compare_multi_by_ids(seeded_client) -> None:
    """按 id 列表取记录，且顺序保持。"""
    mid = _first_material_id(seeded_client)
    id1 = _create(seeded_client, mid, "方案A")
    id2 = _create(seeded_client, mid, "方案B")
    resp = seeded_client.post(
        "/api/records/compare/multi", json=[id2, id1]
    )
    assert resp.status_code == 200
    data = resp.json()
    assert [r["id"] for r in data["records"]] == [id2, id1]


def test_compare_multi_sort(seeded_client) -> None:
    """按指定指标降序排序（有值在前，None 在最后）。"""
    mid = _first_material_id(seeded_client)
    _create_variant(
        seeded_client, mid, "厚膜", thermal={"total_thickness_um": 300.0}
    )
    _create_variant(
        seeded_client, mid, "薄膜", thermal={"total_thickness_um": 80.0}
    )
    _create(seeded_client, mid, "中膜")  # 150.0
    resp = seeded_client.post(
        "/api/records/compare/multi",
        json=[],
        params={"sort_by": "total_thickness"},
    )
    assert resp.status_code == 200
    data = resp.json()
    assert data["sort_by"] == "total_thickness"
    thicknesses = [
        r["summary"]["total_thickness"] for r in data["records"]
    ]
    assert thicknesses == [300.0, 150.0, 80.0]


def test_compare_multi_invalid_sort(seeded_client) -> None:
    """非法排序指标 → 422。"""
    mid = _first_material_id(seeded_client)
    _create(seeded_client, mid, "方案A")
    resp = seeded_client.post(
        "/api/records/compare/multi",
        json=[],
        params={"sort_by": "not_a_metric"},
    )
    assert resp.status_code == 422
