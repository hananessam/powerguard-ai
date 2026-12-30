from pydantic import BaseModel

from app.models import SpaceKind
from app.schemas.types import Changes, Id, Reply, ShortText


class SpaceRequest(BaseModel):
    name: ShortText
    kind: SpaceKind
    parent_id: Id | None = None


class SpaceChanges(Changes):
    name: ShortText = None
    kind: SpaceKind = None
    parent_id: Id | None = None


class SpaceReply(Reply):
    id: int
    name: str
    kind: SpaceKind
    parent_id: int | None
