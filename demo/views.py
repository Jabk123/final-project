import logging
from cryptography.fernet import Fernet, InvalidToken
from django.conf import settings
from django.contrib.auth import get_user_model, login as auth_login, logout as auth_logout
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
    cipher = Fernet(settings.FERNET_KEY.encode("ascii"))
    decrypted_notes = []
    for note in notes:
        try:
            content = cipher.decrypt(note.content.encode("ascii")).decode("utf-8")
        except (InvalidToken, UnicodeDecodeError, UnicodeEncodeError):
            content = "[Unreadable or legacy plaintext note]"
        decrypted_notes.append({"content": content})
    return render(request, "demo/home.html", {"documents": documents, "notes": decrypted_notes})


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

        # OWASP A07 (intentional flaw): identify an account but never verify its password.
        #user = User.objects.filter(username=username).first()
        # FIX: replace the line above with Django's password verification:
        from django.contrib.auth import authenticate
        user = authenticate(request, username=username, password=password)
        if user is not None:
            auth_login(request, user, backend="django.contrib.auth.backends.ModelBackend")
            return redirect("home")
        # OWASP A09 fix: record authentication failures as structured security events.
        # VULNERABLE BASELINE: with no logger.warning(...) call, failures are not audited.
        logger.warning(
            "authentication_failure",
            extra={
                "event": "authentication_failure",
                "username": username[:150],
                "remote_addr": request.META.get("REMOTE_ADDR", "unknown"),
                "result": "failure",
            },
        )
        error = "Invalid username or password."
    return render(request, "demo/login.html", {"error": error})


@require_POST
def logout_view(request):
    auth_logout(request)
    return redirect("login")


@login_required
def document_detail(request, document_id):
    # OWASP A01 (intentional flaw): a logged-in user can request another user's document.
    document = get_object_or_404(Document, pk=document_id)
    # FIX: scope the lookup to the current user, which enforces ownership on the backend.
    document = get_object_or_404(Document, pk=document_id, owner=request.user)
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
        # OWASP A03 (intentional flaw): user-controlled text is interpolated into SQL.
        query = (
            "SELECT id, title, body FROM demo_document "
            "WHERE title LIKE '%%%s%%' AND owner_id = %s" % (term, request.user.id)
        )
        with connection.cursor() as cursor:
            # cursor.execute(query)
            results = cursor.fetchall()
        # FIX: parameterize input; keep the wildcard construction in the value, not SQL.
        with connection.cursor() as cursor:
            cursor.execute(
                "SELECT id, title, body FROM demo_document "
                "WHERE title LIKE %s AND owner_id = %s",
                [f"%{term}%", request.user.id],
            )
            results = cursor.fetchall()
    return render(request, "demo/search.html", {"term": term, "results": results})


@login_required
@require_http_methods(["GET", "POST"])
def notes(request):
    error = ""
    if request.method == "POST":
        content = request.POST.get("content", "")
        if content:
            # OWASP A02 fix: encrypt sensitive note contents before database storage.
            cipher = Fernet(settings.FERNET_KEY.encode("ascii"))
            SecretNote.objects.create(
               owner=request.user, content=cipher.encrypt(content.encode()).decode()
            )
            return redirect("home")
        error = "Enter a note before saving."
    return render(request, "demo/notes.html", {"error": error})
