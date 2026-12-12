"""Trash and archive as mutations: restore and purge a trashing, archive and unarchive a file."""

from typing import cast

import strawberry
from kante.types import Info
from koherent import archive
from koherent.models import Archive as ArchiveModel
from koherent.models import Trash as TrashModel
from koherent.strawberry import make_purge, make_restore

from core import lifecycle, models, types


def _same_organization(info: Info, found: TrashModel) -> None:
    """The trashing is the caller's organization's: ``trash_of`` already found it there."""


#: Restore: whoever may delete (an editor), within the organization.
restore_trash = make_restore(_same_organization)
#: Purge: the mutation asks for the admin role.
purge_trash = make_purge(_same_organization)


def trashes(info: Info) -> list[TrashModel]:
    """The organization's trashings, newest first."""
    return list(
        TrashModel.objects.filter(organization=info.context.request.organization)
    )


def archives(info: Info) -> list[ArchiveModel]:
    """The organization's archivings, newest first; unarchived ones too, stamped."""
    return list(
        ArchiveModel.objects.filter(organization=info.context.request.organization)
    )


@strawberry.input(
    description="Archive a file: read-only and out of lists until unarchived; its bytes go cold"
)
class ArchiveFileInput:
    id: strawberry.ID
    reason: str | None = strawberry.field(
        default=None, description="Why: the paperwork is done, kept for the record, ..."
    )


def archive_file(info: Info, input: ArchiveFileInput) -> types.File:
    """Archive the file with its documents and pages; their stores move to the archive tier."""
    file = models.File.objects.get(
        id=input.id, organization=info.context.request.organization
    )
    archive.archive(file, lifecycle.contents_of(file), reason=input.reason or "")
    return cast(types.File, file)


@strawberry.input(description="Unarchive a file: writable and listed again")
class UnarchiveFileInput:
    id: strawberry.ID


def unarchive_file(info: Info, input: UnarchiveFileInput) -> types.File:
    """Unarchive the file's archiving; its stores move back to the hot tier."""
    file = models.File.objects.get(
        id=input.id, organization=info.context.request.organization
    )
    if file.archive_id is None:  # pyright: ignore[reportAttributeAccessIssue]
        raise ValueError(f"File {file.pk} is not archived")
    archive.unarchive(ArchiveModel.objects.get(pk=file.archive_id))  # pyright: ignore[reportAttributeAccessIssue]
    file.refresh_from_db()
    return cast(types.File, file)
