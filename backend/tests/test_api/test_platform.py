"""平台库注册与 WeasyPrint 可导入性测试。"""

from __future__ import annotations

from app.config import _find_gtk_bin, register_platform_libraries


def test_register_platform_libraries_no_error() -> None:
    """重复调用注册不抛异常。"""
    register_platform_libraries()
    register_platform_libraries()


def test_find_gtk_bin_result_exists() -> None:
    """探测结果要么为 None，要么指向含 libgobject DLL 的目录。"""
    result = _find_gtk_bin()
    if result is not None:
        assert (result / "libgobject-2.0-0.dll").exists()


def test_weasyprint_importable() -> None:
    """GTK 注册后 WeasyPrint 可正常导入。"""
    import weasyprint  # type: ignore[import-untyped]

    assert callable(weasyprint.HTML)
