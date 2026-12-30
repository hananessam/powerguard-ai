import logging
from datetime import datetime

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import Site
from app.services.alerts import alert_about_unusual_use

logger = logging.getLogger(__name__)


def check_all_sites(session: Session, now: datetime) -> None:
    """One site that fails is logged and does not stop the others."""
    for site_id in session.scalars(select(Site.id)).all():
        try:
            site = session.get(Site, site_id)
            if site is not None:
                alert_about_unusual_use(session, site, now)
        except Exception:
            session.rollback()
            logger.exception("The unusual use of site %s was not checked", site_id)
