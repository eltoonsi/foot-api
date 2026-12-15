# foot-api

API unique pour les applis de clubs de foot en marque blanche. Un code, une
appli par club sur les stores ; chaque appli s'identifie par le slug de son club.

Stack : FastAPI, PostgreSQL (Supabase), back-office React, applis Expo.

## Endpoints V1

| Méthode | Chemin | Qui | Rôle |
|---|---|---|---|
| GET | `/v1/clubs/{slug}/config` | appli | nom, couleurs, logo, modules actifs, mise en page |
| GET | `/v1/clubs/{slug}/matches` | appli | matchs du club (`team_id`, `status`, `from`, `to`, `limit`, `offset`) |
| GET | `/v1/clubs/{slug}/news` | appli | actus publiées (entre `published_at` et `unpublish_at`) |
| POST | `/v1/admin/matches` | back-office, admin ou éditeur du club | créer un match (saisie manuelle) |
| PATCH | `/v1/admin/matches/{id}` | back-office, admin ou éditeur du club | modifier score, statut, verrou… |

Le back-office envoie le jeton Supabase Auth (`Authorization: Bearer …`). Le
rôle est lu dans `memberships` pour le club concerné. Documentation
interactive : `/docs`.

## Règles et où elles sont garanties

1. **Cloisonnement par `club_id`** : colonne `club_id NOT NULL` sur chaque table
   de club ; toute requête filtre par le club ; clé étrangère composite
   `matches(team_id, club_id) → teams(id, club_id)` ; un utilisateur d'un autre
   club reçoit 403/404. Testé dans `tests/test_isolation.py`, y compris un test
   qui échoue si une nouvelle table est ajoutée sans être couverte.
2. **Les applis n'appellent jamais de source externe** : elles ne parlent qu'à
   l'API. RLS est activé sans politique sur toutes les tables, donc la clé
   anon de Supabase ne lit rien en direct.
3. **`ResultsProvider`** (`app/providers/`) : seul `ManualProvider` est
   enregistré. Ajouter Score'n'co ou DOFA = une nouvelle classe + une entrée
   dans le registre.
4. **Aucun appel FFF** : le code n'importe aucun client HTTP ; un test échoue
   si un client HTTP ou une référence à l'API FFF apparaît dans `app/`.
5. **Verrou** : `sync_results` ignore les matchs `locked`, et un trigger
   PostgreSQL refuse toute écriture de synchro (`app.write_origin = 'sync'`)
   sur un match verrouillé. La saisie manuelle reste possible.
6. **Aucune donnée nominative de joueur** : pas de table joueurs ; un test
   échoue si une colonne de type nom/prénom/licence/naissance/buteur apparaît.

## Lancer en local

```bash
pip install -r requirements-dev.txt
cp .env.example .env   # renseigner DATABASE_URL et SUPABASE_JWT_SECRET
uvicorn app.main:app --reload
```

Migrations : `supabase/migrations/` (format Supabase CLI, `supabase db push`).

## Tests

Ils tournent sur un vrai PostgreSQL : une base `foot_api_test` est recréée et
la migration y est appliquée.

```bash
pytest -q
# autre serveur : TEST_ADMIN_DATABASE_URL=postgresql://user:pass@host:5432/postgres pytest -q
```
