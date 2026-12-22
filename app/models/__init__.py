"""ORM models. Importing this package registers every table on Base.metadata."""
from app.models.archive import ArchiveClaim, ArchiveDecision, ArchiveDocument, ArchiveSourceUnit
from app.models.entry import Entry
from app.models.entry_image import EntryImage  # noqa: F401
from app.models.site import Site
from app.models.user import User
from app.models.pipeline import AIBudget, AIJob, LandmarkAsset
from app.models.contribution import PhotoContribution  # noqa: F401
from app.models.site_submission import SiteSubmission  # noqa: F401

__all__ = ["ArchiveClaim", "ArchiveDecision", "ArchiveDocument", "ArchiveSourceUnit", "Entry", "Site", "SiteSubmission", "User"]
