import strawberry
from kante.types import Info
from koherent.utils import get_or_create_task

from core import lifecycle, models, scalars, types
from core.mutations.file import organization_store
from core.ocr.inputs import OCRPageResultInput


@strawberry.input()
class CreatePageInput:
    image: scalars.FileLike
    index: int
    document: strawberry.ID
    ocr_result: OCRPageResultInput
    content: str | None = None


def create_page(
    info: Info,
    input: CreatePageInput,
) -> types.Page:
    document = models.Document.objects.get(
        id=input.document, file__organization=info.context.request.organization
    )
    lifecycle.refuse_archived(document)
    page = models.Page.objects.create(
        index=input.index,
        document=document,
        image=organization_store(info, str(input.image)),
        ocr_result=strawberry.asdict(input.ocr_result),
        content=input.content,
        created_through=get_or_create_task(),
    )

    return page
