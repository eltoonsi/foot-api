"""Règle 1 : cloisonnement par club_id, vérifié automatiquement."""

import uuid
from datetime import datetime, timezone

from sqlalchemy import text

from app.models import Match
from tests.conftest import TABLES, token_for

GLOBAL_TABLES = {"clubs", "users"}  # tables qui ne sont pas des données d'un club


def test_every_club_table_has_non_null_club_id(db):
    rows = db.execute(
        text(
            "select table_name from information_schema.columns "
            "where table_schema = 'public' and column_name = 'club_id' and is_nullable = 'NO'"
        )
    ).scalars()
    with_club_id = set(rows)
    assert set(TABLES) - GLOBAL_TABLES <= with_club_id


def test_all_public_tables_are_known(db):
    """Toute nouvelle table doit être ajoutée à TABLES (et donc aux tests de cloisonnement)."""
    rows = db.execute(text("select tablename from pg_tables where schemaname = 'public'")).scalars()
    assert set(rows) == set(TABLES)


def test_rls_enabled_everywhere(db):
    rows = db.execute(
        text("select relname from pg_class c join pg_namespace n on n.oid = c.relnamespace "
             "where n.nspname = 'public' and c.relkind = 'r' and not c.relrowsecurity")
    ).scalars()
    assert list(rows) == []


def _ids(resp):
    assert resp.status_code == 200, resp.text
    return resp.json()


def test_public_endpoints_only_return_own_club(client, two_clubs):
    for mine, other in (two_clubs, reversed(two_clubs)):
        slug = mine["club"].slug
        cfg = _ids(client.get(f"/v1/clubs/{slug}/config"))
        assert cfg["id"] == str(mine["club"].id)

        matches = _ids(client.get(f"/v1/clubs/{slug}/matches"))
        assert len(matches) == 3
        assert {m["club_id"] for m in matches} == {str(mine["club"].id)}

        news = _ids(client.get(f"/v1/clubs/{slug}/news"))
        assert [n["title"] for n in news] == [f"Actu {slug}"]
        assert {n["club_id"] for n in news} == {str(mine["club"].id)}


def test_filter_by_other_club_team_returns_nothing(client, two_clubs):
    alpha, beta = two_clubs
    resp = client.get(f"/v1/clubs/{alpha['club'].slug}/matches", params={"team_id": str(beta["team"].id)})
    assert resp.json() == []


def test_unknown_slug_is_404(client, two_clubs):
    assert client.get("/v1/clubs/inconnu/config").status_code == 404
    assert client.get("/v1/clubs/inconnu/matches").status_code == 404
    assert client.get("/v1/clubs/inconnu/news").status_code == 404


def _match_body(club, team, **kw):
    body = {
        "club_id": str(club.id),
        "team_id": str(team.id),
        "opponent": "US Exemple",
        "kickoff_at": datetime(2027, 1, 10, 15, tzinfo=timezone.utc).isoformat(),
        "is_home": True,
    }
    body.update(kw)
    return body


def test_editor_cannot_create_match_in_other_club(client, two_clubs):
    alpha, beta = two_clubs
    resp = client.post(
        "/v1/admin/matches", json=_match_body(beta["club"], beta["team"]), headers=token_for(alpha["users"]["editor"])
    )
    assert resp.status_code == 403


def test_cannot_attach_other_club_team(client, two_clubs, db):
    alpha, beta = two_clubs
    resp = client.post(
        "/v1/admin/matches", json=_match_body(alpha["club"], beta["team"]), headers=token_for(alpha["users"]["admin"])
    )
    assert resp.status_code == 422
    # et la base refuse aussi, même si le code applicatif était contourné
    import pytest
    from sqlalchemy.exc import IntegrityError

    db.add(Match(club_id=alpha["club"].id, team_id=beta["team"].id, opponent="x",
                 kickoff_at=datetime.now(timezone.utc), is_home=True))
    with pytest.raises(IntegrityError):
        db.commit()


def test_cannot_patch_other_club_match(client, two_clubs):
    alpha, beta = two_clubs
    target = beta["matches"][0]
    resp = client.patch(
        f"/v1/admin/matches/{target.id}", json={"opponent": "Piraté"}, headers=token_for(alpha["users"]["admin"])
    )
    assert resp.status_code == 404  # n'en révèle pas l'existence


def test_cannot_move_match_to_other_club_team(client, two_clubs):
    alpha, beta = two_clubs
    resp = client.patch(
        f"/v1/admin/matches/{alpha['matches'][0].id}",
        json={"team_id": str(beta["team"].id)},
        headers=token_for(alpha["users"]["editor"]),
    )
    assert resp.status_code == 422


def test_club_id_cannot_be_changed_by_patch(client, two_clubs):
    alpha, beta = two_clubs
    resp = client.patch(
        f"/v1/admin/matches/{alpha['matches'][0].id}",
        json={"club_id": str(beta["club"].id)},
        headers=token_for(alpha["users"]["admin"]),
    )
    assert resp.status_code == 422


def test_unknown_user_has_no_access(client, two_clubs):
    alpha, _ = two_clubs
    resp = client.post(
        "/v1/admin/matches", json=_match_body(alpha["club"], alpha["team"]), headers=token_for(uuid.uuid4())
    )
    assert resp.status_code == 403
