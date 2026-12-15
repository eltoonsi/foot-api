-- =====================================================================
-- API multi-clubs (marque blanche) : schéma V1
-- Règles : club_id sur chaque donnée (cloisonnement), aucune donnée
-- nominative de joueur, verrou des saisies manuelles.
-- =====================================================================

create extension if not exists pgcrypto;

-- ---------------------------------------------------------------------
-- Types
-- ---------------------------------------------------------------------
create type membership_role as enum ('admin', 'editor', 'member');
create type match_status    as enum ('scheduled', 'live', 'finished', 'postponed', 'cancelled');

-- ---------------------------------------------------------------------
-- updated_at automatique
-- ---------------------------------------------------------------------
create or replace function set_updated_at() returns trigger
language plpgsql as $$
begin
  new.updated_at := now();
  return new;
end $$;

-- ---------------------------------------------------------------------
-- clubs
-- ---------------------------------------------------------------------
create table clubs (
  id             uuid primary key default gen_random_uuid(),
  name           text not null,
  slug           text not null unique check (slug ~ '^[a-z0-9]+(-[a-z0-9]+)*$'),
  colors         jsonb not null default '{}'::jsonb,   -- {"primary": "#...", "secondary": "#..."}
  logo_url       text,
  active_modules text[] not null default array['matches', 'news']::text[],
  layout         jsonb not null default '{}'::jsonb,   -- mise en page de l'appli
  is_active      boolean not null default true,
  created_at     timestamptz not null default now(),
  updated_at     timestamptz not null default now()
);
create trigger clubs_updated_at before update on clubs
  for each row execute function set_updated_at();

-- ---------------------------------------------------------------------
-- users (comptes du back-office ; id = auth.users.id côté Supabase)
-- Pas de données de joueur : uniquement les comptes qui gèrent les clubs.
-- ---------------------------------------------------------------------
create table users (
  id         uuid primary key,
  email      text not null unique,
  created_at timestamptz not null default now()
);

-- ---------------------------------------------------------------------
-- memberships : rôle d'un utilisateur dans un club
-- ---------------------------------------------------------------------
create table memberships (
  id         uuid primary key default gen_random_uuid(),
  club_id    uuid not null references clubs(id) on delete cascade,
  user_id    uuid not null references users(id) on delete cascade,
  role       membership_role not null,
  created_at timestamptz not null default now(),
  unique (club_id, user_id)
);
create index memberships_user_idx on memberships(user_id);

-- ---------------------------------------------------------------------
-- teams
-- ---------------------------------------------------------------------
create table teams (
  id         uuid primary key default gen_random_uuid(),
  club_id    uuid not null references clubs(id) on delete cascade,
  category   text not null,          -- ex. "Seniors A", "U13"
  season     text not null check (season ~ '^[0-9]{4}-[0-9]{4}$'),  -- ex. "2026-2027"
  created_at timestamptz not null default now(),
  updated_at timestamptz not null default now(),
  unique (club_id, category, season),
  unique (id, club_id)               -- cible de la FK composite des matchs
);
create trigger teams_updated_at before update on teams
  for each row execute function set_updated_at();

-- ---------------------------------------------------------------------
-- matches
-- ---------------------------------------------------------------------
create table matches (
  id           uuid primary key default gen_random_uuid(),
  club_id      uuid not null references clubs(id) on delete cascade,
  team_id      uuid not null,
  opponent     text not null,
  kickoff_at   timestamptz not null,
  venue        text,
  is_home      boolean not null,
  home_score   smallint check (home_score >= 0),
  away_score   smallint check (away_score >= 0),
  status       match_status not null default 'scheduled',
  source       text not null default 'manual',   -- nom du ResultsProvider
  external_id  text,                             -- id chez la source externe
  locked       boolean not null default false,   -- saisie manuelle protégée
  created_at   timestamptz not null default now(),
  updated_at   timestamptz not null default now(),
  -- une équipe ne peut appartenir qu'au même club que le match
  foreign key (team_id, club_id) references teams(id, club_id) on delete cascade,
  -- les deux scores sont renseignés ensemble ou pas du tout
  check ((home_score is null) = (away_score is null)),
  -- un id externe n'a de sens qu'avec une source externe
  check (external_id is null or source <> 'manual')
);
create unique index matches_external_uniq on matches(club_id, source, external_id)
  where external_id is not null;
create index matches_club_kickoff_idx on matches(club_id, kickoff_at);
create index matches_team_idx on matches(team_id);
create trigger matches_updated_at before update on matches
  for each row execute function set_updated_at();

-- Règle 5 : une synchro ne peut jamais modifier un match verrouillé.
-- Le code de synchro positionne `set local app.write_origin = 'sync'`.
create or replace function protect_locked_matches() returns trigger
language plpgsql as $$
begin
  if old.locked and coalesce(current_setting('app.write_origin', true), '') = 'sync' then
    raise exception 'match % verrouillé : écriture de synchro refusée', old.id
      using errcode = 'check_violation';
  end if;
  if tg_op = 'DELETE' then
    return old;
  end if;
  return new;
end $$;
create trigger matches_protect_locked before update or delete on matches
  for each row execute function protect_locked_matches();

-- ---------------------------------------------------------------------
-- news
-- ---------------------------------------------------------------------
create table news (
  id           uuid primary key default gen_random_uuid(),
  club_id      uuid not null references clubs(id) on delete cascade,
  title        text not null,
  body         text not null default '',
  image_url    text,
  published_at timestamptz,          -- null = brouillon
  unpublish_at timestamptz,
  created_at   timestamptz not null default now(),
  updated_at   timestamptz not null default now(),
  check (unpublish_at is null or published_at is null or unpublish_at > published_at)
);
create index news_club_published_idx on news(club_id, published_at desc);
create trigger news_updated_at before update on news
  for each row execute function set_updated_at();

-- ---------------------------------------------------------------------
-- sponsors
-- ---------------------------------------------------------------------
create table sponsors (
  id           uuid primary key default gen_random_uuid(),
  club_id      uuid not null references clubs(id) on delete cascade,
  name         text not null,
  logo_url     text,
  link_url     text,
  description  text not null default '',
  position     integer not null default 0,
  published_at timestamptz,
  unpublish_at timestamptz,
  created_at   timestamptz not null default now(),
  updated_at   timestamptz not null default now(),
  check (unpublish_at is null or published_at is null or unpublish_at > published_at)
);
create index sponsors_club_idx on sponsors(club_id, position);
create trigger sponsors_updated_at before update on sponsors
  for each row execute function set_updated_at();

-- ---------------------------------------------------------------------
-- Règle 2 : les applis passent uniquement par l'API.
-- RLS activé sans aucune politique : les clés anon/authenticated de
-- Supabase ne lisent rien en direct ; seule l'API (rôle serveur) accède.
-- ---------------------------------------------------------------------
alter table clubs       enable row level security;
alter table users       enable row level security;
alter table memberships enable row level security;
alter table teams       enable row level security;
alter table matches     enable row level security;
alter table news        enable row level security;
alter table sponsors    enable row level security;
