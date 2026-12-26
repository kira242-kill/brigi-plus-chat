"""Tests fonctionnels du centre de notifications et des statuts Brigi + Chat."""

import io
import tempfile
from datetime import timedelta

from PIL import Image

from django.contrib.auth import get_user_model
from django.core.files.uploadedfile import SimpleUploadedFile
from django.core.management import call_command
from django.test import TestCase, override_settings
from django.urls import reverse
from django.utils import timezone

from unittest.mock import patch
from django.core.files.storage import FileSystemStorage

from .models import Notification, Profile, Status
from .views import MAX_STATUS_IMAGE_SIZE, validate_status_media

User = get_user_model()


def make_png_file(name="test.png"):
    """Construit une vraie petite image PNG pour les tests."""
    buffer = io.BytesIO()
    Image.new("RGB", (2, 2), color=(30, 100, 180)).save(buffer, format="PNG")
    return SimpleUploadedFile(name, buffer.getvalue(), content_type="image/png")


class NotificationCenterTests(TestCase):

    def setUp(self):
        self.recipient = User.objects.create_user(
            username="notification_recipient",
            password="TestPassword123!"
        )
        self.actor = User.objects.create_user(
            username="notification_actor",
            password="TestPassword123!"
        )
        Profile.objects.get_or_create(user=self.recipient)
        Profile.objects.get_or_create(user=self.actor)
        self.client.force_login(self.recipient)

    def make_notification(self, recipient=None, actor=None, is_read=False):
        return Notification.objects.create(
            recipient=recipient or self.recipient,
            actor=actor or self.actor,
            notification_type="follow",
            message="Un utilisateur a commencé à te suivre.",
            is_read=is_read,
        )

    def test_opening_notification_page_does_not_mark_unread_as_read(self):
        notification = self.make_notification()

        response = self.client.get(reverse("notifications"))

        self.assertEqual(response.status_code, 200)
        notification.refresh_from_db()
        self.assertFalse(notification.is_read)

    def test_notification_center_paginates_twenty_items(self):
        for _ in range(23):
            self.make_notification()

        first_page = self.client.get(reverse("notifications"))
        second_page = self.client.get(reverse("notifications") + "?page=2")

        self.assertEqual(first_page.status_code, 200)
        self.assertEqual(len(first_page.context["notifications"]), 20)
        self.assertEqual(second_page.status_code, 200)
        self.assertEqual(len(second_page.context["notifications"]), 3)

    def test_open_notification_requires_post(self):
        notification = self.make_notification()

        response = self.client.get(
            reverse("open_notification", kwargs={"notification_id": notification.id})
        )

        self.assertEqual(response.status_code, 405)
        notification.refresh_from_db()
        self.assertFalse(notification.is_read)

    def test_post_open_marks_only_selected_notification_as_read(self):
        selected = self.make_notification()
        other = self.make_notification()

        response = self.client.post(
            reverse("open_notification", kwargs={"notification_id": selected.id}),
            {"page": "1"},
        )

        self.assertEqual(response.status_code, 302)
        selected.refresh_from_db()
        other.refresh_from_db()
        self.assertTrue(selected.is_read)
        self.assertFalse(other.is_read)

    def test_user_cannot_open_another_users_notification(self):
        foreign_notification = self.make_notification(
            recipient=self.actor,
            actor=self.recipient,
        )

        response = self.client.post(
            reverse("open_notification", kwargs={"notification_id": foreign_notification.id}),
            {"page": "1"},
        )

        self.assertEqual(response.status_code, 404)
        foreign_notification.refresh_from_db()
        self.assertFalse(foreign_notification.is_read)

    def test_mark_all_read_only_changes_current_users_notifications(self):
        own_unread = self.make_notification()
        own_read = self.make_notification(is_read=True)
        foreign_unread = self.make_notification(
            recipient=self.actor,
            actor=self.recipient,
        )

        response = self.client.post(reverse("mark_all_notifications_read"))

        self.assertEqual(response.status_code, 302)
        own_unread.refresh_from_db()
        own_read.refresh_from_db()
        foreign_unread.refresh_from_db()
        self.assertTrue(own_unread.is_read)
        self.assertTrue(own_read.is_read)
        self.assertFalse(foreign_unread.is_read)


class StatusRulesTests(TestCase):

    def setUp(self):
        self.temp_media = tempfile.TemporaryDirectory()
        self.media_override = override_settings(MEDIA_ROOT=self.temp_media.name)
        self.media_override.enable()
        self.addCleanup(self._cleanup_media)

                # Utilise un stockage local temporaire pendant les tests.
        # Aucun média de test ne sera envoyé sur Cloudinary.
        self.test_storage = FileSystemStorage(
            location=self.temp_media.name
        )

        self.storage_patch = patch.object(
            Status._meta.get_field("media"),
            "storage",
            self.test_storage
        )

        self.storage_patch.start()
        self.addCleanup(self.storage_patch.stop)

        self.user = User.objects.create_user(
            username="status_owner",
            password="TestPassword123!"
        )
        Profile.objects.get_or_create(user=self.user)
        self.client.force_login(self.user)

    def _cleanup_media(self):
        self.media_override.disable()
        self.temp_media.cleanup()


    def test_status_accepts_two_hundred_characters(self):
        response = self.client.post(
            reverse("create_status"),
            {
                "text": "x" * 200,
                "media": make_png_file(),
            },
        )

        self.assertEqual(response.status_code, 302)
        status = Status.objects.get(user=self.user)
        self.assertEqual(status.text, "x" * 200)
        self.assertTrue(status.media)

    def test_status_rejects_more_than_two_hundred_characters(self):
        response = self.client.post(
            reverse("create_status"),
            {
                "text": "x" * 201,
                "media": make_png_file(),
            },
        )

        self.assertEqual(response.status_code, 302)
        self.assertFalse(Status.objects.filter(user=self.user).exists())

    def test_status_accepts_valid_png(self):
        response = self.client.post(
            reverse("create_status"),
            {
                "text": "Photo de test",
                "media": make_png_file(),
            },
        )

        self.assertEqual(response.status_code, 302)
        status = Status.objects.get(user=self.user)
        self.assertTrue(status.media)
        self.assertTrue(status.media.storage.exists(status.media.name))

    def test_status_rejects_mp4_video(self):
        # Les stories acceptent uniquement les images.
        video = SimpleUploadedFile(
            "clip.mp4",
            b"\x00\x00\x00\x18ftypisom",
            content_type="video/mp4",
        )

        response = self.client.post(
            reverse("create_status"),
            {"text": "Video de test", "media": video},
        )

        self.assertEqual(response.status_code, 302)
        self.assertFalse(Status.objects.filter(user=self.user).exists())


    def test_status_rejects_video_with_invalid_signature(self):
        video = SimpleUploadedFile(
            "faux.mp4",
            b"ceci n'est pas un conteneur video",
            content_type="video/mp4",
        )

        response = self.client.post(
            reverse("create_status"),
            {"text": "Vidéo invalide", "media": video},
        )

        self.assertEqual(response.status_code, 302)
        self.assertFalse(Status.objects.filter(user=self.user).exists())

    def test_status_rejects_fake_png_content(self):
        fake_image = SimpleUploadedFile(
            "faux.png",
            b"ceci n'est pas une image PNG",
            content_type="image/png",
        )

        response = self.client.post(
            reverse("create_status"),
            {"text": "Image invalide", "media": fake_image},
        )

        self.assertEqual(response.status_code, 302)
        self.assertFalse(Status.objects.filter(user=self.user).exists())

    def test_status_rejects_image_over_two_megabytes(self):
        oversized_image = SimpleUploadedFile(
            "trop_grande.jpg",
            b"0" * (MAX_STATUS_IMAGE_SIZE + 1),
            content_type="image/jpeg",
        )

        response = self.client.post(
            reverse("create_status"),
            {"text": "Image trop grande", "media": oversized_image},
        )

        self.assertEqual(response.status_code, 302)
        self.assertFalse(Status.objects.filter(user=self.user).exists())

    def test_cleanup_command_deletes_expired_status_and_file(self):
        status = Status.objects.create(
            user=self.user,
            text="Statut expiré",
            media=make_png_file("expire.png"),
            expires_at=timezone.now() - timedelta(minutes=1),
        )
        media_name = status.media.name
        storage = status.media.storage
        self.assertTrue(storage.exists(media_name))

        call_command("cleanup_expired_statuses", verbosity=0)

        self.assertFalse(Status.objects.filter(pk=status.pk).exists())
        self.assertFalse(storage.exists(media_name))

    def test_cleanup_dry_run_keeps_expired_status_and_file(self):
        status = Status.objects.create(
            user=self.user,
            text="Statut expiré conservé en simulation",
            media=make_png_file("dry_run.png"),
            expires_at=timezone.now() - timedelta(minutes=1),
        )
        media_name = status.media.name
        storage = status.media.storage

        call_command("cleanup_expired_statuses", dry_run=True, verbosity=0)

        self.assertTrue(Status.objects.filter(pk=status.pk).exists())
        self.assertTrue(storage.exists(media_name))

    def test_new_status_expires_after_approximately_twenty_four_hours(self):
        before = timezone.now()
        status = Status.objects.create(user=self.user, text="24 heures")
        after = timezone.now()

        lower_bound = status.created_at + timedelta(hours=24) - timedelta(seconds=2)
        upper_bound = status.created_at + timedelta(hours=24) + timedelta(seconds=2)
        self.assertLessEqual(lower_bound, status.expires_at)
        self.assertLessEqual(status.expires_at, upper_bound)
        self.assertLessEqual(before, status.created_at)
        self.assertLessEqual(status.created_at, after)
