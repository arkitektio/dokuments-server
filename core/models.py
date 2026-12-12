from authentikate.models import Organization
from django.contrib.auth import get_user_model
from django.contrib.auth.base_user import AbstractBaseUser
from django.db import models
from koherent.archive import Archivable
from koherent.fields import ProvenanceField
from koherent.trash import HidesTrash, Trashable, UniqueLive
from taggit.managers import TaggableManager


def created_through() -> models.ForeignKey:
    """The task (koherent's) an object was created through, if a workflow created it: what
    ``shareWorkflow`` and the ``createdUnder`` filters read."""
    return models.ForeignKey(
        "koherent.Task",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="created_%(class)ss",
        help_text="The task this object was created through, if any",
    )


class DatasetManager(HidesTrash, models.Manager):
    def get_current_default_for_user_and_organization(
        self, user: AbstractBaseUser, organization: Organization
    ) -> "Dataset":
        potential = self.filter(
            creator=user, organization=organization, is_default=True
        ).first()
        if not potential:
            return self.create(
                creator=user, organization=organization, name="Default", is_default=True
            )

        return potential


class Dataset(Trashable, Archivable):
    """
    A dataset is a collection of data files and metadata files.
    It mimics the concept of a folder in a file system and is the top level
    object in the data model.

    """

    creator = models.ForeignKey(
        get_user_model(),
        on_delete=models.CASCADE,
        related_name="created_datasets",
        help_text="The user that created the dataset",
    )
    created_at = models.DateTimeField(
        auto_now_add=True, help_text="The time the dataset was created"
    )
    parent = models.ForeignKey(
        "self", on_delete=models.CASCADE, null=True, blank=True, related_name="children"
    )
    name = models.CharField(max_length=200, help_text="The name of the dataset")
    description_two = models.CharField(
        max_length=1000,
        null=True,
        blank=True,
        help_text="The description of the dataset, this is a second description field",
    )
    organization = models.ForeignKey(Organization, on_delete=models.CASCADE)
    description = models.CharField(
        max_length=1000,
        null=True,
        blank=True,
        help_text="The description of the dataset",
    )
    pinned_by = models.ManyToManyField(
        get_user_model(),
        related_name="pinned_datasets",
        blank=True,
        help_text="The users that have pinned the dataset",
    )
    is_default = models.BooleanField(
        default=False,
        help_text="Whether the dataset is the current default dataset for the user",
    )
    provenance = ProvenanceField()
    tags = TaggableManager()

    objects = DatasetManager()

    def __str__(self) -> str:
        return super().__str__()

    class Meta(Trashable.Meta, Archivable.Meta):
        # Live rows only: a trashed dataset frees its name, and a trashed default its slot.
        constraints = [  # noqa: RUF012 -- Django Meta, read not mutated
            models.UniqueConstraint(
                fields=["creator", "is_default", "organization"],
                name="unique_default_per_creator",
                condition=models.Q(is_default=True, trash__isnull=True),
            ),
            UniqueLive("parent", "name", name="only_one_dataset_per_parent_and_name"),
        ]


class File(Trashable, Archivable):
    dataset = models.ForeignKey(
        Dataset, on_delete=models.CASCADE, null=True, blank=True, related_name="files"
    )
    store = models.ForeignKey(
        "datalayer.MediaStore",
        on_delete=models.CASCADE,
        null=True,
        blank=True,
        related_name="files",
        help_text="The stored file: a media store of the file's organization, uploaded with requestMediaUpload and finished with finishMediaUpload.",
    )
    organization = models.ForeignKey(
        Organization, on_delete=models.CASCADE, null=True, blank=True
    )
    tags = TaggableManager()
    name = models.CharField(
        max_length=1000, help_text="The name of the file", default=""
    )
    created_at = models.DateTimeField(auto_now_add=True)
    creator = models.ForeignKey(get_user_model(), on_delete=models.CASCADE, null=True)
    created_through = created_through()
    provenance = ProvenanceField()

    class Meta(Trashable.Meta, Archivable.Meta):
        """Trashed and archived with what holds it."""


class Document(Trashable, Archivable):
    file = models.ForeignKey(File, on_delete=models.CASCADE, related_name="documents")
    title = models.CharField(max_length=255, blank=True)
    processed_at = models.DateTimeField(null=True, blank=True)
    created_through = created_through()
    provenance = ProvenanceField()

    class Meta(Trashable.Meta, Archivable.Meta):
        """Trashed and archived with what holds it."""


class Page(Trashable, Archivable):
    document = models.ForeignKey(
        Document, on_delete=models.CASCADE, related_name="pages"
    )
    index = models.PositiveIntegerField()
    content = models.TextField(null=True, blank=True)
    image = models.ForeignKey(
        "datalayer.MediaStore",
        on_delete=models.CASCADE,
        related_name="pages",
        help_text="The page's image: a media store of the document's organization.",
    )
    ocr_result = models.JSONField(null=True, blank=True)
    created_through = created_through()
    # The OCR result is bulky and only ever replaced whole: history keeps the rest.
    provenance = ProvenanceField(excluded_fields=["ocr_result"])

    class Meta(Trashable.Meta, Archivable.Meta):
        """Trashed and archived with what holds it."""

    def get_text(self) -> str:
        """Concatenate recognized lines into full-page text"""
        if not self.ocr_result:
            return ""
        return "\n".join(
            [line["text"] for line in self.ocr_result.get("textlines", [])]
        )
