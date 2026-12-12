"""Trash and archive for dokuments' rows (koherent), and what they mean for the stored bytes.

A trashed file keeps its bytes: they are flagged orphaned only when its trash is purged, so a
restore loses nothing. An archived file is read-only and its bytes, and its pages' images, move to
the archive tier; unarchiving moves them back.
"""

from arkitekt_datalayer import storage
from arkitekt_datalayer.models import DatalayerStore
from arkitekt_datalayer.tiers import StorageTier
from django.db import models as dj_models
from koherent import archive, trash

from core import channels, models
from core.signals import broadcast_file

#: The models a trashing or archiving reaches: a dataset holds files, a file documents, a document pages.
LIFECYCLE_MODELS = (models.Dataset, models.File, models.Document, models.Page)


def purge(row: dj_models.Model) -> None:
    """Delete ``row`` for good, and flag the stores nothing points at any more for collection."""
    stores = storage.stores_orphaned_by(row)
    row.delete()
    storage.flag_orphaned(stores)


def _stores(rows: list[dj_models.Model]) -> list[DatalayerStore]:
    """The stores ``rows`` hold: a file's bytes, a page's image."""
    found: list[DatalayerStore] = []
    for row in rows:
        if isinstance(row, models.File) and row.store is not None:
            found.append(row.store)
        elif isinstance(row, models.Page):
            found.append(row.image)
    return found


def _tier(tier: StorageTier):  # noqa: ANN202 -- a signal receiver
    def receiver(sender: type, rows: list[dj_models.Model], **kwargs: object) -> None:
        for store in _stores(rows):
            store.set_tier(tier)

    return receiver


_to_archive = _tier(StorageTier.ARCHIVE)
_to_hot = _tier(StorageTier.HOT)


def _gone(sender: type, rows: list[dj_models.Model], **kwargs: object) -> None:
    for row in rows:
        broadcast_file(channels.FileSignal(delete=row.pk), row)  # type: ignore[arg-type]


def _back(sender: type, rows: list[dj_models.Model], **kwargs: object) -> None:
    for row in rows:
        broadcast_file(channels.FileSignal(create=row.pk), row)  # type: ignore[arg-type]


def connect() -> None:
    """Register the purgers and receivers; called once the apps are ready."""
    for model in LIFECYCLE_MODELS:
        trash.register_purger(model, purge)
    for model in (models.File, models.Page):
        archive.post_archive.connect(_to_archive, sender=model, weak=False)
        archive.post_unarchive.connect(_to_hot, sender=model, weak=False)
    trash.post_trash.connect(_gone, sender=models.File, weak=False)
    trash.post_restore.connect(_back, sender=models.File, weak=False)


def contents_of(file: models.File) -> list[dj_models.Model]:
    """What archiving ``file`` takes with it: its documents and their pages."""
    documents = list(models.Document.objects.filter(file=file))
    pages = list(models.Page.objects.filter(document__in=documents))
    return [*documents, *pages]


def refuse_archived(row: dj_models.Model) -> None:
    """Refuse to add to an archived file or document."""
    if getattr(row, "archive_id", None) is not None:
        raise archive.ArchivedError(
            f"{type(row).__name__} {row.pk} is archived: unarchive it to add to it"
        )
