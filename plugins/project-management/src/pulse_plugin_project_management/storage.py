from django.conf import settings
from django.core.files.storage import FileSystemStorage


class PrivateEvidenceStorage(FileSystemStorage):
    """Private local development storage with no public URL implementation."""

    def __init__(self, location=None, **kwargs):
        root = location or settings.PROJECT_MANAGEMENT_PRIVATE_STORAGE_ROOT
        super().__init__(location=str(root), base_url=None, **kwargs)

    def url(self, name):
        raise ValueError("Private Project Management evidence has no public URL.")


private_evidence_storage = PrivateEvidenceStorage()
