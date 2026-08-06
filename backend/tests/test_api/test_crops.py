"""作物库 API 测试（M5/T5.1）：CRUD 与需求谱读写。"""

from __future__ import annotations


def _crop_payload(name: str = "芹菜", with_spectrum: bool = True) -> dict:
    payload = {
        "name": name,
        "opt_temp_min": 12.0,
        "opt_temp_max": 24.0,
        "humidity_min": 65.0,
        "humidity_max": 85.0,
        "light_preference": "耐阴",
        "source": "测试数据（农学手册参考值）",
        "note": "测试作物",
    }
    if with_spectrum:
        payload["spectrum"] = [
            {"wavelength_nm": 400.0, "weight": 0.30},
            {"wavelength_nm": 550.0, "weight": 0.90},
            {"wavelength_nm": 700.0, "weight": 0.60},
        ]
    return payload


def test_crop_crud_roundtrip(seeded_client) -> None:
    """新增 → 详情 → 编辑 → 删除全流程。"""
    resp = seeded_client.post("/api/crops", json=_crop_payload())
    assert resp.status_code == 201
    created = resp.json()
    crop_id = created["id"]
    assert created["name"] == "芹菜"
    assert len(created["spectrum"]) == 3
    # 需求谱按波长升序且与输入一致
    assert [p["wavelength_nm"] for p in created["spectrum"]] == [
        400.0, 550.0, 700.0,
    ]
    assert created["spectrum"][1]["weight"] == 0.90

    detail = seeded_client.get(f"/api/crops/{crop_id}")
    assert detail.status_code == 200
    assert detail.json()["name"] == "芹菜"

    resp = seeded_client.put(
        f"/api/crops/{crop_id}",
        json={"name": "西芹", "opt_temp_min": 10.0},
    )
    assert resp.status_code == 200
    assert resp.json()["name"] == "西芹"
    assert resp.json()["opt_temp_min"] == 10.0
    # 未提供 spectrum 时保持不变
    assert len(resp.json()["spectrum"]) == 3

    assert seeded_client.delete(f"/api/crops/{crop_id}").status_code == 204
    assert seeded_client.get(f"/api/crops/{crop_id}").status_code == 404


def test_crop_spectrum_replace_on_update(seeded_client) -> None:
    """更新时提供 spectrum 则整体替换（T5.1 验收）。"""
    crop_id = seeded_client.post(
        "/api/crops", json=_crop_payload("原谱")
    ).json()["id"]
    resp = seeded_client.put(
        f"/api/crops/{crop_id}",
        json={"spectrum": [{"wavelength_nm": 500.0, "weight": 1.0}]},
    )
    assert resp.status_code == 200
    spectrum = resp.json()["spectrum"]
    assert len(spectrum) == 1
    assert spectrum[0] == {"wavelength_nm": 500.0, "weight": 1.0}


def test_crop_list_and_keyword(seeded_client) -> None:
    """列表包含种子作物与新建作物，支持关键字过滤。"""
    seeded_client.post("/api/crops", json=_crop_payload("丝瓜"))
    resp = seeded_client.get("/api/crops")
    assert resp.status_code == 200
    names = {c["name"] for c in resp.json()}
    assert "丝瓜" in names
    assert "番茄" in names  # 种子数据

    resp = seeded_client.get("/api/crops", params={"keyword": "丝瓜"})
    assert len(resp.json()) == 1
    assert resp.json()[0]["name"] == "丝瓜"


def test_crop_validation(seeded_client) -> None:
    """非法光偏好与缺名 → 422。"""
    payload = _crop_payload("非法作物")
    payload["light_preference"] = "随便"
    assert seeded_client.post("/api/crops", json=payload).status_code == 422
    assert seeded_client.post("/api/crops", json={"name": ""}).status_code == 422


def test_crop_not_found(seeded_client) -> None:
    """不存在的作物 → 404。"""
    assert seeded_client.get("/api/crops/no-such").status_code == 404
