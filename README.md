# OWASP Top 10 2021 Local Training Lab

A small Django application for learning about five OWASP Top 10 (2021) categories. Each vulnerable behavior is implemented in the backend and its proposed fix is included as commented code next to it.

> **Local-only training software.** The app contains intentional vulnerabilities, a development-only Django secret, and no production hardening. Do not deploy it or expose it to a network. The included middleware rejects non-loopback clients, and the run command binds to `127.0.0.1`.

## Requirements and running on Windows, Linux, and macOS

Python 3.12+ and pip are required. From this directory:

1. Create and activate a virtual environment:
   - Windows PowerShell: `py -m venv .venv` then `.\.venv\Scripts\Activate.ps1`
   - Linux/macOS: `python3 -m venv .venv` then `source .venv/bin/activate`
2. Install dependencies: `python -m pip install -r requirements.txt`
3. Create database tables: `python manage.py migrate`
4. Start the server on loopback only: `python manage.py runserver 127.0.0.1:8000`
5. Visit `http://127.0.0.1:8000/`. Register two local accounts to explore the examples.

The app creates documents and notes in a local SQLite database. Do not use real or sensitive information.

## Demonstrated flaws and code-level fixes

| OWASP 2021 category | Vulnerable behavior | Fix to enable |
|---|---|---|
| A01 Broken Access Control | Document lookup uses only the submitted document ID; another authenticated account can access it. | Scope the document lookup to both its ID and `request.user` in `demo/views.py`. |
| A02 Cryptographic Failures | Fixed: private notes are encrypted before SQLite storage and decrypted only for the authenticated owner. | The app uses `FERNET_KEY` when supplied, or creates a persistent local key in `.keys/fernet.key`. |
| A03 Injection | Search inserts user input directly into SQL. | Replace it with the parameterized query shown in `demo/views.py`. |
| A07 Identification and Authentication Failures | Login finds an account by username without checking the submitted password. | Use Django `authenticate`, enforce password validation and throttle repeated failed attempts. |
| A09 Security Logging and Monitoring Failures | Failed login attempts are not recorded or monitored. | Enable the adjacent logging example and configure/monitor a security log. |

For A02, the application already encrypts notes with an active key. If `FERNET_KEY` is not set, Django creates and persists a local key at `.keys/fernet.key`. This key file is ignored by Git and must not be shared or committed. To supply an external key for testing, generate one (`python -c "from cryptography.fernet import Fernet; print(Fernet.generate_key().decode())"`), then set it in PowerShell with `$env:FERNET_KEY="..."`, or on Linux/macOS with `export FERNET_KEY="..."`. Restart the local server after changing it.

## Demo exploit guide

Only use this guide on `127.0.0.1`. It is not a set of commands for testing third-party systems.

### Prepare two accounts and data

1. Start the application and visit `http://127.0.0.1:8000/register/`.
2. Register `alice` with a password of your choice.
3. Log out, register `bob` with a different password, and log in as `bob`.
4. On the workspace, add a document titled `Bob private document` with text `Bob-only training data`.
5. Open `Private notes`, save `Alice must never read this training note`, and return to the workspace.
6. Log out and log in as `alice`.
7. Alice is now an authenticated account that must not be able to view Bob's data.

### Flaw 1 — A01 Broken Access Control

**Before the fix**

1. On Alice's workspace, create a document owned by Alice.
2. On Bob's workspace, open Bob's document and copy its URL. It will look like `/documents/2/`; the ID is the number in the URL.
3. Log in as Alice, change the number in the URL to the same Bob document ID, and open it.
4. The page can be viewed and modified through the browser. This is an object-level authorization failure.

**Verify the fix**

Uncomment the `owner=request.user` document lookup in `demo/views.py` and comment out or remove the ID-only lookup. Restart Django and repeat the test. Alice's request must produce a 404/“not found” response and must not change the document.

Capture `flaw-1-before-1.png` and `flaw-1-after-1.png`, with the URL visible and no real personal information.

### Flaw 2 — A02 Cryptographic Failures

**Before the fix**

1. While Bob is logged in, save a private note containing `top secret training value`.
2. Stop the server if it is running.
3. From the project directory, run:

```powershell
python -c "import sqlite3; c=sqlite3.connect('db.sqlite3'); print(c.execute('select id, content from demo_secretnote').fetchall())"
```

The note text is visible in plaintext in SQLite.

**Verify the fix**

The active fix in `demo/views.py` reads `FERNET_KEY`, generates `.keys/fernet.key` if needed, encrypts the note before calling `SecretNote.objects.create(...)`, and decrypts it only when displaying the owner's workspace. The key is never committed by Git. After saving a note, stop the server and repeat the SQLite query; it must show ciphertext rather than `top secret training value`. Existing plaintext rows from the vulnerable baseline are marked unreadable unless migrated and encrypted separately.

Capture `flaw-2-before-1.png` and `flaw-2-after-1.png`.

### Flaw 3 — A03 Injection

**Before the fix**

1. Log in as Alice and open `/search/`.
2. Enter this deliberately malformed input:

```text
' OR 1=1 --
```

3. Submit the form. The SQL construction interprets the input as a condition that bypasses the title filter and the current implementation may return documents belonging to users other than Alice.
4. Normal input such as `Alice` should still find matching titles.

**Verify the fix**

Replace the string-built query and `cursor.execute(query)` block with the commented parameterized query, so the payload is sent as data. Restart Django and repeat both searches. The payload must produce no results or an ordinary no-match page, never another user's documents.

Capture `flaw-3-before-1.png` and `flaw-3-after-1.png`.

### Flaw 4 — A07 Identification and Authentication Failures

**Before the fix**

1. Log out and open `/login/`.
2. Enter an existing username, such as `alice`, with a clearly wrong password.
3. Submit the form. The current username-only lookup logs the browser into that account despite password verification not occurring.

**Verify the fix**

Uncomment the `authenticate(request, username=username, password=password)` block and remove or comment out the username-only lookup. Restart Django and repeat the attempt. The wrong password must be rejected.

Capture `flaw-4-before-1.png` and `flaw-4-after-1.png`.

### Flaw 5 — A09 Security Logging and Monitoring Failures

**Implemented fix**

The login view now writes a warning to the `security` logger after every failed authentication attempt. The log entry includes the event type, supplied username, loopback or remote address, and result. Password values are never logged.

The application writes the event to the console and to `logs/security.log` using the `LOGGING` configuration in `owasp_lab/settings.py`. Django creates the log file when the first event is recorded. The file rotates after 1 MB and keeps five backups.

**Before-the-fix demonstration**

1. Log out.
2. Submit a nonexistent username or a nonexistent username plus password to `/login/`.
3. Observe the browser response and the server terminal.
4. In the vulnerable baseline, the request was neither shown as a security event nor written to an authentication/audit log. The baseline is preserved as the commented `VULNERABLE BASELINE` note in `demo/views.py`.

**Verify the fix**

Restart Django and submit the failed login again. The server terminal must display an event beginning with `authentication_failure`. The project directory must also contain `logs/security.log` with the same event. In a real deployment, forward these records to protected centralized monitoring, add account and request correlation, configure alerts and retention, and restrict log access.

Capture `flaw-5-before-1.png` and `flaw-5-after-1.png`.

## Screenshot checklist

Store evidence under `screenshots/` using the exact names below:

- `flaw-1-before-1.png`, `flaw-1-after-1.png`
- `flaw-2-before-1.png`, `flaw-2-after-1.png`
- `flaw-3-before-1.png`, `flaw-3-after-1.png`
- `flaw-4-before-1.png`, `flaw-4-after-1.png`
- `flaw-5-before-1.png`, `flaw-5-after-1.png`

Browser screenshots should show the page and preferably the URL. Do not include screenshots of source code or personal/sensitive information.

Add browser or terminal evidence under `screenshots/`, using names such as `flaw-1-before-1.png` and `flaw-1-after-1.png`. Do not include screenshots of source code or personal information. The screenshot folder is intentionally not populated by this initial scaffold.
