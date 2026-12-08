import mimetypes
from urllib.parse import quote

from django.conf import settings
from django.core.files.base import ContentFile
from django.core.files.storage import Storage
from django.utils.deconstruct import deconstructible


@deconstructible
class DatabaseStorage(Storage):
    """Keep uploads in PostgreSQL so they survive restarts on hosts with a temporary disk."""

    @staticmethod
    def _files():
        from .models import StoredFile  # imported late: storage is loaded before the app registry is ready

        return StoredFile.objects

    def _open(self, name, mode="rb"):
        return ContentFile(bytes(self._files().get(name=name).content), name=name)

    def _save(self, name, content):
        name = name.replace("\\", "/")
        content.seek(0)
        content_type = mimetypes.guess_type(name)[0] or "application/octet-stream"
        self._files().create(name=name, content=content.read(), content_type=content_type)
        return name

    def exists(self, name):
        return self._files().filter(name=name).exists()

    def delete(self, name):
        self._files().filter(name=name).delete()

    def size(self, name):
        return len(self._files().get(name=name).content)

    def url(self, name):
        return settings.MEDIA_URL + quote(name)
