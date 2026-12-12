"""Read-only local operator UI; never expose non-synthetic content."""

from pathlib import Path

import sqlalchemy as sa
from fastapi import APIRouter, HTTPException, Request, Response
from fastapi.responses import HTMLResponse

from medsim.persistence import schema_v1 as schema
from medsim.persistence.schema_review_v1 import events, releases

router = APIRouter()


def local_only(request: Request) -> None:
    """Reject remote clients; the server must not be reverse proxied.

    Loopback is a local trust boundary, not authentication. Disable by default.
    """
    if (request.client is None or request.client.host not in {"127.0.0.1", "::1"}
            or request.url.hostname not in {"127.0.0.1", "::1", "localhost"}):
        raise HTTPException(status_code=403, detail="local operator only")


@router.get("/explorer", response_class=HTMLResponse)
def page(request: Request) -> HTMLResponse:
    local_only(request)
    return HTMLResponse(
        Path(__file__).with_name("index.html").read_text(encoding="utf-8"),
        headers={"Cache-Control": "no-store", "X-Content-Type-Options": "nosniff",
                 "Content-Security-Policy": "default-src 'none'; script-src 'unsafe-inline'; "
                 "style-src 'unsafe-inline'; connect-src 'self'; frame-ancestors 'none'"},
    )


@router.get("/explorer/api/courses")
def courses(request: Request, response: Response) -> list[dict]:
    local_only(request)
    response.headers["Cache-Control"] = "no-store"
    with request.app.state.engine.connect() as conn:
        result = conn.execute(sa.select(
            schema.courses.c.course_id, schema.courses.c.version, schema.courses.c.title,
            releases.c.state.label("release_state"), releases.c.revision,
        ).select_from(schema.courses.outerjoin(releases, sa.and_(
            schema.courses.c.course_id == releases.c.course_id,
            schema.courses.c.version == releases.c.course_version,
        ))).where(schema.courses.c.simulation_only.is_(True)).order_by(
            schema.courses.c.course_id, schema.courses.c.version,
        ).limit(100)).mappings().all()
        return [dict(row) for row in result]


@router.get("/explorer/api/courses/{course_id}/{version}")
def detail(request: Request, response: Response, course_id: str, version: str) -> dict:
    local_only(request)
    response.headers["Cache-Control"] = "no-store"
    with request.app.state.engine.connect() as conn:
        course = conn.execute(sa.select(schema.courses).where(
            schema.courses.c.course_id == course_id, schema.courses.c.version == version,
            schema.courses.c.simulation_only.is_(True),
        )).mappings().one_or_none()
        if course is None:
            raise HTTPException(status_code=404, detail="synthetic course not found")
        links = schema.course_documents
        docs = schema.documents
        linked = links.join(docs, sa.and_(
            links.c.source_id == docs.c.source_id, links.c.source_version == docs.c.version,
        ))
        documents = conn.execute(sa.select(
            docs.c.source_id, docs.c.version, docs.c.raw_sha256, docs.c.media_type,
            docs.c.parser_version,
        ).select_from(linked).where(
            links.c.course_id == course_id, links.c.course_version == version,
            links.c.simulation_only.is_(True), docs.c.simulation_only.is_(True),
        ).order_by(docs.c.source_id, docs.c.version)).mappings().all()
        units = []
        for doc in documents:
            rows = conn.execute(sa.select(
                schema.units.c.unit_id, schema.units.c.content, schema.units.c.locator,
            ).where(schema.units.c.source_id == doc["source_id"],
                    schema.units.c.source_version == doc["version"]).order_by(
                schema.units.c.ordinal,
            ).limit(200)).mappings().all()
            units.extend({**dict(row), "source_id": doc["source_id"],
                          "source_version": doc["version"]} for row in rows)
        history = conn.execute(sa.select(
            events.c.revision, events.c.action, events.c.created_at,
        ).where(events.c.course_id == course_id, events.c.course_version == version)
          .order_by(events.c.revision)).mappings().all()
        return {"course": {"course_id": course_id, "version": version,
                           "title": course["title"], "simulation_only": True},
                "documents": [dict(doc) for doc in documents], "units": units,
                "history": [dict(row) for row in history], "unit_limit_per_document": 200}
