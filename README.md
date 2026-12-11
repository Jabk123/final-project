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
| A02 Cryptographic Failures | Private notes are stored in plaintext. | Encrypt with Fernet and load a secret key from `FERNET_KEY`. |
| A03 Injection | Search inserts user input directly into SQL. | Replace it with the parameterized query shown in `demo/views.py`. |
| A07 Identification and Authentication Failures | Login finds an account by username without checking the submitted password. | Use Django `authenticate`, enforce password validation and throttle repeated failed attempts. |
| A09 Security Logging and Monitoring Failures | Failed login attempts are not recorded or monitored. | Add the commented security logger and log configuration. |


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

#### Evidence

- [flaw-1-before-1.png](screenshots/flaw-1-before-1.png) — Alice's workspace and document form.
- [flaw-1-before-2.png](screenshots/flaw-1-before-2.png) — Bob's workspace with the Bob-owned document.
- [flaw-1-before-3.png](screenshots/flaw-1-before-3.png) — The vulnerable document ID route opened by changing the URL.
- [flaw-1-after-1.png](screenshots/flaw-1-after-1.png) — The expected denial page after the ownership check is enabled.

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

Uncomment the Fernet block in `demo/views.py` and add `FERNET_KEY` to `owasp_lab/settings.py`. Generate the key with `python -c "from cryptography.fernet import Fernet; print(Fernet.generate_key().decode())"`. Add the decryption step to the workspace view and use an environment variable or secret manager for the key. Restart Django and repeat the SQLite query; it must show ciphertext rather than `top secret training value`.

#### Evidence

- [flaw-2-before-1.png](screenshots/flaw-2-before-1.png) — Bob's workspace while a plaintext private note is displayed.
- [flaw-2-before-2.png](screenshots/flaw-2-before-2.png) — The terminal query showing note content read directly from SQLite.
- [flaw-2-after-1.png](screenshots/flaw-2-after-1.png) — Terminal evidence showing the storage value after the encryption fix.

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

#### Evidence

- [flaw-3-before-1.png](screenshots/flaw-3-before-1.png) — The SQL-injection payload submitted through the search form.
- [flaw-3-after-1.png](screenshots/flaw-3-after-1.png) — The parameterized search result after the payload is treated as data.

### Flaw 4 — A07 Identification and Authentication Failures

**Before the fix**

1. Log out and open `/login/`.
2. Enter an existing username, such as `alice`, with a clearly wrong password.
3. Submit the form. The current username-only lookup logs the browser into that account despite password verification not occurring.

**Verify the fix**

Uncomment the `authenticate(request, username=username, password=password)` block and remove or comment out the username-only lookup. Restart Django and repeat the attempt. The wrong password must be rejected.

#### Evidence

- [flaw-4-before-1.png](screenshots/flaw-4-before-1.png) — Login form with an existing username and an incorrect password.
- [flaw-4-before-2.png](screenshots/flaw-4-before-2.png) — The vulnerable session is created and Alice's workspace is displayed.
- [flaw-4-after-1.png](screenshots/flaw-4-after-1.png) — Password verification rejects the incorrect credentials.

### Flaw 5 — A09 Security Logging and Monitoring Failures

**Before-the-fix demonstration**

1. Log out.
2. Submit a nonexistent username or a nonexistent username plus password to `/login/`.
3. Observe the browser response and the server terminal.
4. The vulnerable baseline does not create a security event or authentication/audit log.

**Verify the fix**

Uncomment the `logger.warning(...)` block in `demo/views.py` and enable the `LOGGING` block in `owasp_lab/settings.py`. Restart Django and submit the failed login again. The server terminal or `logs/security.log` must contain `authentication_failure` with the username, remote address, and result. Do not log passwords.

#### Evidence

- [flaw-5-before-1.png](screenshots/flaw-5-before-1.png) — Failed login response in the browser.
- [flaw-5-before-2.png](screenshots/flaw-5-before-2.png) — Server activity without a structured authentication-failure security event.
- [flaw-5-after-1.png](screenshots/flaw-5-after-1.png) — Server output with the authentication-failure warning after logging is enabled.

