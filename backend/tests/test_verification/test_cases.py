"""V1 算例库测试（内置算例 + 数据库组合）。"""

from __future__ import annotations

from typing import TYPE_CHECKING

from app.services.seed_service import seed_default_data
from app.verification.cases.builtin import builtin_cases
from app.verification.cases.loader import build_db_cases, load_builtin_cases
from app.verification.common import (
    TRACK_ANALYTIC,
    TRACK_OPENFILTERS,
    TRACK_TMM_LIB,
)

if TYPE_CHECKING:
    from sqlalchemy.orm import Session


def test_builtin_case_count_and_unique_ids() -> None:
    """内置算例 7 个，id 唯一。"""
    cases = builtin_cases()
    assert len(cases) == 7
    ids = [c.case_id for c in cases]
    assert len(ids) == len(set(ids))


def test_builtin_layers_positive_thickness() -> None:
    """各层厚度为正。"""
    for case in builtin_cases():
        for layer in case.layers:
            assert layer.thickness_nm > 0


def test_builtin_tracks_design() -> None:
    """tracks 与算例设计一致。"""
    by_id = {c.case_id: c for c in builtin_cases()}
    assert by_id["C1"].tracks == frozenset({TRACK_ANALYTIC})
    assert by_id["C2"].tracks == frozenset({TRACK_ANALYTIC})
    assert by_id["C3"].tracks == frozenset({TRACK_ANALYTIC})
    assert by_id["C4"].tracks == frozenset({TRACK_TMM_LIB, TRACK_OPENFILTERS})
    assert by_id["C5"].tracks == frozenset({TRACK_TMM_LIB, TRACK_OPENFILTERS})
    assert TRACK_ANALYTIC in by_id["C6"].tracks
    assert by_id["C7"].tracks == frozenset()


def test_c7_expect_degrade() -> None:
    """C7 期望触发降级链。"""
    by_id = {c.case_id: c for c in builtin_cases()}
    assert by_id["C7"].expect_degrade is True
    for cid in ("C1", "C2", "C3", "C4", "C5", "C6"):
        assert by_id[cid].expect_degrade is False


def test_builtin_layers_constant_or_material() -> None:
    """每层要么常数折射率要么材料名，二选一。"""
    for case in builtin_cases():
        for layer in case.layers:
            assert (layer.n is None) != (layer.material_name is None)


def test_load_builtin_cases_with_seeded_db(db_session: Session) -> None:
    """种子库中加载：PE/EVA 存在 → C4/C5 可用，无跳过。"""
    seed_default_data(db_session)
    cases, skipped = load_builtin_cases(db_session)
    ids = {c.case_id for c in cases}
    assert {"C1", "C2", "C3", "C7"} <= ids
    assert "C4" in ids and "C5" in ids
    assert skipped == []


def test_load_builtin_cases_empty_db(db_session: Session) -> None:
    """空库：C4/C5 因材料缺失跳过，其余算例保留。"""
    cases, skipped = load_builtin_cases(db_session)
    ids = {c.case_id for c in cases}
    assert {"C1", "C2", "C3", "C7"} <= ids
    assert "C4" not in ids and "C5" not in ids
    assert len(skipped) >= 2  # C4、C5 各一条


def test_build_db_cases_empty_db(db_session: Session) -> None:
    """空数据库返回空列表。"""
    assert build_db_cases(db_session) == []


def test_build_db_cases_with_seeded_db(db_session: Session) -> None:
    """种子库生成组合算例：总数受 max_combinations 限制，材料存在。"""
    seed_default_data(db_session)
    cases = build_db_cases(db_session, max_combinations=8)
    assert 0 < len(cases) <= 8
    for case in cases:
        assert case.case_id.startswith("DB-")
        for layer in case.layers:
            assert layer.material_name is not None
            assert layer.thickness_nm > 0
        assert case.tracks == frozenset({TRACK_TMM_LIB, TRACK_OPENFILTERS})
