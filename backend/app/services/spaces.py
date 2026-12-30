from collections.abc import Sequence

from sqlalchemy import exists, select
from sqlalchemy.orm import Session

from app.models import Device, Site, Space, SpaceKind
from app.services.errors import Conflict, NotFound


def list_spaces(session: Session, site: Site) -> Sequence[Space]:
    query = select(Space).where(Space.site_id == site.id).order_by(Space.id)
    return session.scalars(query).all()


def find_in_site(session: Session, site_id: int, space_id: int) -> Space:
    space = session.get(Space, space_id)
    if space is None or space.site_id != site_id:
        raise NotFound("Space not found in this site")
    return space


def add_space(
    session: Session, site: Site, name: str, kind: SpaceKind, parent_id: int | None
) -> Space:
    if parent_id is not None:
        find_in_site(session, site.id, parent_id)
    space = Space(site_id=site.id, name=name, kind=kind, parent_id=parent_id)
    session.add(space)
    session.commit()
    return space


def change_space(session: Session, space: Space, changes: dict[str, object]) -> Space:
    parent_id = changes.get("parent_id")
    if parent_id is not None:
        # One move at a time in a site: two at once could make a loop together.
        session.execute(
            select(Site.id).where(Site.id == space.site_id).with_for_update()
        )
        _refuse_loop(session, space, find_in_site(session, space.site_id, parent_id))
    for field, value in changes.items():
        setattr(space, field, value)
    session.commit()
    return space


def delete_space(session: Session, space: Space) -> None:
    # Locked, so that nothing is added to it between the check and the delete.
    session.refresh(space, with_for_update=True)
    in_use = session.scalar(
        select(
            exists().where(Space.parent_id == space.id)
            | exists().where(Device.space_id == space.id)
        )
    )
    if in_use:
        raise Conflict("This space still has spaces or devices")
    session.delete(space)
    session.commit()


def _refuse_loop(session: Session, space: Space, new_parent: Space) -> None:
    above: Space | None = new_parent
    while above is not None:
        if above.id == space.id:
            raise Conflict("A space cannot be inside itself")
        above = session.get(Space, above.parent_id) if above.parent_id else None
