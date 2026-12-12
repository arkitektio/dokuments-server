from typing import cast

import strawberry
from kante.types import Info
from koherent import trash

from core import models, types


@strawberry.input
class CreateDatasetInput:
    name: str


@strawberry.input
class DeleteDatasetInput:
    id: strawberry.ID


@strawberry.input
class PinDatasetInput:
    id: strawberry.ID
    pin: bool


def pin_dataset(
    info: Info,
    input: PinDatasetInput,
) -> types.Dataset:
    raise NotImplementedError("TODO")


@strawberry.input()
class ChangeDatasetInput(CreateDatasetInput):
    id: strawberry.ID


@strawberry.input()
class RevertInput:
    id: strawberry.ID
    history_id: strawberry.ID


def create_dataset(
    info: Info,
    input: CreateDatasetInput,
) -> types.Dataset:
    view = models.Dataset.objects.create(
        name=input.name, creator=info.context.request.user
    )
    return cast(types.Dataset, view)


def delete_dataset(
    info: Info,
    input: DeleteDatasetInput,
) -> strawberry.ID:
    trash.trash(
        models.Dataset.objects.get(
            id=input.id, organization=info.context.request.organization
        )
    )
    return input.id


def update_dataset(
    info: Info,
    input: ChangeDatasetInput,
) -> types.Dataset:
    view = models.Dataset.objects.get(
        id=input.id,
    )
    view.name = input.name
    view.save()
    return view
