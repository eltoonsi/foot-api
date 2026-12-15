import uuid
from datetime import datetime

from app.providers.base import ExternalResult, ResultsProvider


class ManualProvider(ResultsProvider):
    """Les résultats sont saisis dans le back-office : rien à importer."""

    name = "manual"

    def fetch_results(self, club_id: uuid.UUID, since: datetime | None = None) -> list[ExternalResult]:
        return []
