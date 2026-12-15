"""Interface commune à toutes les sources de résultats (règle 3).

Seule l'API (côté serveur) parle à un fournisseur ; les applis n'appellent
jamais de source externe (règle 2).
"""

import uuid
from abc import ABC, abstractmethod
from dataclasses import dataclass
from datetime import datetime

from app.models import MatchStatus


@dataclass(frozen=True)
class ExternalResult:
    """Un match tel que décrit par une source. Aucune donnée de joueur."""

    external_id: str
    team_id: uuid.UUID
    opponent: str
    kickoff_at: datetime
    is_home: bool
    venue: str | None = None
    home_score: int | None = None
    away_score: int | None = None
    status: MatchStatus = MatchStatus.scheduled


class ResultsProvider(ABC):
    #: valeur stockée dans matches.source
    name: str

    @abstractmethod
    def fetch_results(self, club_id: uuid.UUID, since: datetime | None = None) -> list[ExternalResult]:
        """Renvoie les matchs connus de la source pour ce club."""
