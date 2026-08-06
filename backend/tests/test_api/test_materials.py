"""材料库 API 接口测试。"""

from __future__ import annotations

from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from fastapi.testclient import TestClient


def _payload(name: str = "API膜") -> dict[str, object]:
    return {
        "name": name,
        "category": "膜材",
        "density": 950.0,
        "thermal_conductivity": 0.35,
        "specific_heat": 2200.0,
        "source": "API 测试来源",
        "optical": [
            {"wavelength_nm": 400.0, "n": 1.51, "k": 0.0001},
            {"wavelength_nm": 800.0, "n": 1.5, "k": 0.001},
        ],
    }


def test_list_empty(client: TestClient) -> None:
    resp = client.get("/api/materials")
    assert resp.status_code == 200
    assert resp.json() == []


def test_create_and_get(client: TestClient) -> None:
    created = client.post("/api/materials", json=_payload())
    assert created.status_code == 201
    body = created.json()
    assert body["name"] == "API膜"
    assert len(body["optical"]) == 2
    assert body["builtin"] is False

    detail = client.get(f"/api/materials/{body['id']}")
    assert detail.status_code == 200
    assert detail.json()["source"] == "API 测试来源"


def test_create_invalid_input_422(client: TestClient) -> None:
    resp = client.post(
        "/api/materials",
        json={"name": "", "optical": [{"wavelength_nm": -1, "n": 0, "k": -0.1}]},
    )
    assert resp.status_code == 422
    body = resp.json()
    assert body["code"] == "VALIDATION_ERROR"
    assert body["message"] == "输入参数校验失败"


def test_get_missing_404(client: TestClient) -> None:
    resp = client.get("/api/materials/no-such-id")
    assert resp.status_code == 404
    assert resp.json()["code"] == "MATERIAL_NOT_FOUND"


def test_update_material(client: TestClient) -> None:
    created = client.post("/api/materials", json=_payload()).json()
    resp = client.put(
        f"/api/materials/{created['id']}", json={"name": "改名膜", "density": 1200.0}
    )
    assert resp.status_code == 200
    body = resp.json()
    assert body["name"] == "改名膜"
    assert body["density"] == 1200.0
    assert len(body["optical"]) == 2  # 未改光学，保持不变


def test_delete_custom_material(client: TestClient) -> None:
    created = client.post("/api/materials", json=_payload()).json()
    resp = client.delete(f"/api/materials/{created['id']}")
    assert resp.status_code == 204


def test_delete_builtin_409(seeded_client: TestClient) -> None:
    materials = seeded_client.get("/api/materials").json()
    builtin = next(m for m in materials if m["builtin"])
    resp = seeded_client.delete(f"/api/materials/{builtin['id']}")
    assert resp.status_code == 409
    assert "内置材料" in resp.json()["message"]


def test_import_template(client: TestClient) -> None:
    resp = client.get("/api/materials/import/template")
    assert resp.status_code == 200
    assert resp.headers["content-type"].startswith("text/csv")
    assert "wavelength_nm" in resp.text


def test_import_csv_api(client: TestClient) -> None:
    resp = client.post(
        "/api/materials/import",
        json={
            "name": "CSV膜",
            "csv": "wavelength_nm,n,k\n400,1.5,0.001\nbad,1.5,0.001\n550,1.6,0.002\n",
        },
    )
    assert resp.status_code == 200
    body = resp.json()
    assert body["imported"] == 2
    assert body["failed"] == 1
    assert body["failures"][0]["line"] == 3


def test_import_csv_all_bad_raises(client: TestClient) -> None:
    resp = client.post(
        "/api/materials/import",
        json={"name": "坏膜", "csv": "wavelength_nm,n,k\nbad,1.5,0.001\n"},
    )
    assert resp.status_code == 422


def test_search_keyword(client: TestClient) -> None:
    client.post("/api/materials", json=_payload("PE 专用膜"))
    client.post("/api/materials", json=_payload("PVC 膜"))
    resp = client.get("/api/materials", params={"keyword": "PE"})
    names = [m["name"] for m in resp.json()]
    assert names == ["PE 专用膜"]
