# VulnerableBoard - Cyber Security Project

VulnerableBoard is a small Django discussion board used to demonstrate five security flaws from the OWASP Top 10 2021 list. Each flaw has a vulnerable mode and a fixed mode, controlled through settings in the .env file.

Run the demonstrations on a local copy of the project.

## Installation and Setup

### Requirements

- Python 3
- pip

### Setup

1. Clone the repository:
   ```bash
   git clone https://github.com/A5Beef/cbsproject.git
   cd cbsproject
   ```

2. Create and activate a virtual environment:
   ```bash
   python -m venv venv
   ```

   Linux/macOS:
   ```bash
   source venv/bin/activate
   ```
   Windows PowerShell:
   ```powershell
   .venv\Scripts\Activate.ps1
   ```
   Windows Git Bash:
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

5. Create a .env file in the repository root:
   ```env
   FERNET_KEY=paste_generated_key_here
   VULNERABLE_ACCESS_CONTROL=False
   VULNERABLE_ENCRYPTION=False
   VULNERABLE_SEARCH=False
   VULNERABLE_AUTH=False
   VULNERABLE_LOGGING=False
   ```

   These are the default settings, with the fixes enabled. Set a VULNERABLE_... option to True to demonstrate that flaw, and to False to use the fix.

   Keep the same FERNET_KEY if you want to read messages that have already been encrypted. Do not share or commit your .env file.

6. Run the database migrations and create an admin account:
   ```bash
   cd mysite
   python manage.py migrate
   python manage.py createcachetable
   python manage.py createsuperuser
   ```

7. Start the server:
   ```bash
   python manage.py runserver
   ```

   Website: http://127.0.0.1:8000/
   Admin: http://127.0.0.1:8000/admin/

### Vulnerabilities

The demonstrations can be switched between vulnerable and fixed behaviour using the settings in .env. Set a setting to True to enable the vulnerable implementation and False to use the fix. Restart the server after changing settings.

## A01 – Broken Access Control

Flaw: The edit and delete views did not properly check whether the logged-in user owned a post. This meant another user could access these actions by entering the URL directly, even if the website did not show them an Edit or Delete link.

Location: board/views.py, edit_post and delete_post.

Demonstration:

1. Set VULNERABLE_ACCESS_CONTROL=True in .env and restart the server.

2. Create two regular users, for example Alice and Bob.

3. Log in as Alice and create a thread with a reply.

4. Find the post ID and thread ID. The post ID can be seen in its Django Admin page URL, and the thread ID is in the thread's website URL.

5. Log in as Bob and enter the edit URL, replacing the IDs:

http://127.0.0.1:8000/thread/<thread_id>/post/<post_id>/edit/

6. Bob can access the edit action for Alice's post. The corresponding delete URL can also be used to access the delete action.

Fix:

Set VULNERABLE_ACCESS_CONTROL=False and restart the server. The backend now checks that the post belongs to the logged-in user. If Bob tries to edit or delete Alice's post, the request is rejected with a 403 Forbidden response.

Hiding the buttons in the website is not enough by itself. The ownership check must happen in the backend.

Screenshots: screenshots/flaw-1-before-... and screenshots/flaw-1-after-... for the before-and-after demonstrations of editing and deleting posts.

## A02 - Cryptographic Failures

Flaw: Private messages were stored as readable plaintext in the database when encryption was disabled. Someone who gained access to the database could read the message content without using the website's message permissions.

Location: mysite/board/views.py and mysite/board/encryption.py

Demonstration: 

1. Set VULNERABLE_ENCRYPTION=True in .env and restart the server.

2. Log in as a regular user and send a new private message to another user.

3. Open Django Admin and go to Board > Messages.

4. Open the message. Its Content field is stored as readable text.

Fix: Set VULNERABLE_ENCRYPTION=False and restart the server. Send a new private message and check it in Django Admin. Its Content field should now contain encrypted text instead of readable plaintext. The website decrypts the message for the intended recipient using the Fernet key.

The setting affects new messages only. Changing it does not encrypt messages that were already stored. Use a new message when comparing the two modes.

Encryption at rest helps protect database contents if the database is accessed without the encryption key. It does not protect messages if the running application or the key itself is compromised.

Screenshots: screenshots/flaw-2-before... and flaw-2-after...

## A03 – Injection

Flaw: The thread search used raw SQL and inserted the user's search input directly into the query. This made it possible to change the meaning of the SQL query through the search field.

Location: board/views.py

Demonstration: 

1. Set VULNERABLE_SEARCH=True in .env and restart the server.

2. Open the discussion search page.

3. Search for a title that does not exist and note that there are no results.

4. Search for:
```sql
' OR '1'='1' --
```

5. The injected condition is always true, so the vulnerable search returns all threads instead of only matching titles.

Fix:

Set VULNERABLE_SEARCH=False and restart the server. The search now uses Django's ORM:

```bash
threads = Thread.objects.filter(title__icontains=search_query)
```

The ORM safely handles the search input as data rather than treating it as part of the SQL command. Repeating the same search input should no longer return every thread.

Screenshots: screenshots/flaw-3-before-... and screenshots/flaw-3-after-...

## A07 – Identification and Authentication Failures

Flaw: The login page allowed unlimited failed login attempts. This makes automated password guessing easier because there is no temporary restriction on repeated attempts.

Location: mysite/board/views.py and mysite/mysite/settings.py

Demonstration:

1. Set VULNERABLE_AUTH=True in .env and restart the server.

2. Open the login page.

3. Enter a username and an incorrect password repeatedly.

4. The application does not impose a temporary limit on the attempts.

Fix: 

Set VULNERABLE_AUTH=False and restart the server. After five failed attempts for the same username, further login submissions for that username are blocked for five minutes. A successful login clears the counter.

The attempt counter is stored using Django's database cache. For a fresh database, create its table with:

```bash
python manage.py createcachetable
```

This rate limit makes repeated password guessing slower, but it is not a complete production-grade login protection system. For example, it is based on the submitted username and does not provide additional IP-based or distributed rate limiting.

Screenshots: screenshots/flaw-4-before-... and screenshots/flaw-4-after-...

## A09 – Security Logging and Monitoring Failures

Flaw: Important security events were not recorded. These include failed login attempts and attempts to edit or delete another user's post when access control blocks the request.

Location: board/views.py and mysite/settings.py

Demonstration: 

1. Set VULNERABLE_LOGGING=True in .env and restart the server.

2. Submit a login attempt with an incorrect password.

3. Check mysite/security.log. No new failed-login entry should be recorded.

Fix: Set VULNERABLE_LOGGING=False and restart the server. Submit another incorrect login attempt and check mysite/security.log. The failed login should now be recorded.

When VULNERABLE_ACCESS_CONTROL=False, denied attempts to edit or delete another user's post are also logged. The application records security events without logging passwords, private message contents, or encryption keys.

Screenshots: screenshots/flaw-5-before-... and screenshots/flaw-5-after-...

