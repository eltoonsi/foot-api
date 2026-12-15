import uuid
from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field, model_validator

from app.models import MatchStatus


class ORM(BaseModel):
    model_config = ConfigDict(from_attributes=True)


class ClubConfig(ORM):
    id: uuid.UUID
    name: str
    slug: str
    colors: dict
    logo_url: str | None
    active_modules: list[str]
    layout: dict


class MatchOut(ORM):
    id: uuid.UUID
    club_id: uuid.UUID
    team_id: uuid.UUID
    opponent: str
    kickoff_at: datetime
    venue: str | None
    is_home: bool
    home_score: int | None
    away_score: int | None
    status: MatchStatus
    source: str


class AdminMatchOut(MatchOut):
    external_id: str | None
    locked: bool
    created_at: datetime
    updated_at: datetime


class NewsOut(ORM):
    id: uuid.UUID
    club_id: uuid.UUID
    title: str
    body: str
    image_url: str | None
    published_at: datetime


def _scores_together(home: int | None, away: int | None) -> None:
    if (home is None) != (away is None):
        raise ValueError("home_score et away_score doivent être renseignés ensemble")


class MatchCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    club_id: uuid.UUID
    team_id: uuid.UUID
    opponent: str = Field(min_length=1, max_length=200)
    kickoff_at: datetime
    venue: str | None = Field(default=None, max_length=300)
    is_home: bool
    home_score: int | None = Field(default=None, ge=0, le=99)
    away_score: int | None = Field(default=None, ge=0, le=99)
    status: MatchStatus = MatchStatus.scheduled
    locked: bool = False

    @model_validator(mode="after")
    def check(self):
        _scores_together(self.home_score, self.away_score)
        return self


class MatchUpdate(BaseModel):
    """Champs modifiables. club_id, source et external_id ne le sont pas."""

    model_config = ConfigDict(extra="forbid")

    team_id: uuid.UUID | None = None
    opponent: str | None = Field(default=None, min_length=1, max_length=200)
    kickoff_at: datetime | None = None
    venue: str | None = Field(default=None, max_length=300)
    is_home: bool | None = None
    home_score: int | None = Field(default=None, ge=0, le=99)
    away_score: int | None = Field(default=None, ge=0, le=99)
    status: MatchStatus | None = None
    locked: bool | None = None

    @model_validator(mode="after")
    def check(self):
        sent = self.model_fields_set
        if ("home_score" in sent) != ("away_score" in sent):
            raise ValueError("home_score et away_score doivent être envoyés ensemble")
        _scores_together(self.home_score, self.away_score)
        for f in ("team_id", "opponent", "kickoff_at", "is_home", "status", "locked"):
            if f in sent and getattr(self, f) is None:
                raise ValueError(f"{f} ne peut pas être null")
        return self
