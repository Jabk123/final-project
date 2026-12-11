from django.contrib.auth import get_user_model
from django.test import TestCase
from django.test.utils import override_settings
from cryptography.fernet import Fernet

from .models import Document, SecretNote


class WorkspaceTests(TestCase):
    def test_failed_login_emits_security_event(self):
        from django.test.utils import override_settings

        with override_settings(
            LOGGING={
                "version": 1,
                "disable_existing_loggers": False,
                "handlers": {
                    "test": {
                        "class": "logging.StreamHandler",
                    },
                },
                "loggers": {
                    "security": {
                        "handlers": ["test"],
                        "level": "WARNING",
                        "propagate": False,
                    },
                },
            }
        ):
            with self.assertLogs("security", level="WARNING") as logs:
                response = self.client.post(
                    "/login/",
                    {"username": "missing-user", "password": "wrong-password"},
                    REMOTE_ADDR="127.0.0.1",
                )

        self.assertContains(response, "Invalid username or password.")
        self.assertIn("authentication_failure", "\n".join(logs.output))

    def test_non_loopback_request_is_rejected(self):
        response = self.client.get("/", REMOTE_ADDR="192.0.2.10")

        self.assertEqual(response.status_code, 404)

    def test_registration_document_creation_and_search(self):
        response = self.client.post(
            "/register/",
            {"username": "writer", "password": "training-password"},
        )
        self.assertRedirects(response, "/")

        response = self.client.post(
            "/",
            {"title": "Project plan", "body": "Draft the first milestone."},
        )
        self.assertRedirects(response, "/")
        document = Document.objects.get(title="Project plan")
        self.assertEqual(document.owner.username, "writer")

        response = self.client.post("/search/", {"term": "Project"})
        self.assertContains(response, "Project plan")

    def test_private_note_is_saved_for_authenticated_user(self):
        user = get_user_model().objects.create_user(
            username="reader", password="training-password"
        )
        self.client.force_login(user)

        key = Fernet.generate_key().decode("ascii")
        with override_settings(FERNET_KEY=key):
            post_response = self.client.post("/notes/", {"content": "sample training note"})
            get_response = self.client.get("/")

        self.assertRedirects(post_response, "/")
        self.assertContains(get_response, "sample training note")
        note = SecretNote.objects.get()
        self.assertEqual(note.owner, user)
        cipher = Fernet(key.encode("ascii"))
        self.assertEqual(
            cipher.decrypt(note.content.encode("ascii")).decode("utf-8"),
            "sample training note",
        )
