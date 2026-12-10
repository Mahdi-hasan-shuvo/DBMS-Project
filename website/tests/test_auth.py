"""Admin login: registration, sign-in, sign-out and protected pages."""

GOOD = {"username": "pharmacist", "email": "admin@example.com", "mobile": "+880 1700 000000",
        "nationality": "Bangladeshi", "password": "secret-pass-1", "confirm_password": "secret-pass-1"}


def test_pages_require_login(anon_client):
    for url in ("/", "/medicines/", "/sales/pos", "/reports/", "/database/backup.sql"):
        res = anon_client.get(url)
        location = res.headers.get("Location", "")
        assert res.status_code == 302 and ("/register" in location or "/login" in location), url


def test_register_login_logout_flow(anon_client):
    c = anon_client
    assert c.get("/login").status_code == 302  # no admin yet -> sent to register
    res = c.post("/register", data={**GOOD, "confirm_password": "different"}, follow_redirects=True)
    assert b"Passwords do not match" in res.data
    res = c.post("/register", data={**GOOD, "password": "short", "confirm_password": "short"}, follow_redirects=True)
    assert b"at least 8 characters" in res.data
    res = c.post("/register", data=GOOD, follow_redirects=True)
    assert b"Admin account created" in res.data

    # after logging out, the register page still opens and a second account can be made
    page = c.get("/register")
    assert page.status_code == 200 and b"Create Admin Account" in page.data
    res = c.post("/register", data={**GOOD, "username": "pharmacist"}, follow_redirects=True)
    assert b"already taken" in res.data
    res = c.post("/register", data={**GOOD, "username": "second"}, follow_redirects=True)
    assert b"Admin account created" in res.data
    assert b"Create New Account" in res.data  # login page has the register button

    res = c.post("/login", data={"username": "pharmacist", "password": "wrong"}, follow_redirects=True)
    assert b"Incorrect username or password" in res.data
    res = c.post("/login", data={"username": "pharmacist", "password": GOOD["password"]}, follow_redirects=True)
    assert b"Pharmacy Operations Dashboard" in res.data

    res = c.post("/logout", follow_redirects=True)
    assert b"logged out" in res.data
    assert c.get("/").status_code == 302


def test_password_is_hashed(anon_client, db):
    anon_client.post("/register", data=GOOD)
    stored = db.scalar("SELECT password_hash FROM app_admin WHERE username = 'pharmacist'")
    assert stored and GOOD["password"] not in stored


def test_session_for_missing_admin_is_rejected(anon_client):
    """A leftover login cookie must not work once its admin no longer exists (e.g. database reset)."""
    with anon_client.session_transaction() as sess:
        sess["admin_id"] = 999
    res = anon_client.get("/")
    assert res.status_code == 302
    with anon_client.session_transaction() as sess:
        assert "admin_id" not in sess  # the stale session is cleared


def test_logged_in_admin_can_add_more_accounts(anon_client):
    c = anon_client
    c.post("/register", data=GOOD)
    c.post("/login", data={"username": "pharmacist", "password": GOOD["password"]})

    page = c.get("/register")
    assert page.status_code == 200 and b"Add Admin Account" in page.data

    res = c.post("/register", data={**GOOD, "username": "pharmacist"}, follow_redirects=True)
    assert b"already taken" in res.data
    second = {**GOOD, "username": "staff2", "email": "staff2@example.com"}
    res = c.post("/register", data=second, follow_redirects=True)
    assert b"Account &#39;staff2&#39; created" in res.data and b"staff2@example.com" in res.data

    # the new account can log in on its own
    c.post("/logout")
    res = c.post("/login", data={"username": "staff2", "password": GOOD["password"]}, follow_redirects=True)
    assert b"Pharmacy Operations Dashboard" in res.data
