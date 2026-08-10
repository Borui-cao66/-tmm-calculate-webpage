"""设置 API 测试（M6/T6.1 密钥；M8/T8.11 默认参数与匹配权重）。"""

from __future__ import annotations


def test_api_key_unconfigured(client) -> None:
    """未配置密钥 → configured=False、mask 为空。"""
    resp = client.get("/api/config/api_key")
    assert resp.status_code == 200
    assert resp.json() == {"configured": False, "mask": ""}


def test_api_key_save_and_mask(client) -> None:
    """保存密钥 → configured=True，掩码形如 sk-***abcd，不回显明文。"""
    resp = client.put(
        "/api/config/api_key", json={"api_key": "sk-abcdefgh12345678"}
    )
    assert resp.status_code == 200
    body = resp.json()
    assert body["configured"] is True
    assert body["mask"] == "sk-***5678"
    assert "abcdefgh12345678" not in str(body)


def test_api_key_update_changes_mask(client) -> None:
    """更新密钥 → 掩码随之变化（T6.1 验收）。"""
    client.put("/api/config/api_key", json={"api_key": "sk-11111111aaaa0000"})
    first = client.get("/api/config/api_key").json()["mask"]
    client.put("/api/config/api_key", json={"api_key": "sk-22222222bbbb9999"})
    second = client.get("/api/config/api_key").json()["mask"]
    assert first == "sk-***0000"
    assert second == "sk-***9999"
    assert first != second


def test_api_key_validation(client) -> None:
    """空密钥 → 422。"""
    assert client.put("/api/config/api_key", json={"api_key": ""}).status_code == 422
    assert client.put("/api/config/api_key", json={}).status_code == 422


def test_defaults_initial(client) -> None:
    """未配置时默认计算参数 = 代码默认值。"""
    resp = client.get("/api/config/defaults")
    assert resp.status_code == 200
    body = resp.json()
    assert body["wavelength_min_nm"] == 300.0
    assert body["wavelength_max_nm"] == 25000.0
    assert body["sample_points"] == 300
    assert body["grid_type"] == "linear"
    assert body["angle_incidence_deg"] == 0.0
    assert body["lw_band_min_nm"] == 8000.0
    assert body["lw_band_max_nm"] == 14000.0
    assert body["blackbody_temp_k"] == 300.0
    assert body["energy_tol"] == 0.005
    assert body["n_out"] == 1.0


def test_defaults_save_partial_and_readback(client) -> None:
    """保存部分字段 → 仅覆盖提供的字段，其余保持默认，回读一致。"""
    resp = client.put(
        "/api/config/defaults",
        json={"sample_points": 500, "grid_type": "log"},
    )
    assert resp.status_code == 200
    body = resp.json()
    assert body["sample_points"] == 500
    assert body["grid_type"] == "log"
    assert body["wavelength_min_nm"] == 300.0  # 未覆盖字段保留默认

    again = client.get("/api/config/defaults").json()
    assert again == body


def test_defaults_save_lw_band_partial(client) -> None:
    """仅保存长波段上限 → 下限保持原值。"""
    resp = client.put(
        "/api/config/defaults",
        json={"lw_band_max_nm": 13000.0},
    )
    assert resp.status_code == 200
    body = resp.json()
    assert body["lw_band_min_nm"] == 8000.0
    assert body["lw_band_max_nm"] == 13000.0


def test_defaults_invalid_wavelength(client) -> None:
    """波长 min >= max → 422（字段级与合并后均校验失败）。"""
    assert (
        client.put(
            "/api/config/defaults",
            json={"wavelength_min_nm": 900, "wavelength_max_nm": 800},
        ).status_code
        == 422
    )
    # 仅改 max 使合并后 min >= max → 422
    resp = client.put("/api/config/defaults", json={"wavelength_max_nm": 100.0})
    assert resp.status_code == 422


def test_match_weights_default(client) -> None:
    """未配置时匹配权重 = 0.5 / 0.5。"""
    resp = client.get("/api/config/match_weights")
    assert resp.status_code == 200
    assert resp.json() == {"spectral": 0.5, "env": 0.5}


def test_match_weights_save_and_readback(client) -> None:
    """保存权重 → 回读一致；和不为 1 → 422。"""
    resp = client.put("/api/config/match_weights", json={"spectral": 0.6, "env": 0.4})
    assert resp.status_code == 200
    assert resp.json() == {"spectral": 0.6, "env": 0.4}
    assert client.get("/api/config/match_weights").json() == {
        "spectral": 0.6,
        "env": 0.4,
    }

    bad = client.put("/api/config/match_weights", json={"spectral": 0.7, "env": 0.4})
    assert bad.status_code == 422
