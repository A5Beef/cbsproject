# Cyber Security Project

This project demonstrates five security flaws from the OWASP Top 10 2021 list,
along with fixes. Follow these lab steps on a local copy of the repository
only. Each demonstration can be enabled or disabled with settings in `.env`.

## Installation and Setup

### Requirements

- Python 3
- pip

### Setup

1. Clone the repository and enter its root directory:
   ```bash
   git clone https://github.com/A5Beef/cbsproject.git
   cd cbsproject
   ```

2. Create and activate a virtual environment:
   ```bash
   python3 -m venv venv
   ```

   Linux/macOS:
   ```bash
   source venv/bin/activate
   ```

   Windows:
   ```powershell
   source venv\Scripts\activate
   ```

3. Install dependencies:
   ```bash
   pip install -r requirements.txt
   ```

4. Create a Fernet key:
   ```bash
   python -c "from cryptography.fernet import Fernet; print(Fernet.generate_key().decode())"
   ```

5. In the repository root (the directory containing `README.md`), create a
   `.env` file with the generated key and the default secure setting:
   ```env
   FERNET_KEY=paste_generated_key_here
   VULNERABLE_ACCESS_CONTROL=False
   ENCRYPT_MESSAGES=True
   VULNERABLE_SEARCH=False
   VULNERABLE_AUTH=False
   VULNERABLE_LOGGING=False
   ```

   Keep this key unchanged while you have encrypted messages you want to read.

6. Enter the Django project, migrate the database, and create an admin account:
   ```bash
   cd mysite
   python manage.py migrate
   python manage.py createcachetable
   python manage.py createsuperuser
   ```

   The cache table stores login-attempt counters. Create it once for a fresh
   database; you do not need to run this command again after it exists.

7. Start the development server:
   ```bash
   python manage.py runserver
   ```

   Open the app at `http://127.0.0.1:8000/` and Django Admin at
   `http://127.0.0.1:8000/admin/`. Use the superuser credentials for Admin.
   Register regular users through the app for the demonstrations.

## Vulnerability 1: OWASP A01:2021 – Broken Access Control

This demonstrates missing ownership checks on post edit/delete operations.
The secure setting checks that only the post author can edit or delete it.

### Enable and demonstrate

1. In the repository-root `.env` file, set:
   ```env
   VULNERABLE_ACCESS_CONTROL=True
   ```
2. Restart the server. Register two regular users, for example Alice and Bob.
   Log in as Alice, create a thread, and add a reply.
3. In Django Admin, open **Board > Posts** and click Alice's reply. Note the
   post ID shown in the Admin page URL. Note the thread ID from the thread's
   URL in the app.
4. Log in to the app as Bob and open this URL, replacing the IDs with the ones
   you noted:
   ```text
   http://127.0.0.1:8000/thread/<thread_id>/post/<post_id>/edit/
   ```
   The page lets Bob edit Alice's reply even though the thread page does not
   show Bob the Edit link. The corresponding URL ending in `/delete/` also
   allows Bob to reach the delete confirmation page.

### Restore the access control

Stop the server and set `VULNERABLE_ACCESS_CONTROL=False` in `.env`, then
restart it. Bob's direct edit/delete URL should now return a 403 instead of
allowing access.

## Vulnerability 2: OWASP A02:2021 – Cryptographic Failures

This demonstrates a different issue: private-message content is stored in
plaintext when encryption is disabled. A person with database access can read
that content without using the app's message permissions. Encryption is
controlled by `.env`; a valid `FERNET_KEY` is required when it is enabled.

### Demonstrate plaintext storage

1. Stop the development server.
2. In the repository-root `.env` file, change the setting to:
   ```env
   ENCRYPT_MESSAGES=False
   ```
3. Restart the server and log in to the app as one regular user. Send a new
   private message to the other user.
4. Open Django Admin, select **Board > Messages**, and click the message you
   just sent.
5. The **Content** field shows the message in readable plaintext.

### Enable encryption and compare

1. Stop the server and set `ENCRYPT_MESSAGES=True` in `.env`. Keep the same
   valid `FERNET_KEY`.
2. Restart the server and send a **new** private message.
3. Open that message in Django Admin. Its **Content** field is encrypted
   ciphertext; open the message in the app to see the original text.

The setting affects newly sent messages only. Changing it does not convert
existing messages, so use a new message for each comparison.

## Vulnerability 3: OWASP A03:2021 – Injection

This demonstrates SQL injection in the thread-title search. When the
vulnerable setting is enabled, the search term is concatenated directly into a
SQL query. The default setting uses Django's ORM, which safely handles the
search term.

### Enable and demonstrate

1. Stop the development server.
2. In the repository-root `.env` file, add or change the setting to:
   ```env
   VULNERABLE_SEARCH=True
   ```
3. Restart the server and open **Search discussions** in the app.
4. Search for a title that does not match any thread and note that there are
   no results.
5. Search for this input:
   ```text
   ' OR '1'='1' --
   ```
   The injected condition is always true, so the vulnerable query returns all
   threads, including those whose titles do not match the search.

### Restore the safe search

1. Stop the server and set `VULNERABLE_SEARCH=False` in the repository-root
   `.env` file.
2. Restart the server and repeat the search. The input is now treated as
   ordinary text, and only matching titles are returned.

The safe implementation uses Django's ORM in `mysite/board/views.py`:
```python
threads = Thread.objects.filter(title__icontains=search_query)
```

## Vulnerability 4: OWASP A07:2021 – Identification and Authentication Failures

This demonstrates unlimited failed login attempts. Without a limit, an
attacker can repeatedly guess passwords for an account, making automated
brute-force attacks easier. The vulnerable setting disables the login
attempt counter; the secure setting temporarily limits failed attempts.

### Enable and demonstrate unlimited attempts

1. Stop the development server.
2. In the repository-root `.env` file, add or change the setting to:
   ```env
   VULNERABLE_AUTH=True
   ```
3. Restart the server and open the login page.
4. Submit the same username with an incorrect password repeatedly. The app
   continues to accept login attempts without imposing a temporary limit.

### Enable and demonstrate rate limiting

1. Stop the server and set `VULNERABLE_AUTH=False` in the repository-root
   `.env` file.
2. Restart the server. Try logging in with the same username and an incorrect
   password five times. The next login submission for that username is blocked
   with a message to try again in five minutes.
3. Wait five minutes after the most recent failed attempt, then try again. A
   successful login also clears the failed-attempt counter for that username.

The limiter stores a counter in Django's configured database cache, keyed by
the submitted username. Each failed attempt increments the counter and sets
its expiry to five minutes. Once the counter reaches five, further login
submissions for that username are stopped until the counter expires. On a new
database, create the cache table once with `python manage.py createcachetable`
from the `mysite` directory.

Rate limiting makes repeated guesses slower; it does not make weak passwords
safe. Use strong, unique passwords and Django's password hashing to protect
credentials even if password data is exposed. Multi-factor authentication
(MFA) adds another check beyond the password. These protections address
different risks and work best together.

## Vulnerability 5: OWASP A09:2021 – Security Logging and Monitoring Failures

This demonstrates missing security logs for failed logins and denied attempts
to edit or delete another user's post. The app writes these events to
`mysite/security.log` when logging is enabled.

### Enable and demonstrate missing logs

1. Stop the server and set the following in the repository-root `.env` file:
   ```env
   VULNERABLE_LOGGING=True
   ```
2. Restart the server and submit a login attempt with an incorrect password.
3. Check `mysite/security.log`. No new failed-login entry is recorded.

### Restore security logging

1. Stop the server and set `VULNERABLE_LOGGING=False` in `.env`.
2. Restart the server and submit another incorrect login attempt.
3. Check `mysite/security.log` again. The failed login is now recorded. When
   access control is enabled, denied attempts to edit or delete another
   user's post are also recorded.
