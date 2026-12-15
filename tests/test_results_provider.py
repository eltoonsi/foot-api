"""Règles 3 et 5 : interface ResultsProvider et verrou des saisies manuelles."""

from datetime import datetime, timezone

import pytest
from sqlalchemy import select, text
from sqlalchemy.exc import DBAPIError

from app.models import Match, MatchStatus
from app.providers import ManualProvider, ResultsProvider, get_provider
from app.providers.base import ExternalResult
from app.sync import sync_results


class FakeProvider(ResultsProvider):
    """Fournisseur de test (n'existe que dans les tests, aucun appel réseau)."""

    name = "fake"

    def __init__(self, results):
        self.results = results

    def fetch_results(self, club_id, since=None):
        return self.results


def result(team_id, ext="ext-1", home=1, away=0):
    return ExternalResult(
        external_id=ext,
        team_id=team_id,
        opponent="Source FC",
        kickoff_at=datetime(2027, 2, 1, 15, tzinfo=timezone.utc),
        is_home=True,
        home_score=home,
        away_score=away,
        status=MatchStatus.finished,
    )


def test_only_manual_provider_registered():
    assert isinstance(get_provider("manual"), ManualProvider)
    with pytest.raises(KeyError):
        get_provider("fff")


def test_manual_provider_imports_nothing(db, two_clubs):
    alpha, _ = two_clubs
    report = sync_results(db, alpha["club"].id, ManualProvider())
    assert (report.created, report.updated) == (0, 0)


def test_sync_creates_then_updates_unlocked(db, two_clubs):
    alpha, _ = two_clubs
    cid, tid = alpha["club"].id, alpha["team"].id
    assert sync_results(db, cid, FakeProvider([result(tid)])).created == 1
    assert sync_results(db, cid, FakeProvider([result(tid, home=2, away=2)])).updated == 1
    m = db.scalars(select(Match).where(Match.external_id == "ext-1")).one()
    db.refresh(m)
    assert (m.home_score, m.away_score, m.source) == (2, 2, "fake")


def test_sync_never_overwrites_locked_match(db, two_clubs):
    alpha, _ = two_clubs
    cid, tid = alpha["club"].id, alpha["team"].id
    sync_results(db, cid, FakeProvider([result(tid)]))
    m = db.scalars(select(Match).where(Match.external_id == "ext-1")).one()
    # correction manuelle verrouillée
    m.home_score, m.away_score, m.locked = 4, 4, True
    db.commit()

    report = sync_results(db, cid, FakeProvider([result(tid, home=0, away=9)]))
    assert report.skipped_locked == 1 and report.updated == 0
    db.refresh(m)
    assert (m.home_score, m.away_score, m.locked) == (4, 4, True)


def test_database_refuses_sync_write_on_locked_match(db, two_clubs):
    """Même si le code de synchro avait un bug, la base bloque l'écriture."""
    alpha, _ = two_clubs
    m = alpha["matches"][0]
    db.execute(text("update matches set locked = true where id = :id"), {"id": m.id})
    db.commit()
    db.execute(text("set local app.write_origin = 'sync'"))
    with pytest.raises(DBAPIError, match="verrouillé"):
        db.execute(text("update matches set home_score = 0, away_score = 5 where id = :id"), {"id": m.id})
    db.rollback()
    db.execute(text("set local app.write_origin = 'sync'"))
    with pytest.raises(DBAPIError, match="verrouillé"):
        db.execute(text("delete from matches where id = :id"), {"id": m.id})
    db.rollback()


def test_sync_rejects_team_of_other_club(db, two_clubs):
    alpha, beta = two_clubs
    report = sync_results(db, alpha["club"].id, FakeProvider([result(beta["team"].id)]))
    assert report.rejected == ["ext-1"] and report.created == 0
