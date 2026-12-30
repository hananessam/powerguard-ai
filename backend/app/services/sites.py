from collections.abc import Sequence

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import Site, SiteType, User


def list_sites(session: Session, user: User) -> Sequence[Site]:
    query = select(Site).where(Site.owner_id == user.id).order_by(Site.id)
    return session.scalars(query).all()


def add_site(session: Session, user: User, name: str, type: SiteType) -> Site:
    site = Site(owner_id=user.id, name=name, type=type)
    session.add(site)
    session.commit()
    return site


def change_site(session: Session, site: Site, changes: dict[str, object]) -> Site:
    for field, value in changes.items():
        setattr(site, field, value)
    session.commit()
    return site


def delete_site(session: Session, site: Site) -> None:
    """The database removes everything under it."""
    session.delete(site)
    session.commit()
