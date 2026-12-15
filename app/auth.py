"""Authentification du back-office (jetons Supabase Auth) et rôles par club."""

import uuid
from dataclasses import dataclass

import jwt
from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.config import get_settings
from app.db import get_session
from app.models import Membership, Role

_bearer = HTTPBearer(auto_error=False)

# Rôles autorisés à écrire du contenu (matchs, actus...)
WRITE_ROLES = {Role.admin, Role.editor}


@dataclass(frozen=True)
class CurrentUser:
    id: uuid.UUID


def get_current_user(creds: HTTPAuthorizationCredentials | None = Depends(_bearer)) -> CurrentUser:
    if creds is None:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Authentification requise")
    settings = get_settings()
    try:
        payload = jwt.decode(
            creds.credentials,
            settings.supabase_jwt_secret,
            algorithms=["HS256"],
            audience=settings.supabase_jwt_audience,
        )
        return CurrentUser(id=uuid.UUID(payload["sub"]))
    except (jwt.PyJWTError, KeyError, ValueError):
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Jeton invalide")


def role_in_club(session: Session, user: CurrentUser, club_id: uuid.UUID) -> Role | None:
    return session.scalars(
        select(Membership.role).where(Membership.user_id == user.id, Membership.club_id == club_id)
    ).one_or_none()


def require_writer(session: Session = Depends(get_session), user: CurrentUser = Depends(get_current_user)):
    """Renvoie une fonction qui vérifie qu'un utilisateur peut écrire dans un club donné."""

    def check(club_id: uuid.UUID, *, hide_existence: bool = False) -> None:
        role = role_in_club(session, user, club_id)
        if role in WRITE_ROLES:
            return
        if hide_existence:
            # on ne révèle pas l'existence d'une ressource d'un autre club
            raise HTTPException(status.HTTP_404_NOT_FOUND, "Introuvable")
        raise HTTPException(status.HTTP_403_FORBIDDEN, "Accès refusé pour ce club")

    return check
