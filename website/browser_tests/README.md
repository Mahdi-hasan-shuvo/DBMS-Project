# Browser tests (real Google Chrome)

`run_browser_tests.py` tests the real PharmaCare website in a **visible Chrome window**, the way a user would.

## Run

From the `website` folder:

```powershell
.venv\Scripts\python -m pip install -r browser_tests\requirements.txt   # first time only
.venv\Scripts\python browser_tests\run_browser_tests.py
```

Then open `browser_tests\report\report.html`.

## What happens

1. The script starts the website on http://127.0.0.1:5055 with a **separate test database**
   (`browser_tests/test_data/`). Your real data in `instance/` is never touched.
2. Chrome opens with its own profile folder (`browser_tests/chrome-test-profile/`),
   so your personal Chrome profile, bookmarks and logins are not used.
3. The tests run one after another, slowed down so you can watch.
4. When a test fails, a screenshot is saved in `report/screenshots/`.
5. `report/report.html` shows total / passed / failed, each failure's error,
   its screenshot and a recommended fix.

## The 18 tests (in order)

| # | Test | Checks |
|---|---|---|
| 1 | Registration page | With no admin yet, every page goes to /register |
| 2 | Empty form validation | Browser blocks it, and the server rejects it too |
| 3 | Invalid email | Browser rejects `not-an-email`; server rejects `admin@nodot` |
| 4 | Mobile number | Fewer than 7 digits is rejected |
| 5 | Password length | Under 8 characters is rejected |
| 6 | Password confirmation | Different passwords are rejected |
| 7 | Admin account creation | Valid details create the admin |
| 8 | Register button | Login page has "Create New Account"; /register opens when logged out |
| 9 | Protected pages | Pages redirect to /login when not logged in |
| 10 | Invalid login | Wrong password and unknown user are rejected |
| 11 | Case sensitivity | `ADMIN` does not log in as `admin` |
| 12 | Valid login | Correct details open the dashboard |
| 13 | Add another account | Logged-in admin adds `staff2`, who can then log in |
| 14 | Dashboard | Title, summary cards, chart and admin name show |
| 15 | Page navigation | Every sidebar link opens the right page |
| 16 | POS sale | Selling 2 units reduces the stock by 2 |
| 17 | Responsive layout | No sideways scrolling at phone width; ☰ menu opens |
| 18 | Logout | Logout returns to /login and pages are blocked again |

The tests build on each other (register, then log in, then use the app, then log out),
so they always run in this order on a fresh test database.

## Settings

At the top of `run_browser_tests.py`:
- `SLOW_MO_MS`: pause between actions (set to `0` for full speed)
- `ADMIN`: the test admin account
