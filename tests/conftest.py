"""Les tests tournent sur un vrai PostgreSQL : la migration Supabase est
appliquée sur une base jetable. Variable TEST_DATABASE_URL pour la changer."""

import os
import uuid
from datetime import datetime, timedelta, timezone
from pathlib import Path

import jwt
import psycopg
import pytest

ADMIN_URL = os.environ.get("TEST_ADMIN_DATABASE_URL", "postgresql://postgres@localhost:5432/postgres")
TEST_DB = "foot_api_test"
JWT_SECRET = "test-secret-with-enough-length-for-hs256"

os.environ["DATABASE_URL"] = ADMIN_URL.rsplit("/", 1)[0].replace("postgresql://", "postgresql+psycopg://") + "/" + TEST_DB
os.environ["SUPABASE_JWT_SECRET"] = JWT_SECRET

from fastapi.testclient import TestClient  # noqa: E402
from sqlalchemy import text  # noqa: E402

from app.db import _session_factory, get_engine  # noqa: E402
from app.main import app  # noqa: E402
from app.models import Club, Match, Membership, News, Role, Team, User  # noqa: E402

MIGRATIONS = sorted((Path(__file__).parent.parent / "supabase" / "migrations").glob("*.sql"))
TABLES = ["sponsors", "news", "matches", "teams", "memberships", "users", "clubs"]


@pytest.fixture(scope="session", autouse=True)
def database():
    with psycopg.connect(ADMIN_URL, autocommit=True) as conn:
        conn.execute(f"drop database if exists {TEST_DB} with (force)")
        conn.execute(f"create database {TEST_DB}")
    test_url = os.environ["DATABASE_URL"].replace("postgresql+psycopg://", "postgresql://")
    with psycopg.connect(test_url, autocommit=True) as conn:
        for path in MIGRATIONS:
            conn.execute(path.read_text())
    yield
    get_engine().dispose()


@pytest.fixture(autouse=True)
def clean(database):
    yield
    with get_engine().begin() as conn:
        conn.execute(text(f"truncate {', '.join(TABLES)} cascade"))


@pytest.fixture
def db():
    with _session_factory()() as s:
        yield s


@pytest.fixture
def client():
    return TestClient(app)


def token_for(user_id: uuid.UUID) -> dict:
    now = datetime.now(timezone.utc)
    tok = jwt.encode(
        {"sub": str(user_id), "aud": "authenticated", "exp": now + timedelta(hours=1)}, JWT_SECRET, "HS256"
    )
    return {"Authorization": f"Bearer {tok}"}


def make_club(db, slug: str, *, with_data: bool = True) -> dict:
    """Crée un club complet : équipe, matchs, actus, un admin, un éditeur, un membre."""
    club = Club(name=f"Club {slug}", slug=slug, colors={"primary": "#123456"}, layout={"home": ["matches"]})
    db.add(club)
    db.flush()
    team = Team(club_id=club.id, category="Seniors A", season="2026-2027")
    db.add(team)
    db.flush()
    users = {}
    for role in Role:
        u = User(id=uuid.uuid4(), email=f"{role.value}@{slug}.test")
        db.add(u)
        db.flush()
        db.add(Membership(club_id=club.id, user_id=u.id, role=role))
        users[role.value] = u.id
    matches = []
    if with_data:
        now = datetime.now(timezone.utc)
        for i in range(3):
            m = Match(
                club_id=club.id,
                team_id=team.id,
                opponent=f"Adversaire {slug} {i}",
                kickoff_at=now + timedelta(days=i - 1),
                is_home=i % 2 == 0,
            )
            db.add(m)
            matches.append(m)
        db.add(News(club_id=club.id, title=f"Actu {slug}", published_at=now - timedelta(hours=1)))
        db.add(News(club_id=club.id, title=f"Brouillon {slug}"))
        db.add(News(club_id=club.id, title=f"Future {slug}", published_at=now + timedelta(days=1)))
        db.add(
            News(
                club_id=club.id,
                title=f"Expirée {slug}",
                published_at=now - timedelta(days=3),
                unpublish_at=now - timedelta(days=1),
            )
        )
    db.commit()
    return {"club": club, "team": team, "users": users, "matches": matches}


@pytest.fixture
def two_clubs(db):
    return make_club(db, "fc-alpha"), make_club(db, "as-beta")
