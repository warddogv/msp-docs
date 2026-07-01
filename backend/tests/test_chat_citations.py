"""Test del mapeo de índices citados a fuentes."""
from app.services import chat


def test_cited_indices_filters_range():
    assert chat._cited_indices("Según [1] y [3].", 5) == {1, 3}
    # Índices fuera de rango se descartan.
    assert chat._cited_indices("Ver [9] y [2].", 3) == {2}
    # Sin citas => conjunto vacío.
    assert chat._cited_indices("Sin citas aquí.", 4) == set()
