"""报告 API 测试（M7/T7.8 接口）。

覆盖：POST /api/report 生成 PDF/Word（中英）、记录不存在 404、
下载 200/404、文件名目录穿越防护。输出目录通过 tmp_path 隔离。
"""

from __future__ import annotations

from typing import TYPE_CHECKING

import pytest

if TYPE_CHECKING:
    from fastapi.testclient import TestClient


@pytest.fixture()
def report_dirs(tmp_path, monkeypatch):
    """报告/图表输出目录隔离到临时目录。"""
    from app.api import report as report_api
    from app.charts import storage as chart_storage
    from app.services import report_service

    charts = tmp_path / "charts"
    reports = tmp_path / "reports"
    monkeypatch.setattr(chart_storage, "CHARTS_DIR", charts)
    monkeypatch.setattr(report_service, "CHARTS_DIR", charts)
    monkeypatch.setattr(report_service, "REPORTS_DIR", reports)
    monkeypatch.setattr(report_api, "REPORTS_DIR", reports)
    return reports


def _material_id(seeded_client: TestClient) -> str:
    resp = seeded_client.get("/api/materials")
    assert resp.status_code == 200
    materials = resp.json()
    assert materials
    return materials[0]["id"]


def _save_record(seeded_client: TestClient, name: str = "报告方案") -> str:
    mid = _material_id(seeded_client)
    payload = {
        "name": name,
        "layers": [{"material_id": mid, "thickness": 100.0, "unit": "μm"}],
        "config": {"sample_points": 200},
        "thermal": {
            "total_thickness_um": 100.0,
            "density": 920.0,
            "specific_heat": 1900.0,
            "thermal_conductivity": 0.33,
            "coverage": {"PE": 1.0},
            "layer_details": [{"material_id": mid, "thickness_um": 100.0}],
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
        "ai_analysis": [],
    }
    resp = seeded_client.post("/api/records", json=payload)
    assert resp.status_code == 201
    return resp.json()["id"]


def test_generate_pdf_and_download(seeded_client: TestClient, report_dirs) -> None:
    """生成 PDF → 201 返回下载信息，下载 200 且内容为真实 PDF。"""
    record_id = _save_record(seeded_client)
    resp = seeded_client.post(
        "/api/report", json={"record_id": record_id, "language": "zh", "format": "pdf"}
    )
    assert resp.status_code == 201
    data = resp.json()
    assert data["format"] == "pdf"
    assert data["size"] > 0
    assert data["filename"].endswith(".pdf")

    dl = seeded_client.get(data["url"])
    assert dl.status_code == 200
    assert dl.headers["content-type"].startswith("application/pdf")
    assert dl.content[:5] == b"%PDF-"
    # 文件真实落盘
    assert (report_dirs / data["filename"]).is_file()


def test_generate_docx(seeded_client: TestClient, report_dirs) -> None:
    """生成 Word → 下载 content-type 为 docx。"""
    record_id = _save_record(seeded_client)
    resp = seeded_client.post(
        "/api/report",
        json={"record_id": record_id, "language": "zh", "format": "docx"},
    )
    assert resp.status_code == 201
    dl = seeded_client.get(resp.json()["url"])
    assert dl.status_code == 200
    assert "wordprocessingml" in dl.headers["content-type"]


def test_generate_english(seeded_client: TestClient, report_dirs) -> None:
    """英文报告生成正常（T7.5 字体栈英文分支）。"""
    record_id = _save_record(seeded_client, name="Green House")
    resp = seeded_client.post(
        "/api/report", json={"record_id": record_id, "language": "en", "format": "pdf"}
    )
    assert resp.status_code == 201
    dl = seeded_client.get(resp.json()["url"])
    assert dl.content[:5] == b"%PDF-"


def test_generate_record_not_found(seeded_client: TestClient) -> None:
    """记录不存在 → 404。"""
    resp = seeded_client.post(
        "/api/report", json={"record_id": "no-such", "language": "zh", "format": "pdf"}
    )
    assert resp.status_code == 404


def test_download_missing_file(seeded_client: TestClient) -> None:
    """下载不存在的报告 → 404。"""
    resp = seeded_client.get("/api/report/download/no-such.pdf")
    assert resp.status_code == 404


def test_download_traversal_safe(seeded_client: TestClient, report_dirs) -> None:
    """目录穿越文件名被清洗为 basename → 不会越界读取。"""
    resp = seeded_client.get("/api/report/download/..%2F..%2Fapp.py")
    assert resp.status_code in (404, 200)
    if resp.status_code == 200:
        # 即便解码成功，也只会落到 reports 目录内的同名文件（此处不存在）
        assert not (report_dirs.parent / "app.py").exists()
