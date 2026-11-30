from anwkalan_engine.pedagogy.lesson_models import MODELES
from anwkalan_engine.pedagogy.progression import supports_primary_points
from types import SimpleNamespace

def test_original_skeletons():
    assert set(MODELES) == {"histoire", "recitation", "lecture"}
    assert [step[0] for step in MODELES["recitation"]["etapes"]] == ["Écouter", "Répéter", "Dire seul"]
    assert [step[0] for step in MODELES["lecture"]["etapes"]] == ["Écouter", "Lire", "Écrire"]
    assert [step[0] for step in MODELES["histoire"]["etapes"]] == ["Pages illustrées", "Comprendre"]

def test_primary_points_boundary():
    assert supports_primary_points(SimpleNamespace(level_id=1, level=SimpleNamespace(code="1ere")))
    assert not supports_primary_points(SimpleNamespace(level_id=2, level=SimpleNamespace(code="7eme")))
    assert not supports_primary_points(None)
