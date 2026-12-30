from collections.abc import Sequence

from fastapi import APIRouter, status

from app.database import SessionDep
from app.models import Site
from app.routes.dependencies import CurrentUser, OwnedSite
from app.schemas.sites import SiteChanges, SiteReply, SiteRequest
from app.services import sites

router = APIRouter(tags=["sites"])


@router.get("/sites", response_model=list[SiteReply])
def list_sites(user: CurrentUser, session: SessionDep) -> Sequence[Site]:
    return sites.list_sites(session, user)


@router.post("/sites", status_code=status.HTTP_201_CREATED, response_model=SiteReply)
def add_site(body: SiteRequest, user: CurrentUser, session: SessionDep) -> Site:
    return sites.add_site(session, user, body.name, body.type)


@router.get("/sites/{site_id}", response_model=SiteReply)
def get_site(site: OwnedSite) -> Site:
    return site


@router.patch("/sites/{site_id}", response_model=SiteReply)
def change_site(body: SiteChanges, site: OwnedSite, session: SessionDep) -> Site:
    return sites.change_site(session, site, body.sent())


@router.delete("/sites/{site_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_site(site: OwnedSite, session: SessionDep) -> None:
    sites.delete_site(session, site)
