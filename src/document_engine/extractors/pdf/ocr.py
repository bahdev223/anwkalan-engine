"""OCR optionnel des PDF scannés via le moteur Tesseract de PyMuPDF."""

from __future__ import annotations

from dataclasses import dataclass

import fitz


@dataclass(frozen=True)
class OCRResult:
    pages: list[dict]
    language: str
    engine: str = "tesseract-pymupdf"
    dpi: int = 300

    @property
    def text(self) -> str:
        return "\n".join(page["text"] for page in self.pages)


def extract_pdf_ocr(file_path: str, language: str = "fra+eng", dpi: int = 300) -> OCRResult:
    pages: list[dict] = []
    with fitz.open(file_path) as pdf:
        for number, page in enumerate(pdf, start=1):
            text_page = page.get_textpage_ocr(language=language, dpi=dpi, full=True)
            pages.append({"page": number, "text": page.get_text("text", textpage=text_page)})
    return OCRResult(pages=pages, language=language, dpi=dpi)
