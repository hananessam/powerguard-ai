from collections.abc import Sequence

from fastapi import APIRouter, status

from app.database import SessionDep
from app.models import Space
from app.routes.dependencies import OwnedSite, OwnedSpace
from app.schemas.spaces import SpaceChanges, SpaceReply, SpaceRequest
from app.services import spaces

router = APIRouter(tags=["spaces"])


@router.get("/sites/{site_id}/spaces", response_model=list[SpaceReply])
def list_spaces(site: OwnedSite, session: SessionDep) -> Sequence[Space]:
    return spaces.list_spaces(session, site)


@router.post(
    "/sites/{site_id}/spaces",
    status_code=status.HTTP_201_CREATED,
    response_model=SpaceReply,
)
def add_space(body: SpaceRequest, site: OwnedSite, session: SessionDep) -> Space:
    return spaces.add_space(session, site, body.name, body.kind, body.parent_id)


@router.patch("/spaces/{space_id}", response_model=SpaceReply)
def change_space(body: SpaceChanges, space: OwnedSpace, session: SessionDep) -> Space:
    return spaces.change_space(session, space, body.sent())


@router.delete("/spaces/{space_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_space(space: OwnedSpace, session: SessionDep) -> None:
    spaces.delete_space(session, space)
