"""Synchronisation des résultats depuis un ResultsProvider.

Règle 5 : un match verrouillé n'est jamais modifié par une synchro. La
protection est double : le code ignore les matchs verrouillés, et la base
refuse toute écriture de synchro sur un match verrouillé (trigger
protect_locked_matches, activé par app.write_origin = 'sync').
"""

import uuid
from dataclasses import dataclass, field
from datetime import datetime

from sqlalchemy import select, text
from sqlalchemy.orm import Session

from app.models import Match, Team
from app.providers.base import ResultsProvider


@dataclass
class SyncReport:
    created: int = 0
    updated: int = 0
    skipped_locked: int = 0
    rejected: list[str] = field(default_factory=list)


def sync_results(
    session: Session, club_id: uuid.UUID, provider: ResultsProvider, since: datetime | None = None
) -> SyncReport:
    report = SyncReport()
    results = provider.fetch_results(club_id, since)
    if not results:
        return report

    session.execute(text("set local app.write_origin = 'sync'"))
    club_team_ids = set(session.scalars(select(Team.id).where(Team.club_id == club_id)))

    for r in results:
        if r.team_id not in club_team_ids:
            # cloisonnement : une source ne peut pas écrire dans une équipe d'un autre club
            report.rejected.append(r.external_id)
            continue

        match = session.scalars(
            select(Match)
            .where(Match.club_id == club_id, Match.source == provider.name, Match.external_id == r.external_id)
            .with_for_update()
        ).one_or_none()

        if match is None:
            session.add(
                Match(
                    club_id=club_id,
                    team_id=r.team_id,
                    opponent=r.opponent,
                    kickoff_at=r.kickoff_at,
                    venue=r.venue,
                    is_home=r.is_home,
                    home_score=r.home_score,
                    away_score=r.away_score,
                    status=r.status,
                    source=provider.name,
                    external_id=r.external_id,
                )
            )
            report.created += 1
        elif match.locked:
            report.skipped_locked += 1
        else:
            match.team_id = r.team_id
            match.opponent = r.opponent
            match.kickoff_at = r.kickoff_at
            match.venue = r.venue
            match.is_home = r.is_home
            match.home_score = r.home_score
            match.away_score = r.away_score
            match.status = r.status
            report.updated += 1

    session.commit()
    return report
