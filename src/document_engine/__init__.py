"""Portable document pipeline with optional format adapters."""
from importlib.util import find_spec
from .core.pipeline import Pipeline
from .models import Document
from .core.result import PipelineResult, StepResult

# Importing the core does not require any third-party parser or AI model.
if find_spec("fitz") is not None and find_spec("pdfplumber") is not None:
    from .extractors.pdf import PyMuPDFExtractor
if find_spec("docx") is not None:
    from .extractors.word import DocxExtractor
if find_spec("pptx") is not None:
    from .extractors.ppt import PptxExtractor
if find_spec("lxml") is not None:
    from .extractors.html import HTMLExtractor
if find_spec("markdown_it") is not None:
    from .extractors.markdown import MarkdownExtractor

# Retained historical placeholder; EPUB is not an implemented format.
from .extractors.epub import EpubExtractor
from . import exporters

__all__ = ["Pipeline", "Document", "PipelineResult", "StepResult"]
