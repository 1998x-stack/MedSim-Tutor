"""Explicit local release of the original nonclinical demo fixture only."""

import json

import sqlalchemy as sa

from medsim.config import Settings
from medsim.knowledge.publication import LocalAuthority, ReviewError, transition
from medsim.persistence.schema_review_v1 import releases


def main() -> int:
    """Use fixed engineering actors, never represent teacher approval."""
    engine = sa.create_engine(Settings().database_url)
    course, version = "demo-device-orientation", "1.0"
    authority = LocalAuthority({"demo-author": "author", "demo-reviewer": "reviewer",
                                "demo-publisher": "publisher"})
    try:
        with engine.begin() as connection:
            existing = connection.execute(sa.select(releases.c.state).where(
                releases.c.course_id == course, releases.c.course_version == version,
            )).scalar_one_or_none()
            if existing == "published":
                print(json.dumps({"status": "PASS", "existing": True, "engineering_only": True}))
                return 0
            if existing is not None:
                raise ReviewError("demo has existing review history; no automatic override")
            for revision, (actor, action) in enumerate([
                ("demo-author", "submit"), ("demo-reviewer", "approve"), ("demo-publisher", "publish"),
            ]):
                transition(connection, authority, course_id=course, version=version,
                           actor=actor, action=action, reason="synthetic engineering fixture only",
                           expected_revision=revision)
    except (ReviewError, sa.exc.SQLAlchemyError):
        print(json.dumps({"status": "FAIL", "reason": "demo release unavailable"}))
        return 1
    finally:
        engine.dispose()
    print(json.dumps({"status": "PASS", "engineering_only": True, "existing": False}))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
