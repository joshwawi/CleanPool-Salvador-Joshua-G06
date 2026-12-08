from io import BytesIO

from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase
from django.urls import reverse
from PIL import Image

from .models import User


class ProfilePhotoStorageTests(TestCase):
    def test_uploaded_photo_is_served_to_its_owner_only(self):
        owner = User.objects.create_user("photo@test.com", "StrongPass!234", full_name="Photo Owner")
        other = User.objects.create_user("other@test.com", "StrongPass!234", full_name="Other User")
        png = BytesIO()
        Image.new("RGB", (4, 4), "red").save(png, "PNG")

        self.client.force_login(owner)
        self.client.post(reverse("accounts:profile_edit"), {
            "full_name": owner.full_name, "email": owner.email, "phone": "",
            "profile_photo": SimpleUploadedFile("me.png", png.getvalue(), content_type="image/png"),
        })
        owner.refresh_from_db()
        response = self.client.get(owner.profile_photo.url)
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response["Content-Type"], "image/png")
        self.assertEqual(response.content, png.getvalue())

        self.client.force_login(other)
        self.assertEqual(self.client.get(owner.profile_photo.url).status_code, 404)
