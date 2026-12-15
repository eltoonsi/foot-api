from app.providers.base import ExternalResult, ResultsProvider
from app.providers.manual import ManualProvider

__all__ = ["ExternalResult", "ResultsProvider", "ManualProvider", "get_provider"]

# Registre des fournisseurs autorisés. V1 : uniquement la saisie manuelle.
# Score'n'co ou DOFA viendront ici plus tard. Règle 4 : aucun fournisseur
# basé sur l'API FFF sans accord écrit.
_PROVIDERS: dict[str, ResultsProvider] = {ManualProvider.name: ManualProvider()}


def get_provider(name: str) -> ResultsProvider:
    return _PROVIDERS[name]
