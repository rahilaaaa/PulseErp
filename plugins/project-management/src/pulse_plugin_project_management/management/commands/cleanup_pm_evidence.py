from datetime import timedelta

from django.core.management.base import BaseCommand
from django.utils import timezone

from pulse_plugin_project_management.models import TaskSubmissionAttachment
from pulse_plugin_project_management.storage import private_evidence_storage


class Command(BaseCommand):
    help = "Remove unreferenced private Project Management evidence older than seven days."

    def handle(self, *args, **options):
        cutoff = timezone.now() - timedelta(days=7)
        referenced = set(
            TaskSubmissionAttachment.objects.values_list("file", flat=True)
        )
        removed = 0
        storage = private_evidence_storage
        try:
            directories = [""]
            while directories:
                directory = directories.pop()
                subdirs, files = storage.listdir(directory)
                directories.extend(
                    f"{directory}/{name}".strip("/") for name in subdirs
                )
                for filename in files:
                    key = f"{directory}/{filename}".strip("/")
                    if key in referenced:
                        continue
                    modified = storage.get_modified_time(key)
                    if modified < cutoff:
                        storage.delete(key)
                        removed += 1
        except NotImplementedError as exc:
            self.stderr.write(self.style.ERROR(f"Storage does not support safe listing: {exc}"))
            return
        self.stdout.write(self.style.SUCCESS(f"Removed {removed} unreferenced private evidence files."))
