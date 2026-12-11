import logging

from cryptography.fernet import Fernet
from django.conf import settings
from django.contrib.auth import (
    authenticate,
    get_user_model,
    login as auth_login,
    logout as auth_logout,
)
from django.contrib.auth.decorators import login_required
from django.db import connection
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_http_methods, require_POST

from .models import Document, SecretNote

logger = logging.getLogger("security")
User = get_user_model()


@require_http_methods(["GET", "POST"])
def home(request):
    if not request.user.is_authenticated:
        return redirect("login")
    if request.method == "POST":
        title = request.POST.get("title", "").strip()
        body = request.POST.get("body", "")
        if title and body:
            Document.objects.create(owner=request.user, title=title[:120], body=body)
            return redirect("home")
    documents = Document.objects.filter(owner=request.user).order_by("-created_at")
    notes = SecretNote.objects.filter(owner=request.user).order_by("-created_at")
    return render(request, "demo/home.html", {"documents": documents, "notes": notes})


@require_http_methods(["GET", "POST"])
def register(request):
    error = ""
    if request.method == "POST":
        username = request.POST.get("username", "").strip()
        password = request.POST.get("password", "")
        if not username or not password or User.objects.filter(username=username).exists():
            error = "Choose a non-empty, unused username and password."
        else:
            user = User.objects.create_user(username=username, password=password)
            auth_login(request, user, backend="django.contrib.auth.backends.ModelBackend")
            return redirect("home")
    return render(request, "demo/register.html", {"error": error})


@require_http_methods(["GET", "POST"])
def login_view(request):
    error = ""
    if request.method == "POST":
        username = request.POST.get("username", "")
        password = request.POST.get("password", "")

        # FLAW A07: Usernames are accepted without password verification.
        user = User.objects.filter(username=username).first()
        #
        # FIX A07:
        # user = authenticate(request, username=username, password=password)
        if user is not None:
            auth_login(request, user, backend="django.contrib.auth.backends.ModelBackend")
            return redirect("home")

        # FLAW A09: Failed authentication attempts are not logged.
        #
        # FIX A09:
        # logger.warning(
        #     "authentication_failure",
        #     extra={
        #         "event": "authentication_failure",
        #         "username": username[:150],
        #         "remote_addr": request.META.get("REMOTE_ADDR", "unknown"),
        #         "result": "failure",
        #     },
        # )
        error = "Invalid username or password."
    return render(request, "demo/login.html", {"error": error})


@require_POST
def logout_view(request):
    auth_logout(request)
    return redirect("login")


@login_required
def document_detail(request, document_id):
    # FLAW A01: The document is loaded without checking ownership.
    document = get_object_or_404(Document, pk=document_id)
    #
    # FIX A01:
    # document = get_object_or_404(Document, pk=document_id, owner=request.user)
    if request.method == "POST":
        document.title = request.POST.get("title", document.title)[:120]
        document.body = request.POST.get("body", document.body)
        document.save(update_fields=["title", "body"])
        return redirect("home")
    return render(request, "demo/document.html", {"document": document})


@login_required
@require_http_methods(["GET", "POST"])
def search(request):
    term = request.POST.get("term", "") if request.method == "POST" else ""
    results = []
    if request.method == "POST":
        # FLAW A03: Search input is interpolated directly into SQL.
        query = (
            "SELECT id, title, body FROM demo_document "
            "WHERE title LIKE '%%%s%%' AND owner_id = %s" % (term, request.user.id)
        )
        with connection.cursor() as cursor:
            cursor.execute(query)
            results = cursor.fetchall()
        #
        # FIX A03:
        # with connection.cursor() as cursor:
        #     cursor.execute(
        #         "SELECT id, title, body FROM demo_document "
        #         "WHERE title LIKE %s AND owner_id = %s",
        #         [f"%{term}%", request.user.id],
        #     )
        #     results = cursor.fetchall()
    return render(request, "demo/search.html", {"term": term, "results": results})


@login_required
@require_http_methods(["GET", "POST"])
def notes(request):
    error = ""
    if request.method == "POST":
        content = request.POST.get("content", "")
        if content:
            # FLAW A02: Note content is stored in plaintext.
            SecretNote.objects.create(owner=request.user, content=content)
            #
            # FIX A02:
            # cipher = Fernet(settings.FERNET_KEY.encode("ascii"))
            # SecretNote.objects.create(
            #     owner=request.user,
            #     content=cipher.encrypt(content.encode("utf-8")).decode("ascii"),
            # )
            return redirect("home")
        error = "Enter a note before saving."
    return render(request, "demo/notes.html", {"error": error})
