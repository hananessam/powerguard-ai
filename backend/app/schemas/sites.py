from pydantic import BaseModel

from app.models import SiteType
from app.schemas.types import Changes, Reply, ShortText


class SiteRequest(BaseModel):
    name: ShortText
    type: SiteType


class SiteChanges(Changes):
    name: ShortText = None
    type: SiteType = None


class SiteReply(Reply):
    id: int
    name: str
    type: SiteType
