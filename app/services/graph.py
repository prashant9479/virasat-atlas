"""An evidence-backed knowledge graph of the archive.

Nodes are sites, periods, types, states, themes and approved claims. Every edge carries an evidence
status so a viewer can tell a recorded fact from a reviewed claim from a computed relationship:

    site record               a field on the site's own record (period, type, state, theme)
    approved claim            a reviewed, source-linked claim attached to the site
    computed from coordinates two sites within NEAR_KM of each other (nothing is asserted by a source)
"""
import math

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.site import Site
from app.services import claims
from app.utils.states import state_key

NEAR_KM = 30
NEAR_PER_SITE = 2
MAX_SITES = 300


def _km(a: Site, b: Site) -> float:
    dx = (b.lng - a.lng) * 111.32 * math.cos(math.radians((a.lat + b.lat) / 2))
    return math.hypot(dx, (b.lat - a.lat) * 111.32)


async def build(db: AsyncSession, state: str | None = None, limit: int = 150) -> dict:
    stmt = select(Site).order_by(Site.unesco.desc(), Site.name).limit(max(1, min(limit, MAX_SITES)))
    if key := state_key(state):
        stmt = stmt.where(Site.state.ilike(key))
    sites = (await db.scalars(stmt)).all()
    nodes: dict[str, dict] = {}
    edges: list[dict] = []

    def node(node_id: str, label: str, kind: str, **extra) -> str:
        nodes.setdefault(node_id, {"id": node_id, "label": label, "kind": kind, **extra})
        return node_id

    def edge(source: str, target: str, relation: str, evidence: str) -> None:
        edges.append({"source": source, "target": target, "relation": relation, "evidence": evidence})

    for site in sites:
        sid = node(f"site:{site.id}", site.name, "site", type=site.site_type, state=site.state, unesco=site.unesco,
                   url=f"/index.html?site={site.id}")
        edge(sid, node(f"type:{site.site_type}", site.site_type.replace("-", " "), "type"), "is a", "site record")
        if site.state:
            edge(sid, node(f"state:{site.state}", site.state, "state"), "located in", "site record")
        if site.era:
            edge(sid, node(f"era:{site.era}", site.era, "era"), "dated to", "site record")
        for theme in site.themes or []:
            edge(sid, node(f"theme:{theme}", str(theme).replace("-", " "), "theme"), "associated with", "site record")

    # Each site is linked to its nearest neighbours, so the map's geography shows up in the graph.
    pairs: dict[frozenset, tuple[Site, Site, float]] = {}
    for site in sites:
        close = sorted(((_km(site, other), other) for other in sites if other.id != site.id), key=lambda item: item[0])
        for distance, other in close[:NEAR_PER_SITE]:
            if distance <= NEAR_KM:
                pairs[frozenset((site.id, other.id))] = (site, other, distance)
    for site, other, distance in pairs.values():
        edge(f"site:{site.id}", f"site:{other.id}", f"about {round(distance)} km from", "computed from coordinates")

    site_ids = {site.id for site in sites}
    for claim, site_name, _kind, _source, _rights in (await db.execute(claims.public_claims().limit(500))).all():
        if claim.site_id in site_ids:
            cid = node(f"claim:{claim.id}", claim.statement[:60] + ("…" if len(claim.statement) > 60 else ""), "claim",
                       text=claim.statement, classification=claim.classification, url=f"/claim.html?id={claim.id}")
            edge(cid, f"site:{claim.site_id}", "evidence for", "approved claim")
    counts = {kind: sum(1 for n in nodes.values() if n["kind"] == kind) for kind in
              ("site", "era", "type", "state", "theme", "claim")}
    return {"nodes": list(nodes.values()), "edges": edges, "counts": counts, "edge_count": len(edges)}
