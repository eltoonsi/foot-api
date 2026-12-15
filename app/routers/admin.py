"""Endpoints du back-office. Chaque écriture vérifie le rôle de l'utilisateur
dans le club concerné (admin ou éditeur)."""

import uuid

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.auth import require_writer
from app.db import get_session
from app.models import Match, Team
from app.providers import ManualProvider
from app.schemas import AdminMatchOut, MatchCreate, MatchUpdate

router = APIRouter(prefix="/v1/admin", tags=["back-office"])


def _team_in_club(session: Session, team_id: uuid.UUID, club_id: uuid.UUID) -> None:
    team = session.scalars(select(Team.id).where(Team.id == team_id, Team.club_id == club_id)).one_or_none()
    if team is None:
        raise HTTPException(422, "Équipe inconnue pour ce club")


@router.post("/matches", response_model=AdminMatchOut, status_code=201)
def create_match(body: MatchCreate, session: Session = Depends(get_session), can_write=Depends(require_writer)):
    can_write(body.club_id)
    _team_in_club(session, body.team_id, body.club_id)
    match = Match(**body.model_dump(), source=ManualProvider.name)
    session.add(match)
    session.commit()
    session.refresh(match)
    return match


@router.patch("/matches/{match_id}", response_model=AdminMatchOut)
def update_match(
    match_id: uuid.UUID,
    body: MatchUpdate,
    session: Session = Depends(get_session),
    can_write=Depends(require_writer),
):
    match = session.get(Match, match_id, with_for_update=True)
    if match is None:
        raise HTTPException(404, "Introuvable")
    can_write(match.club_id, hide_existence=True)

    changes = body.model_dump(exclude_unset=True)
    if "team_id" in changes:
        _team_in_club(session, changes["team_id"], match.club_id)
    for key, value in changes.items():
        setattr(match, key, value)
    session.commit()
    session.refresh(match)
    return match
