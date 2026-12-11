from django.contrib.auth import get_user_model
from django.test import TestCase

from .models import Document, SecretNote


class WorkspaceTests(TestCase):
    def test_failed_login_is_not_logged_in_vulnerable_baseline(self):
        with self.assertNoLogs("security", level="WARNING"):
            response = self.client.post(
                "/login/",
                {"username": "missing-user", "password": "wrong-password"},
                REMOTE_ADDR="127.0.0.1",
            )

        self.assertContains(response, "Invalid username or password.")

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

        response = self.client.post("/notes/", {"content": "sample training note"})

        self.assertRedirects(response, "/")
        note = SecretNote.objects.get()
        self.assertEqual(note.owner, user)
        self.assertEqual(note.content, "sample training note")
