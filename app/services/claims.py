"""Claim validation and authoritative publication queries."""
import uuid

from fastapi import HTTPException
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.archive import ArchiveClaim, ArchiveDecision, ArchiveDocument, ArchiveSourceUnit
from app.models.site import Site
from app.schemas.archive import ClaimText, PublicClaimOut

FEATURE_SITE = {
    "courtyard": "Jama Masjid, Ahmedabad", "entrance": "Jama Masjid, Ahmedabad",
    "prayer-hall": "Jama Masjid, Ahmedabad", "citadel-gate": "Bhadra Fort",
    "lattice-window": "Sidi Saiyyed Mosque",
}


async def validate_evidence(
    db: AsyncSession, document_id: uuid.UUID, number: int, data: ClaimText
) -> None:
    unit = await db.get(ArchiveSourceUnit, (document_id, number))
    if unit is None:
        raise HTTPException(404, "Extracted source unit not found.")
    if data.excerpt not in unit.text:
        raise HTTPException(422, "The excerpt must appear exactly in the selected source unit.")
    site = await db.get(Site, data.site_id)
    if site is None:
        raise HTTPException(404, "Heritage site not found.")
    if data.feature and FEATURE_SITE[data.feature] != site.name:
        raise HTTPException(422, "The selected 3D feature belongs to a different site.")


def record_decision(
    db: AsyncSession, claim: ArchiveClaim, actor_id: uuid.UUID, note: str | None = None
) -> None:
    db.add(ArchiveDecision(
        claim_id=claim.id, revision=claim.revision, actor_id=actor_id,
        site_id=claim.site_id, feature=claim.feature, statement=claim.statement, excerpt=claim.excerpt,
        status=claim.status, public_original=claim.public_original, note=note,
        classification=claim.classification, field_kind=claim.field_kind,
    ))


def public_claims():
    return (
        select(ArchiveClaim, Site.name, ArchiveSourceUnit.kind, ArchiveDocument.source, ArchiveDocument.rights)
        .join(Site, Site.id == ArchiveClaim.site_id)
        .join(ArchiveSourceUnit, (ArchiveSourceUnit.document_id == ArchiveClaim.document_id)
              & (ArchiveSourceUnit.number == ArchiveClaim.unit_number))
        .join(ArchiveDocument, ArchiveDocument.id == ArchiveClaim.document_id)
        .where(ArchiveClaim.status == "approved")
    )


def public_output(row) -> PublicClaimOut:
    claim, site_name, kind, source, rights = row
    return PublicClaimOut(
        id=claim.id, site_id=claim.site_id, site_name=site_name, statement=claim.statement, feature=claim.feature,
        unit_kind=kind, unit_number=claim.unit_number, source=source if claim.public_original else None,
        rights=rights if claim.public_original else None, excerpt=claim.excerpt if claim.public_original else None,
        original_url=f"/api/v1/claims/{claim.id}/original" if claim.public_original else None,
        classification=claim.classification, field_kind=claim.field_kind,
    )
