"""Règles 2, 4 et 6 vérifiées sur le code et le schéma."""

import re
from pathlib import Path

from sqlalchemy import text

ROOT = Path(__file__).parent.parent
APP_FILES = list((ROOT / "app").rglob("*.py"))
SQL_FILES = list((ROOT / "supabase").rglob("*.sql"))


def test_no_http_client_in_app():
    """Règle 2 / 4 : la V1 n'appelle aucune source externe."""
    forbidden = re.compile(r"^\s*(import|from)\s+(httpx|requests|aiohttp|urllib3|urllib\.request|http\.client)\b", re.M)
    offenders = [str(p) for p in APP_FILES if forbidden.search(p.read_text())]
    assert offenders == []


def test_no_fff_reference():
    """Règle 4 : aucun appel à l'API FFF sans accord écrit."""
    pattern = re.compile(r"fff\.fr|api[._-]?fff|fff[._-]?api", re.I)
    offenders = [str(p) for p in APP_FILES + SQL_FILES if pattern.search(p.read_text())]
    assert offenders == []


NOMINATIVE = re.compile(
    r"player|joueur|licen[cs]|first_?name|last_?name|prenom|nom_|surname|birth|naissance|scorer|buteur|phone|telephone",
    re.I,
)


def test_no_player_personal_data_in_schema(db):
    """Règle 6 : aucune donnée nominative de joueur dans la V1."""
    rows = db.execute(
        text("select table_name, column_name from information_schema.columns where table_schema = 'public'")
    ).all()
    offenders = [f"{t}.{c}" for t, c in rows if NOMINATIVE.search(t) or NOMINATIVE.search(c)]
    assert offenders == []
