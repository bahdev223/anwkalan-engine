import json
from pathlib import Path
import pytest

ROOT = Path(__file__).resolve().parents[1] / "specifications/pedagogy/learning-cycle-v1"

@pytest.mark.parametrize("name", ["primary-quantity", "secondary-equation", "functional-change"])
def test_original_design_is_draft(name):
    data = json.loads((ROOT / (name + ".json")).read_text(encoding="utf-8"))
    assert data["id"] == name
    assert data["schema"] == "anw-learning-cycle-design/1"
    assert data["status"] == "draft"
    assert data["auto_publish"] is False
    assert data["official_curriculum"] is False
    assert data["retention_days"] == [7, 30]
    assert set(data["required_reviews"]) == {"alignment", "answer_keys", "language", "accessibility"}
    assert data["objective"]["success_criterion"]
    assert data["mission"]
    assert data["diagnostic_design"]
    assert data["language_bridge"]["status"] == "needs_local_authoring"
