# Step 1 — Database Setup Implementation Plan

## Scope

Implement the SQLite data layer for Spendly in two files only:

- `database/db.py` — implement `get_db()`, `init_db()`, `seed_db()`
- `app.py` — initialize and seed the database on startup

No routes, templates, static files, dependencies, or new files. Existing placeholder routes stay unchanged.

## Key Decisions

- **Database filename:** `expense_tracker.db` in the project root. The spec allows `spendly.db` or `expense_tracker.db`, and `.gitignore` only ignores `expense_tracker.db`.
- **Absolute path:** Resolve the project root from `database/db.py` via `Path(__file__).resolve().parent.parent / "expense_tracker.db"` so the app works regardless of current working directory.
- **Python compatibility:** The active venv is Python 3.9.6 despite `AGENTS.md` assuming 3.10+. Avoid 3.10-only syntax (`match`, `X | Y` type unions).
- **Connection model:** `get_db()` returns a fresh `sqlite3.Connection`; it does not cache on Flask `g`. Callers own closing connections. `init_db()` and `seed_db()` open and close their own connections in `try/finally`.
- **Startup timing:** Call `init_db()` and `seed_db()` inside `with app.app_context():` at module import time in `app.py`, so the database is ready for `python app.py`, `flask run`, and test imports.

## Step 1 — Implement `database/db.py`

### Imports and constant

- `sqlite3`
- `from datetime import date`
- `from pathlib import Path`
- `from werkzeug.security import generate_password_hash`
- `DB_PATH = Path(__file__).resolve().parent.parent / "expense_tracker.db"`

### `get_db()`

Create and configure a connection:

```python
conn = sqlite3.connect(DB_PATH)
conn.row_factory = sqlite3.Row
conn.execute("PRAGMA foreign_keys = ON")
return conn
```

- `sqlite3.Row` enables dictionary-style access (`row["email"]`).
- Foreign key enforcement is enabled on every connection.

### `init_db()`

- Open a connection with `get_db()`, close it in `finally`.
- Execute static DDL using `CREATE TABLE IF NOT EXISTS` so repeated calls are safe:

```sql
CREATE TABLE IF NOT EXISTS users (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT NOT NULL,
    email TEXT UNIQUE NOT NULL,
    password_hash TEXT NOT NULL,
    created_at TEXT DEFAULT (datetime('now'))
);

CREATE TABLE IF NOT EXISTS expenses (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id INTEGER NOT NULL,
    amount REAL NOT NULL,
    category TEXT NOT NULL,
    date TEXT NOT NULL,
    description TEXT,
    created_at TEXT DEFAULT (datetime('now')),
    FOREIGN KEY (user_id) REFERENCES users (id)
);
```

- Keep `amount` as `REAL`.
- Keep `description` nullable.
- `email` is unique and not null.
- No ORM; DDL is a static script (no user input or string interpolation).

### `seed_db()`

Open a connection with `get_db()`, close it in `finally`.

1. **Idempotency check:** Run `SELECT 1 FROM users LIMIT 1`. If a row exists, return immediately without inserting anything.
2. **Demo user:** Insert with parameterized SQL:
   - `name = "Demo User"`
   - `email = "demo@spendly.com"`
   - `password_hash = generate_password_hash("demo123")`
   - Retrieve `user_id` from `cursor.lastrowid` (do not hardcode `1`).
3. **Eight sample expenses:** All linked to `user_id`, across the current month, covering all 7 fixed categories with one repeated:
   - Categories: `Food`, `Transport`, `Bills`, `Health`, `Entertainment`, `Shopping`, `Other`
   - Dates: dynamically build ISO `YYYY-MM-DD` dates in the current year/month using days `1, 4, 8, 12, 16, 20, 24, 27` (valid in every month, spread across the month).
   - Example rows:
     - Food — `24.50` — day 1
     - Transport — `12.00` — day 4
     - Bills — `85.00` — day 8
     - Health — `30.00` — day 12
     - Entertainment — `18.75` — day 16
     - Shopping — `56.20` — day 20
     - Other — `9.99` — day 24
     - Food — `14.25` — day 27
   - Include a short description for each; amounts are floats.
   - Insert all rows with `?` placeholders (`executemany` or looped `execute`).
4. **Atomicity:** Wrap the user insert and all expense inserts in one transaction (`with conn:` or explicit `commit`/`rollback`) so a partial seed cannot occur.
5. **Repeated runs:** `init_db()` and `seed_db()` must leave counts unchanged on second call (1 user, 8 expenses).

## Step 2 — Update `app.py`

- Add import near top:
  ```python
  from database.db import get_db, init_db, seed_db
  ```
  (`get_db` is imported per spec even though routes do not use it yet.)
- Immediately after `app = Flask(__name__)`, add:
  ```python
  with app.app_context():
      init_db()
      seed_db()
  ```
- Leave all routes, stub strings, and `app.run(debug=True, port=5001)` unchanged.
- Do not create `database/__init__.py`; it already exists as an empty file.

## Step 3 — Verification

Use the project venv (`venv/bin/python`). There is currently no test suite, so verify with targeted commands:

1. **Compile/import check:** `venv/bin/python -m py_compile app.py database/db.py`, then import `app` and confirm no startup errors.
2. **App smoke test:** Start the server or use Flask's test client to confirm `/`, `/register`, and `/login` return 200; confirm `expense_tracker.db` is created in the project root.
3. **Connection checks:**
   - `get_db().row_factory` gives row access by column name.
   - `PRAGMA foreign_keys` returns `1` on a fresh `get_db()` connection.
4. **Schema checks:** Query `sqlite_master` and `PRAGMA table_info` / `PRAGMA foreign_key_list(expenses)` to confirm both tables, constraints, `REAL` amount, nullable description, and `expenses.user_id → users.id` foreign key.
5. **Seed checks:**
   - Exactly 1 user: `demo@spendly.com`, `Demo User`.
   - `password_hash` is not `"demo123"` and `check_password_hash(password_hash, "demo123")` is true.
   - Exactly 8 expenses, all linked to that user.
   - All 7 categories present; one category appears twice.
   - All 8 dates match `YYYY-MM-DD`, parse as valid dates, and fall in the current month.
6. **Idempotency checks:** Call `init_db()` and `seed_db()` again; counts remain 1 user and 8 expenses.
7. **Constraint checks** (use rolled-back transactions or a temporary DB path so seeded data is not polluted):
   - Duplicate email insert raises `sqlite3.IntegrityError`.
   - Expense insert with a nonexistent `user_id` raises `sqlite3.IntegrityError` when using `get_db()`.
   - Invalid SQL raises a clear `sqlite3` error.
8. **Git check:** `git status` shows only `database/db.py` and `app.py` modified; `expense_tracker.db` stays untracked/ignored. `.opencode/` and `AGENTS.md` are pre-existing untracked items.

## Definition of Done

- [ ] Database file created automatically on app startup.
- [ ] `users` and `expenses` tables exist with specified columns, defaults, and constraints.
- [ ] Demo user exists with a Werkzeug-hashed password.
- [ ] 8 sample expenses exist across all 7 categories with current-month ISO dates.
- [ ] Repeated `init_db()` / `seed_db()` calls do not duplicate data.
- [ ] App starts and serves existing routes without errors.
- [ ] Foreign keys are enforced on every `get_db()` connection.
- [ ] All SQL uses parameterized queries (except static DDL).

## Out of Scope / Notes

- Do not implement or alter stub routes (`/logout`, `/profile`, `/expenses/add`, `/expenses/<id>/edit`, `/expenses/<id>/delete`).
- Do not modify templates or fix unrelated template issues (e.g., hardcoded links in `base.html`).
- No new pip packages, no ORM, no JS framework changes.
- `CREATE TABLE IF NOT EXISTS` does not migrate an incompatible pre-existing DB. If a stale local `expense_tracker.db` exists with the wrong schema, delete it and restart; it is gitignored.
- If any user row already exists, `seed_db()` intentionally returns without adding demo expenses, per spec.
