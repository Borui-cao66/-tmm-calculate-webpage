"""AI 分析 API 测试（M6/T6.3~T6.6）：一键分析、追问对话、记录关联、错误映射。

所有测试通过 monkeypatch 注入 mock 调用层（不真实请求 DeepSeek）。
"""

from __future__ import annotations

import pytest

from app.services import ai_service


def _material_id(seeded_client) -> str:
    return seeded_client.get("/api/materials").json()[0]["id"]


def _record_payload(mid: str, name: str = "AI 分析方案") -> dict:
    return {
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
    }


def _fake_chat(result: str = "模拟分析文本"):
    """构造可注入的 mock 调用层，记录收到的 messages。"""
    captured: dict = {}

    def fake(messages, *, api_key, client=None, api_base=None, model=None, timeout=None):
        captured["messages"] = messages
        captured["api_key"] = api_key
        return result

    return fake, captured


@pytest.fixture
def mock_chat(monkeypatch):
    fake, captured = _fake_chat()
    monkeypatch.setattr(ai_service, "chat_completion", fake)
    return captured


def _save_api_key(client) -> None:
    resp = client.put(
        "/api/config/api_key", json={"api_key": "sk-test-mock-1234567890"}
    )
    assert resp.status_code == 200


# ---- T6.3 一键分析 ----


def test_analyze_without_key(seeded_client, mock_chat) -> None:
    """未配置密钥 → AI_KEY_MISSING（400）。"""
    resp = seeded_client.post("/api/ai/analyze", json={"data": {"thermal": {}}})
    assert resp.status_code == 400
    assert resp.json()["code"] == "AI_KEY_MISSING"


def test_analyze_with_data(seeded_client, mock_chat) -> None:
    """配置密钥后 data 模式 → 200，含免责声明（T6.3 验收）。"""
    _save_api_key(seeded_client)
    mid = _material_id(seeded_client)
    payload = {
        "data": _record_payload(mid),
        "match_results": [
            {
                "crop_id": "c1",
                "name": "番茄",
                "spectral_score": 80.0,
                "env_score": 70.0,
                "total_score": 75.0,
                "evaluated": ["光谱", "温度", "湿度"],
            }
        ],
    }
    resp = seeded_client.post("/api/ai/analyze", json=payload)
    assert resp.status_code == 200
    body = resp.json()
    assert "AI 分析由大模型生成" in body["analysis"]
    # 摘要中应包含匹配排名（mock 收到 user 消息）
    user_content = mock_chat["messages"][-1]["content"]
    assert "番茄" in user_content
    assert "匹配" in user_content


def test_analyze_english(seeded_client, mock_chat) -> None:
    """英文 → 免责声明为英文。"""
    _save_api_key(seeded_client)
    mid = _material_id(seeded_client)
    resp = seeded_client.post(
        "/api/ai/analyze",
        json={"data": _record_payload(mid), "language": "en"},
    )
    assert resp.status_code == 200
    assert "for reference only" in resp.json()["analysis"]


def test_analyze_with_record_id(seeded_client, mock_chat) -> None:
    """record_id 模式 → 结果写回记录 ai_analysis（T6.5 验收）。"""
    _save_api_key(seeded_client)
    mid = _material_id(seeded_client)
    record = seeded_client.post("/api/records", json=_record_payload(mid)).json()
    resp = seeded_client.post(
        "/api/ai/analyze", json={"record_id": record["id"]}
    )
    assert resp.status_code == 200
    detail = seeded_client.get(f"/api/records/{record['id']}").json()
    entries = detail["ai_analysis"]
    assert len(entries) == 1
    assert entries[0]["type"] == "analyze"
    assert "免责声明" in entries[0]["answer"] or "AI 分析" in entries[0]["answer"]
    # 摘要中注入记录层结构（材料名）
    user_content = mock_chat["messages"][-1]["content"]
    assert "AI 分析方案" in user_content


def test_analyze_validation(seeded_client, mock_chat) -> None:
    """record_id 与 data 均缺失 → 422。"""
    resp = seeded_client.post("/api/ai/analyze", json={"language": "zh"})
    assert resp.status_code == 422


def test_analyze_record_not_found(seeded_client, mock_chat) -> None:
    """不存在的记录 → 404。"""
    _save_api_key(seeded_client)
    resp = seeded_client.post("/api/ai/analyze", json={"record_id": "no-such"})
    assert resp.status_code == 404


# ---- T6.4 追问对话 ----


def test_chat_context_injection(seeded_client, mock_chat) -> None:
    """系统上下文固定注入摘要；历史消息与问题正确拼接（T6.4 验收）。"""
    _save_api_key(seeded_client)
    mid = _material_id(seeded_client)
    record = seeded_client.post("/api/records", json=_record_payload(mid)).json()
    resp = seeded_client.post(
        "/api/ai/chat",
        json={
            "record_id": record["id"],
            "history": [
                {"role": "user", "content": "这个方案保温怎么样？"},
                {"role": "assistant", "content": "发射率 0.85，保温一般。"},
            ],
            "question": "那透光率呢？",
        },
    )
    assert resp.status_code == 200
    assert "for reference only" not in resp.json()["answer"]
    assert "AI 分析由大模型生成" in resp.json()["answer"]
    messages = mock_chat["messages"]
    assert messages[0]["role"] == "system"
    assert "计算结果摘要" in messages[0]["content"]
    assert messages[1]["content"] == "这个方案保温怎么样？"
    assert messages[2]["content"] == "发射率 0.85，保温一般。"
    assert messages[-1]["content"] == "那透光率呢？"


def test_chat_appends_record(seeded_client, mock_chat) -> None:
    """追问结果追加到记录 ai_analysis（type=chat，含 question）。"""
    _save_api_key(seeded_client)
    mid = _material_id(seeded_client)
    record = seeded_client.post("/api/records", json=_record_payload(mid)).json()
    seeded_client.post(
        "/api/ai/chat",
        json={"record_id": record["id"], "question": "能提高透光率吗？"},
    )
    detail = seeded_client.get(f"/api/records/{record['id']}").json()
    entries = detail["ai_analysis"]
    assert len(entries) == 1
    assert entries[0]["type"] == "chat"
    assert entries[0]["question"] == "能提高透光率吗？"


def test_chat_validation(seeded_client, mock_chat) -> None:
    """question 缺失/为空 → 422。"""
    _save_api_key(seeded_client)
    resp = seeded_client.post("/api/ai/chat", json={"data": {"thermal": {}}})
    assert resp.status_code == 422


def test_ai_failure_isolated(seeded_client, monkeypatch) -> None:
    """AI 调用失败（网络错误）不影响其他模块：返回 502，计算接口仍正常。"""
    from app.errors import AI_NETWORK, AppError

    def boom(*args, **kwargs):
        raise AppError(AI_NETWORK, "网络错误")

    monkeypatch.setattr(ai_service, "chat_completion", boom)
    _save_api_key(seeded_client)
    mid = _material_id(seeded_client)
    resp = seeded_client.post(
        "/api/ai/analyze", json={"data": _record_payload(mid)}
    )
    assert resp.status_code == 502
    assert resp.json()["code"] == "AI_NETWORK"
    # 计算接口不受影响
    calc = seeded_client.post(
        "/api/calculation",
        json={"layers": [{"material_id": mid, "thickness": 100.0, "unit": "μm"}]},
    )
    assert calc.status_code == 200
