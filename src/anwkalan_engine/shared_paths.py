"""Resolve bundled, versioned data without Django or external directories."""
from pathlib import Path

SHARED_ROOT = Path(__file__).resolve().parent / "data"

def shared_path(*parts: str) -> Path:
    return SHARED_ROOT.joinpath(*parts)
