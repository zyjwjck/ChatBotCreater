"""Tests for multi-format document extraction."""
import csv

import pytest


def _write_csv(path):
    with open(path, "w", newline="", encoding="utf-8") as f:
        writer = csv.writer(f)
        writer.writerow(["品类", "描述"])
        writer.writerow(["退款", "用户申请退款流程"])


def _write_xlsx(path):
    from openpyxl import Workbook
    wb = Workbook()
    ws = wb.active
    ws.title = "手册"
    ws.append(["问题", "答案"])
    ws.append(["如何报销", "提交报销单"])
    wb.save(path)


def _write_pptx(path):
    from pptx import Presentation
    prs = Presentation()
    slide = prs.slides.add_slide(prs.slide_layouts[0])
    slide.shapes.title.text = "产品培训"
    prs.save(path)


@pytest.mark.parametrize("ext,writer,expected", [
    (".txt", lambda p: open(p, "w", encoding="utf-8").write("你好世界"), "你好世界"),
    (".md", lambda p: open(p, "w", encoding="utf-8").write("# 标题\n内容"), "标题"),
    (".html", lambda p: open(p, "w", encoding="utf-8").write("<p>网页正文</p>"), "网页正文"),
    (".csv", _write_csv, "退款"),
    (".xlsx", _write_xlsx, "如何报销"),
    (".pptx", _write_pptx, "产品培训"),
])
def test_extract_text_formats(tmp_path, ext, writer, expected):
    from src.rag.extractors import extract_text
    path = tmp_path / f"doc{ext}"
    writer(path)
    text = extract_text(str(path), ext)
    assert expected in text
    assert text.strip()


def test_unsupported_format_raises(tmp_path):
    from src.rag.extractors import extract_text
    with pytest.raises(ValueError):
        extract_text(str(tmp_path / "a.exe"), ".exe")


def test_import_pipeline_rejects_unsupported(tmp_path):
    from src.rag.import_pipeline import import_document
    path = tmp_path / "a.exe"
    path.write_bytes(b"binary")
    result = import_document("kb", str(path), doc_id=None, job_id=None)
    assert result["status"] == "error"
    assert "Unsupported" in result["error"]
