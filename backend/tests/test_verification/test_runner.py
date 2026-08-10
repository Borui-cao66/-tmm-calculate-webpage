"""V0 端到端冒烟测试（v0-runner.md V0.4）。

覆盖：最小算例全链路、CLI 退出码、基准缺失跳过、降级算例记录、
数据库算例、模板导出。
"""

from __future__ import annotations

from typing import TYPE_CHECKING

from app.verification import cli
from app.verification.runner import RunSummary, run

if TYPE_CHECKING:
    from pathlib import Path

    from sqlalchemy.orm import Session


def _seed(db: Session) -> None:
    from app.services.seed_service import seed_default_data

    seed_default_data(db)


def test_run_c2_end_to_end(db_session: Session, tmp_path: Path) -> None:
    """最小算例（C2 单层透明膜，轨 A 解析基准）全链路：PASS + HTML 报告落盘。"""
    summary = run(
        db_session,
        case_ids=("C2",),
        output_dir=tmp_path,
        render_pdf=False,
        generate_charts=False,
    )
    assert summary.overall_pass is True
    assert summary.evaluated == 1
    assert summary.failed == 0
    assert len(summary.reports) == 1
    assert summary.reports[0].suffix == ".html"
    html = summary.reports[0].read_text(encoding="utf-8")
    assert "轨 A 解析对比" in html
    assert "✅ 达标" in html


def test_run_c2_with_charts(db_session: Session, tmp_path: Path) -> None:
    """开启图表：报告中内嵌 base64 图片。"""
    summary = run(
        db_session,
        case_ids=("C2",),
        output_dir=tmp_path,
        render_pdf=False,
        generate_charts=True,
    )
    assert summary.overall_pass is True
    html = summary.reports[0].read_text(encoding="utf-8")
    assert "data:image/png;base64," in html


def test_cli_run_exit_code_zero(
    db_session: Session, tmp_path: Path, monkeypatch: object
) -> None:
    """CLI run（C2）退出码为 0（全部通过）。"""
    monkeypatch.setattr(cli, "_db_session", lambda: db_session)  # type: ignore[attr-defined]
    code = cli.main(
        ["run", "--cases", "C2", "--out", str(tmp_path), "--no-pdf", "--no-charts"]
    )
    assert code == 0


def test_cli_run_missing_case_skips_not_crash(db_session: Session, tmp_path: Path) -> None:
    """指定不存在的算例 → 跳过并给出原因，不崩溃。"""
    summary = run(
        db_session,
        case_ids=("C9",),
        output_dir=tmp_path,
        render_pdf=False,
        generate_charts=False,
    )
    assert summary.total == 0
    assert any("未找到算例 C9" in s for s in summary.skipped)


def test_run_c4_missing_openfilters_does_not_break(db_session: Session) -> None:
    """C4：OpenFilters 基准数据缺失 → 该基准标注不可用，tmm_lib 仍评估。"""
    _seed(db_session)
    summary = run(
        db_session,
        case_ids=("C4",),
        render_pdf=False,
        generate_charts=False,
    )
    assert summary.evaluated == 1
    assert any("openfilters" in note for note in summary.notes)
    assert len(summary.reports) == 1  # HTML 默认生成


def test_run_c7_degrade_recorded(db_session: Session) -> None:
    """C7 强吸收厚层：期望触发降级链，报告中记录降级说明。"""
    summary = run(
        db_session,
        case_ids=("C7",),
        render_pdf=False,
        generate_charts=False,
    )
    assert summary.evaluated == 1
    html = summary.reports[0].read_text(encoding="utf-8")
    assert "降级链验证" in html


def test_run_db_only_with_seed(db_session: Session, tmp_path: Path) -> None:
    """数据库组合算例（种子数据 PE/EVA）可运行。"""
    _seed(db_session)
    summary = run(
        db_session,
        db_only=True,
        output_dir=tmp_path,
        render_pdf=False,
        generate_charts=False,
    )
    assert summary.total > 0
    assert summary.evaluated > 0


def test_cli_run_exit_code_one_on_fail(
    db_session: Session, tmp_path: Path, monkeypatch: object
) -> None:
    """存在 FAIL 时 CLI 退出码为 1。"""
    monkeypatch.setattr(cli, "_db_session", lambda: db_session)  # type: ignore[attr-defined]

    def _fake_run(*_args: object, **_kwargs: object) -> RunSummary:
        return RunSummary(
            overall_pass=False, total=1, evaluated=1, passed=0, failed=1
        )

    monkeypatch.setattr("app.verification.runner.run", _fake_run)  # type: ignore[attr-defined]
    code = cli.main(
        ["run", "--cases", "C2", "--out", str(tmp_path), "--no-pdf", "--no-charts"]
    )
    assert code == 1


def test_cli_list_cases(capsys: object) -> None:
    """list-cases 打印 C1~C7。"""
    code = cli.main(["list-cases"])
    out = capsys.readouterr().out  # type: ignore[attr-defined]
    assert code == 0
    assert "C1" in out
    assert "C7" in out


def test_cli_export_reference_writes_csv(tmp_path: Path) -> None:
    """export-reference 导出 C4 的 OpenFilters 输入模板。"""
    code = cli.main(["export-reference", "--out", str(tmp_path), "--case", "C4"])
    assert code == 0
    files = list(tmp_path.glob("*.csv"))
    assert len(files) == 1
    assert files[0].read_text(encoding="utf-8").startswith("wavelength_nm,R,T,A")
