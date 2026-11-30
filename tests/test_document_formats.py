"""Real, synthetic files; no customer data or fixture binaries."""
import pytest
from document_engine import Pipeline
from document_engine.core.registry import get_extractor

def test_markdown(tmp_path):
    pytest.importorskip("markdown_it")
    p = tmp_path / "lesson.md"
    p.write_text("# Chapitre 1 : Variables\nLes variables stockent des données.\n", encoding="utf-8")
    result = Pipeline().import_document(p)
    assert result.success
    assert "variables" in result.document.text.lower()

def test_html(tmp_path):
    pytest.importorskip("lxml")
    p = tmp_path / "lesson.html"
    p.write_text("<html><head><title>Leçon</title></head><body><p>Bonjour</p></body></html>", encoding="utf-8")
    result = Pipeline().import_document(p)
    assert result.success
    assert result.document.title == "Leçon"
    assert "Bonjour" in result.document.text

def test_docx(tmp_path):
    docx = pytest.importorskip("docx")
    p = tmp_path / "lesson.docx"
    d = docx.Document()
    d.add_paragraph("Addition de deux nombres")
    table = d.add_table(rows=2, cols=2)
    table.cell(0, 0).text = "Nombre"
    table.cell(1, 0).text = "2"
    d.save(p)
    result = Pipeline().import_document(p)
    assert result.success
    assert "Addition" in result.document.text
    assert len(result.document.tables) == 1

def test_pptx(tmp_path):
    pptx = pytest.importorskip("pptx")
    p = tmp_path / "lesson.pptx"
    presentation = pptx.Presentation()
    slide = presentation.slides.add_slide(presentation.slide_layouts[0])
    slide.shapes.title.text = "Leçon de mathématiques"
    presentation.save(p)
    result = Pipeline().import_document(p)
    assert result.success
    assert "mathématiques" in result.document.text
    assert result.document.raw_metadata["slide_count"] == 1

def test_pdf_page_provenance(tmp_path):
    fitz = pytest.importorskip("fitz")
    pytest.importorskip("pdfplumber")
    p = tmp_path / "lesson.pdf"
    with fitz.open() as doc:
        doc.new_page().insert_text((72, 72), "First page")
        doc.new_page().insert_text((72, 72), "Second page")
        doc.save(p)
    result = Pipeline().import_document(p)
    assert result.success
    assert result.document.statistics.page_count == 2
    assert result.document.raw_metadata["pages"][0]["page"] == 1
    assert "Second page" in result.document.raw_metadata["pages"][1]["text"]

def test_scanned_pdf_does_not_invent_text(tmp_path):
    fitz = pytest.importorskip("fitz")
    pytest.importorskip("pdfplumber")
    p = tmp_path / "scan.pdf"
    with fitz.open() as doc:
        doc.new_page()
        doc.save(p)
    result = Pipeline().import_document(p)
    assert not result.success
    assert result.document.statistics.ocr_required

def test_epub_explicitly_unimplemented(tmp_path):
    p = tmp_path / "lesson.epub"
    p.write_bytes(b"synthetic")
    result = Pipeline().import_document(p)
    assert not result.success
    assert result.document.errors
