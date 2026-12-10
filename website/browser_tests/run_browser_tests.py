"""
PharmaCare DBMS - real Chrome browser tests.

What this script does:
  1. Starts the real Flask app on port 5055 with a separate TEST database
     (your real database in instance/ is never touched).
  2. Opens a VISIBLE Google Chrome window that uses its own test profile
     (browser_tests/chrome-test-profile), so your personal Chrome profile is not used.
  3. Runs each test one after another, slowly enough for you to watch.
  4. Takes a screenshot whenever a test fails.
  5. Writes a report: browser_tests/report/report.html

How to run (from the website folder):
    .venv\\Scripts\\python browser_tests\\run_browser_tests.py

The tests run IN ORDER and build on each other, like a real user would:
register an admin -> log in -> use the app -> log out.
"""
import datetime
import html
import os
import shutil
import subprocess
import sys
import time
import urllib.request

from playwright.sync_api import sync_playwright

# ----------------------------------------------------------------------------- settings
BASE_URL = "http://127.0.0.1:5055"
HERE = os.path.dirname(os.path.abspath(__file__))          # .../website/browser_tests
WEBSITE_DIR = os.path.dirname(HERE)                         # .../website
TEST_DATABASE = os.path.join(HERE, "test_data", "browser_test.db")
CHROME_PROFILE = os.path.join(HERE, "chrome-test-profile")  # dedicated test profile
REPORT_DIR = os.path.join(HERE, "report")
SCREENSHOT_DIR = os.path.join(REPORT_DIR, "screenshots")
SLOW_MO_MS = 250  # pause between browser actions so you can watch (0 = full speed)

# The admin account the tests create
ADMIN = {
    "username": "admin",
    "email": "admin@example.com",
    "mobile": "+8801700000000",
    "nationality": "Bangladeshi",
    "password": "pharma-test-123",
}

# Every test result is stored here: {"name", "passed", "error", "screenshot", "fix"}
results = []


# ----------------------------------------------------------------------------- server
def start_app_server():
    """Start the real Flask app in the background, using a fresh test database."""
    if os.path.exists(TEST_DATABASE):
        os.remove(TEST_DATABASE)  # fresh start: no admin account yet
    os.makedirs(os.path.dirname(TEST_DATABASE), exist_ok=True)

    env = dict(os.environ, SQLITE_PATH=TEST_DATABASE, DB_ENGINE="sqlite", AUTO_INIT_DB="1")
    server = subprocess.Popen(
        [sys.executable, "-c", "from app import app; app.run(port=5055, debug=False)"],
        cwd=WEBSITE_DIR, env=env, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
    )
    # Wait until the website answers (the first start also creates demo data)
    for _ in range(120):
        try:
            urllib.request.urlopen(BASE_URL + "/login", timeout=2)
            return server
        except Exception:
            time.sleep(0.5)
    server.kill()
    sys.exit("The app did not start on port 5055. Is another program using that port?")


# ----------------------------------------------------------------------------- helpers
def current_path(page):
    """The part of the URL after the host, e.g. '/login'."""
    return page.url.replace(BASE_URL, "") or "/"


def flash_messages(page):
    """Text of the coloured message boxes (success / error) on the page."""
    return " ".join(page.locator(".alert").all_inner_texts())


def fill_register_form(page, **changes):
    """Open the register page and fill it with ADMIN details (changes override fields)."""
    data = {**ADMIN, "confirm_password": ADMIN["password"], **changes}
    page.goto(BASE_URL + "/register")
    for field in ("username", "email", "mobile", "nationality", "password", "confirm_password"):
        page.fill(f"[name={field}]", data[field])


def submit_skipping_browser_checks(page):
    """Submit the form WITHOUT the browser's own checks, so we test the server's checks."""
    page.evaluate("document.querySelector('form').noValidate = true")
    page.locator("form button[type=submit]").click()
    page.wait_for_load_state()


def log_in(page, username, password):
    page.goto(BASE_URL + "/login")
    page.fill("[name=username]", username)
    page.fill("[name=password]", password)
    page.locator("form button[type=submit]").click()
    page.wait_for_load_state()


def run_test(page, name, test_function, fix_hint):
    """Run one test. On failure: keep going, save a screenshot and the error."""
    try:
        test_function(page)
        results.append({"name": name, "passed": True})
        print(f"  PASS {name}")
    except Exception as error:  # an AssertionError or a Playwright timeout
        file_name = f"{len(results) + 1:02d}_{name.lower().replace(' ', '_')[:40]}.png"
        page.screenshot(path=os.path.join(SCREENSHOT_DIR, file_name), full_page=True)
        message = str(error).strip().splitlines()[0] if str(error).strip() else type(error).__name__
        results.append({"name": name, "passed": False, "error": message,
                        "screenshot": file_name, "fix": fix_hint})
        print(f"  FAIL {name}\n       -> {message}")


# ----------------------------------------------------------------------------- tests
# Each test is a small function. "assert condition, message" fails the test
# with that message when the condition is False.

def test_registration_page(page):
    page.goto(BASE_URL + "/")
    # No admin exists yet, so every page should send us to registration
    assert current_path(page) == "/register", f"expected /register, got {current_path(page)}"
    assert page.locator("text=Create Admin Account").is_visible(), "register heading not shown"


def test_empty_form_validation(page):
    page.goto(BASE_URL + "/register")
    # 1) The browser itself blocks an empty form ("Please fill out this field")
    page.locator("form button[type=submit]").click()
    assert current_path(page) == "/register", "empty form was submitted"
    is_blocked = page.evaluate("!document.querySelector('[name=username]').checkValidity()")
    assert is_blocked, "browser did not flag the empty username"
    # 2) The server also rejects it if the browser checks are skipped
    fill_register_form(page, username="")
    submit_skipping_browser_checks(page)
    assert "complete all fields" in flash_messages(page), "server accepted an empty field"


def test_invalid_email(page):
    fill_register_form(page, email="not-an-email")
    is_invalid = page.evaluate("!document.querySelector('[name=email]').checkValidity()")
    assert is_invalid, "browser accepted 'not-an-email'"
    fill_register_form(page, email="admin@nodot")  # passes the browser check, fails the server
    submit_skipping_browser_checks(page)
    assert "valid email" in flash_messages(page), "server accepted 'admin@nodot'"


def test_mobile_validation(page):
    fill_register_form(page, mobile="123")
    submit_skipping_browser_checks(page)
    assert "valid mobile" in flash_messages(page), "server accepted mobile '123'"


def test_password_length(page):
    fill_register_form(page, password="short", confirm_password="short")
    submit_skipping_browser_checks(page)
    assert "at least 8 characters" in flash_messages(page), "short password was accepted"


def test_password_confirmation(page):
    fill_register_form(page, confirm_password="different-pass-1")
    submit_skipping_browser_checks(page)
    assert "do not match" in flash_messages(page), "mismatched passwords were accepted"


def test_admin_account_creation(page):
    fill_register_form(page)
    page.locator("form button[type=submit]").click()
    page.wait_for_load_state()
    assert current_path(page) == "/login", f"expected /login after register, got {current_path(page)}"
    assert "Admin account created" in flash_messages(page), "no success message"


def test_register_button_after_logout(page):
    """Logged out: the login page has a register button and /register opens."""
    page.goto(BASE_URL + "/login")
    page.get_by_role("link", name="Create New Account").click()
    page.wait_for_load_state()
    assert current_path(page) == "/register", "the register button did not open /register"
    assert page.locator("h3").inner_text() == "Create Admin Account", "register page title missing"
    page.get_by_role("link", name="Log in").click()
    page.wait_for_load_state()
    assert current_path(page) == "/login", "the 'Log in' link did not go back to /login"


def test_add_second_account(page):
    """A logged-in admin can add another account, and that account can log in."""
    fill_register_form(page, username="staff2", email="staff2@example.com")
    page.locator("form button[type=submit]").click()
    page.wait_for_load_state()
    assert "Account 'staff2' created" in flash_messages(page), "no success message for the new account"
    # log out, log in as the new account, then log back in as the main admin
    page.goto(BASE_URL + "/")
    page.locator("button[title=Logout]").click()
    page.wait_for_load_state()
    log_in(page, "staff2", ADMIN["password"])
    assert current_path(page) == "/", "the new account could not log in"
    page.locator("button[title=Logout]").click()
    page.wait_for_load_state()
    log_in(page, ADMIN["username"], ADMIN["password"])
    assert current_path(page) == "/", "main admin could not log back in"


def test_protected_pages_before_login(page):
    for path in ("/", "/medicines/", "/sales/pos", "/reports/", "/customers/"):
        page.goto(BASE_URL + path)
        assert current_path(page) == "/login", f"{path} opened without logging in"


def test_login_invalid_credentials(page):
    log_in(page, ADMIN["username"], "wrong-password")
    assert current_path(page) == "/login", "wrong password was accepted"
    assert "Incorrect username or password" in flash_messages(page), "no error message shown"
    log_in(page, "nobody", ADMIN["password"])
    assert "Incorrect username or password" in flash_messages(page), "unknown user was accepted"


def test_username_case_sensitivity(page):
    log_in(page, ADMIN["username"].upper(), ADMIN["password"])  # "ADMIN" instead of "admin"
    assert current_path(page) == "/login", "username 'ADMIN' was accepted for 'admin'"


def test_login_valid_credentials(page):
    log_in(page, ADMIN["username"], ADMIN["password"])
    assert current_path(page) == "/", f"expected dashboard, got {current_path(page)}"
    assert "Login successful" in flash_messages(page), "no welcome message"


def test_dashboard(page):
    page.goto(BASE_URL + "/")
    assert page.locator("h1", has_text="Pharmacy Operations Dashboard").is_visible(), "dashboard title missing"
    assert page.locator(".kpi").count() >= 6, "summary cards missing"
    assert page.locator("#weekChart").is_visible(), "sales chart missing"
    assert ADMIN["username"] in page.locator(".user-chip").inner_text(), "admin name not in header"


def test_page_navigation(page):
    # Click every sidebar link and check the right page opens
    pages = {
        "Medicines": "Medicine & Drug Inventory",
        "Categories": "Medicine Categories",
        "Suppliers": "Suppliers Management",
        "Customers": "Customers & Patients Management",
        "Purchases": "Purchase & Procurement Management",
        "Sales & Billing": "Sales & Billing Terminal (POS)",
        "Inventory Alerts": "Inventory Alerts & Stock Health Center",
        "Reports": "Pharmacy Reports & Analytics Center",
        "Dashboard": "Pharmacy Operations Dashboard",
    }
    for link_text, heading in pages.items():
        page.locator(".nav-side a", has_text=link_text).first.click()
        page.wait_for_load_state()
        assert page.locator("h1", has_text=heading).is_visible(), f"'{link_text}' did not open '{heading}'"


def test_pos_sale(page):
    # Read the stock of "Napa 500mg" before the sale
    page.goto(BASE_URL + "/medicines/?q=Napa")
    stock_text = page.locator("tbody tr").first.locator("td").nth(5).inner_text()
    stock_before = int(stock_text.split()[0])

    page.goto(BASE_URL + "/sales/pos")
    page.fill("#posSearch", "Napa")
    page.keyboard.press("Enter")        # Enter adds the highlighted medicine
    page.keyboard.press("Enter")        # again -> quantity 2
    assert "2" in page.locator("[data-qty]").first.input_value(), "cart quantity is not 2"
    page.locator(".pay-opt[data-method='Cash']").click()
    page.locator("#completeSale").click()
    page.wait_for_url("**/sales/*")
    assert page.locator("text=Tax Invoice").is_visible(), "invoice page did not open"

    page.goto(BASE_URL + "/medicines/?q=Napa")
    stock_text = page.locator("tbody tr").first.locator("td").nth(5).inner_text()
    stock_after = int(stock_text.split()[0])
    assert stock_after == stock_before - 2, f"stock went {stock_before} -> {stock_after}, expected -2"


def test_responsive_layout(page):
    page.set_viewport_size({"width": 390, "height": 844})  # a typical phone
    try:
        for path in ("/", "/medicines/", "/sales/pos"):
            page.goto(BASE_URL + path)
            extra = page.evaluate("document.documentElement.scrollWidth - window.innerWidth")
            assert extra <= 2, f"{path} scrolls sideways by {extra}px on a phone"
        page.goto(BASE_URL + "/")
        page.locator("button[aria-label='Open menu']").click()  # the ☰ button
        page.locator("#sidebar a", has_text="Medicines").wait_for(state="visible")
    finally:
        page.set_viewport_size({"width": 1366, "height": 800})


def test_logout(page):
    page.goto(BASE_URL + "/")
    page.locator("button[aria-label=Logout]").click()
    page.wait_for_load_state()
    assert current_path(page) == "/login", "not sent to login after logout"
    assert "logged out" in flash_messages(page), "no logout message"
    page.goto(BASE_URL + "/medicines/")
    assert current_path(page) == "/login", "pages still open after logout"


# Test name, function, and what to check if it fails
TESTS = [
    ("Registration page", test_registration_page,
     "Check the before_request login check in app.py and routes/auth.py register()."),
    ("Empty form validation", test_empty_form_validation,
     "Inputs need the 'required' attribute; register() must reject empty fields."),
    ("Invalid email validation", test_invalid_email,
     "Email input should be type='email'; register() checks for '@' and a dot in the domain."),
    ("Mobile number validation", test_mobile_validation,
     "register() requires at least 7 digits in the mobile number."),
    ("Password length validation", test_password_length,
     "register() must reject passwords shorter than 8 characters."),
    ("Password confirmation", test_password_confirmation,
     "register() must compare password and confirm_password."),
    ("Admin account creation", test_admin_account_creation,
     "Check the INSERT INTO app_admin in register() and that the app_admin table exists."),
    ("Register button after logout", test_register_button_after_logout,
     "templates/auth/login.html needs the 'Create New Account' link; register() must stay open when logged out."),
    ("Protected pages need login", test_protected_pages_before_login,
     "require_admin_login() in app.py must redirect when there is no valid admin session."),
    ("Login with invalid credentials", test_login_invalid_credentials,
     "login() must use check_password_hash and show 'Incorrect username or password'."),
    ("Username case sensitivity", test_username_case_sensitivity,
     "Usernames are compared exactly; do not lower-case them in login()."),
    ("Login with valid credentials", test_login_valid_credentials,
     "login() must set session['admin_id'] and redirect to the dashboard."),
    ("Logged-in admin adds an account", test_add_second_account,
     "register() must allow a logged-in admin to add accounts; check logged_in_admin() in routes/auth.py."),
    ("Dashboard", test_dashboard,
     "Check routes/dashboard.py and templates/dashboard.html."),
    ("Page navigation", test_page_navigation,
     "Check the sidebar links in templates/base.html and each page's <h1>."),
    ("POS sale reduces stock", test_pos_sale,
     "Check static/js/pos.js checkout and create_sale() in services/inventory.py."),
    ("Responsive layout (phone)", test_responsive_layout,
     "Look for wide elements in static/css/app.css; the sidebar uses Bootstrap offcanvas-lg."),
    ("Logout", test_logout,
     "logout() must clear the session; the Logout button posts to /logout."),
]


# ----------------------------------------------------------------------------- report
def write_report(started_at):
    passed = [r for r in results if r["passed"]]
    failed = [r for r in results if not r["passed"]]
    rows = "".join(
        f"<tr class='{'pass' if r['passed'] else 'fail'}'><td>{i}</td><td>{html.escape(r['name'])}</td>"
        f"<td>{'PASS' if r['passed'] else 'FAIL'}</td></tr>"
        for i, r in enumerate(results, 1)
    )
    failures = "".join(
        f"<div class='failure'><h3>{html.escape(r['name'])}</h3>"
        f"<p><b>Error:</b> {html.escape(r['error'])}</p>"
        f"<p><b>Recommended fix:</b> {html.escape(r['fix'])}</p>"
        f"<a href='screenshots/{r['screenshot']}'><img src='screenshots/{r['screenshot']}' alt='screenshot'></a></div>"
        for r in failed
    ) or "<p>No failures.</p>"
    page = f"""<!doctype html><html><head><meta charset="utf-8"><title>Browser Test Report</title>
<style>
 body {{ font-family: Segoe UI, Arial, sans-serif; max-width: 960px; margin: 32px auto; padding: 0 16px; color: #1d2b27; }}
 h1 {{ color: #065f46; }} .cards {{ display: flex; gap: 12px; flex-wrap: wrap; }}
 .card {{ border: 1px solid #d5e0db; border-radius: 10px; padding: 14px 20px; min-width: 140px; }}
 .card b {{ display: block; font-size: 28px; }} .ok b {{ color: #047857; }} .bad b {{ color: #b91c1c; }}
 table {{ border-collapse: collapse; width: 100%; margin-top: 20px; }}
 td, th {{ border-bottom: 1px solid #e3e9e6; padding: 8px; text-align: left; }}
 tr.pass td:last-child {{ color: #047857; font-weight: bold; }} tr.fail td:last-child {{ color: #b91c1c; font-weight: bold; }}
 .failure {{ border: 1px solid #fca5a5; background: #fef2f2; border-radius: 10px; padding: 12px 16px; margin: 12px 0; }}
 .failure img {{ max-width: 100%; border: 1px solid #ddd; margin-top: 8px; }}
</style></head><body>
<h1>PharmaCare DBMS - Browser Test Report</h1>
<p>Run on {started_at:%Y-%m-%d %H:%M} in Google Chrome (dedicated test profile) against {BASE_URL}.</p>
<div class="cards">
 <div class="card"><b>{len(results)}</b>Total tests</div>
 <div class="card ok"><b>{len(passed)}</b>Passed</div>
 <div class="card bad"><b>{len(failed)}</b>Failed</div>
</div>
<table><tr><th>#</th><th>Test</th><th>Result</th></tr>{rows}</table>
<h2>Failures, errors and recommended fixes</h2>{failures}
</body></html>"""
    with open(os.path.join(REPORT_DIR, "report.html"), "w", encoding="utf-8") as fh:
        fh.write(page)


# ----------------------------------------------------------------------------- main
def main():
    started_at = datetime.datetime.now()
    shutil.rmtree(REPORT_DIR, ignore_errors=True)
    os.makedirs(SCREENSHOT_DIR, exist_ok=True)

    print("Starting the app on a test database...")
    server = start_app_server()
    try:
        with sync_playwright() as playwright:
            # A persistent context = a real Chrome profile folder used only for testing
            browser = playwright.chromium.launch_persistent_context(
                CHROME_PROFILE,
                channel="chrome",          # the Google Chrome installed on this PC
                headless=False,            # visible window
                slow_mo=SLOW_MO_MS,
                viewport={"width": 1366, "height": 800},
            )
            page = browser.pages[0] if browser.pages else browser.new_page()
            page.set_default_timeout(10000)

            print(f"Running {len(TESTS)} tests in Chrome:\n")
            for name, test_function, fix_hint in TESTS:
                run_test(page, name, test_function, fix_hint)
            browser.close()
    finally:
        server.terminate()

    write_report(started_at)
    failed = sum(1 for r in results if not r["passed"])
    print(f"\nTotal: {len(results)}   Passed: {len(results) - failed}   Failed: {failed}")
    print("Report:", os.path.join(REPORT_DIR, "report.html"))
    sys.exit(1 if failed else 0)


if __name__ == "__main__":
    main()
