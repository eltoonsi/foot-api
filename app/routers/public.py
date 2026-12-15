"""Endpoints lus par les applis. Toutes les requêtes sont filtrées par le
club résolu depuis le slug (règle 1) ; aucune ne contacte de source externe
(règle 2)."""

import uuid
from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import or_, select
from sqlalchemy.orm import Session

from app.db import get_session
from app.models import Club, Match, MatchStatus, News
from app.schemas import ClubConfig, MatchOut, NewsOut

router = APIRouter(prefix="/v1/clubs", tags=["applis"])


def get_club(slug: str, session: Session = Depends(get_session)) -> Club:
    club = session.scalars(select(Club).where(Club.slug == slug, Club.is_active.is_(True))).one_or_none()
    if club is None:
        raise HTTPException(404, "Club introuvable")
    return club


@router.get("/{slug}/config", response_model=ClubConfig)
def club_config(club: Club = Depends(get_club)):
    return club


@router.get("/{slug}/matches", response_model=list[MatchOut])
def club_matches(
    club: Club = Depends(get_club),
    session: Session = Depends(get_session),
    team_id: uuid.UUID | None = None,
    status: MatchStatus | None = None,
    date_from: datetime | None = Query(default=None, alias="from"),
    date_to: datetime | None = Query(default=None, alias="to"),
    limit: int = Query(default=50, ge=1, le=200),
    offset: int = Query(default=0, ge=0),
):
    q = select(Match).where(Match.club_id == club.id)
    if team_id:
        q = q.where(Match.team_id == team_id)
    if status:
        q = q.where(Match.status == status)
    if date_from:
        q = q.where(Match.kickoff_at >= date_from)
    if date_to:
        q = q.where(Match.kickoff_at < date_to)
    return session.scalars(q.order_by(Match.kickoff_at).limit(limit).offset(offset)).all()


@router.get("/{slug}/news", response_model=list[NewsOut])
def club_news(
    club: Club = Depends(get_club),
    session: Session = Depends(get_session),
    limit: int = Query(default=20, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
):
    now = datetime.now(timezone.utc)
    q = (
        select(News)
        .where(
            News.club_id == club.id,
            News.published_at.is_not(None),
            News.published_at <= now,
            or_(News.unpublish_at.is_(None), News.unpublish_at > now),
        )
        .order_by(News.published_at.desc())
        .limit(limit)
        .offset(offset)
    )
    return session.scalars(q).all()
