from datetime import datetime, timezone

import jwt

from tests.conftest import token_for


def body(ctx, **kw):
    b = {
        "club_id": str(ctx["club"].id),
        "team_id": str(ctx["team"].id),
        "opponent": "US Exemple",
        "kickoff_at": datetime(2027, 1, 10, 15, tzinfo=timezone.utc).isoformat(),
        "is_home": True,
        "venue": "Stade municipal",
    }
    b.update(kw)
    return b


def test_create_match_as_editor(client, two_clubs):
    alpha, _ = two_clubs
    resp = client.post("/v1/admin/matches", json=body(alpha), headers=token_for(alpha["users"]["editor"]))
    assert resp.status_code == 201, resp.text
    data = resp.json()
    assert data["source"] == "manual"
    assert data["external_id"] is None
    assert data["locked"] is False
    assert data["status"] == "scheduled"
    # visible dans l'appli du club
    slugs = [m["id"] for m in client.get(f"/v1/clubs/{alpha['club'].slug}/matches").json()]
    assert data["id"] in slugs


def test_member_cannot_write(client, two_clubs):
    alpha, _ = two_clubs
    resp = client.post("/v1/admin/matches", json=body(alpha), headers=token_for(alpha["users"]["member"]))
    assert resp.status_code == 403


def test_auth_required(client, two_clubs):
    alpha, _ = two_clubs
    assert client.post("/v1/admin/matches", json=body(alpha)).status_code == 401
    bad = jwt.encode({"sub": str(alpha["users"]["admin"]), "aud": "authenticated"}, "mauvais-secret-assez-long-pour-hs256", "HS256")
    resp = client.post("/v1/admin/matches", json=body(alpha), headers={"Authorization": f"Bearer {bad}"})
    assert resp.status_code == 401


def test_client_cannot_set_source_or_external_id(client, two_clubs):
    alpha, _ = two_clubs
    resp = client.post(
        "/v1/admin/matches",
        json=body(alpha, source="fff", external_id="123"),
        headers=token_for(alpha["users"]["admin"]),
    )
    assert resp.status_code == 422


def test_scores_must_go_together(client, two_clubs):
    alpha, _ = two_clubs
    h = token_for(alpha["users"]["admin"])
    assert client.post("/v1/admin/matches", json=body(alpha, home_score=2), headers=h).status_code == 422
    m = alpha["matches"][0]
    assert client.patch(f"/v1/admin/matches/{m.id}", json={"home_score": 1}, headers=h).status_code == 422


def test_patch_score_and_lock(client, two_clubs):
    alpha, _ = two_clubs
    m = alpha["matches"][0]
    resp = client.patch(
        f"/v1/admin/matches/{m.id}",
        json={"home_score": 3, "away_score": 1, "status": "finished", "locked": True},
        headers=token_for(alpha["users"]["editor"]),
    )
    assert resp.status_code == 200, resp.text
    data = resp.json()
    assert (data["home_score"], data["away_score"], data["status"], data["locked"]) == (3, 1, "finished", True)
    # un verrou n'empêche pas la correction manuelle
    resp = client.patch(
        f"/v1/admin/matches/{m.id}", json={"home_score": 3, "away_score": 2}, headers=token_for(alpha["users"]["admin"])
    )
    assert resp.status_code == 200
    assert resp.json()["away_score"] == 2


def test_patch_unknown_match(client, two_clubs):
    alpha, _ = two_clubs
    resp = client.patch(
        "/v1/admin/matches/00000000-0000-0000-0000-000000000000",
        json={"opponent": "x"},
        headers=token_for(alpha["users"]["admin"]),
    )
    assert resp.status_code == 404


def test_public_matches_filters(client, two_clubs):
    alpha, _ = two_clubs
    slug = alpha["club"].slug
    assert len(client.get(f"/v1/clubs/{slug}/matches", params={"limit": 2}).json()) == 2
    assert client.get(f"/v1/clubs/{slug}/matches", params={"status": "finished"}).json() == []
    one = client.get(f"/v1/clubs/{slug}/matches", params={"team_id": str(alpha["team"].id)}).json()
    assert len(one) == 3
    assert "locked" not in one[0] and "external_id" not in one[0]


def test_inactive_club_hidden(client, two_clubs, db):
    alpha, _ = two_clubs
    alpha["club"].is_active = False
    db.merge(alpha["club"])
    db.commit()
    assert client.get(f"/v1/clubs/{alpha['club'].slug}/config").status_code == 404
