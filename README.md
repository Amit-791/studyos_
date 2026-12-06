# StudyOS Web

**Live website:** https://studyos-peach-mu.vercel.app

Log in with a username and password. No email needed.

A study planner. Sign up, add your courses with their credits, add tasks with their grading
weightage, and the app ranks what to do first. Enter your marks to see what you still need in each
course, and predict your SGPA and CGPA.

- **backend/**: FastAPI + SQLAlchemy + Alembic + bcrypt + JWT (Python). SQLite locally, Postgres online
- **frontend/**: React + Vite (Node.js)

## What you need installed

- Python 3.10 or newer
- Node.js 20 or newer (https://nodejs.org)

## Run it (two terminals)

### Terminal 1: backend

```
cd backend
python -m venv .venv
.venv\Scripts\activate          # Mac/Linux: source .venv/bin/activate
pip install -r requirements.txt
copy .env.example .env          # Mac/Linux: cp .env.example .env
```

Open `backend/.env` and set `SECRET_KEY`. Generate a value with:

```
python -c "import secrets; print(secrets.token_urlsafe(48))"
```

Then start the server:

```
uvicorn main:app --reload
```

The API runs at http://127.0.0.1:8000 and its test page is at http://127.0.0.1:8000/docs

### Terminal 2: frontend

```
cd frontend
npm install
npm run dev
```

Open http://localhost:5173 in your browser, create an account, and start with **Courses**.

Pages: **Tasks** (ranked list), **Plan** (daily study schedule, overload and crunch-week warnings, calendar export),
**Depends** (task dependencies and a "what if I delay this?" simulator), **Log** (study time, weekly totals, streak),
**Courses** (credits, target, where you stand, curriculum upload), **CGPA** (predictor).

Other features: username login (no email), a recovery code to reset a forgotten password, login rate limiting and lockout, share a task with a
classmate using an 8-letter code, install as an app (PWA).

Database changes are applied with `alembic upgrade head` (run it after pulling new versions).

### Tests

```
cd backend
pytest -q                                   # SQLite
TEST_DATABASE_URL=postgresql://user@host/db pytest -q   # optional, Postgres
```

202 tests pass on both.

### Putting it online

See **DEPLOY.md** (Neon + Render + Vercel, all free).

If your backend is not at `http://127.0.0.1:8000`, copy `frontend/.env.example` to `frontend/.env` and
change `VITE_API_URL`.

## How priority works

`priority = weightage x course credits / days left`

- **weightage** is the percent of the course grade the task is worth (0 to 100)
- **credits** come from the course, entered once
- a task due today or overdue counts as 1 day left

Each task also shows a `why` line, for example `30% of grade x 4 credits, 3 days left`.
The formula lives in `backend/priority.py`.

### Targets change the priority

If a course has a **target** (percent of the whole course you aim for), the priority is multiplied by a
risk factor worked out from the marks you have already scored:

| Situation | Factor |
|-----------|--------|
| No target | 1.0 (unchanged) |
| Target already secured, or no marks left to win | 0.25 |
| Otherwise | 0.5 + needed / 100, between 0.5 and 1.5 |

"needed" is the percent you must score on the remaining marks to reach the target. The `why` line says
which case applies, for example `needs 67.5% on the rest (x1.18)`. The maths is in `backend/standing.py`.

## Marks, standing and CGPA

- **Score:** when a task is graded, enter the percent you got. That finishes the task and updates the
  course standing: `earned = sum(weightage x score / 100)`.
- **Standing** (Courses page): points earned, how much of the course is graded, and what you need on the rest
  to reach your target. It also warns if your task weightages add up to more than 100%.
- **CGPA page:** pick an expected grade per course. SGPA is the credit-weighted average of the grade points.
  Add your earlier CGPA and credits to get the new CGPA, or enter a target CGPA to see the SGPA you need.
- **Grading scale:** `backend/grading.py` uses AA=10, AB=9, BB=8, BC=7, CC=6, CD=5, DD=4, F=0. Change
  `GRADE_SCALE` there if your college uses different letters or points.
- The percentage target and the grade are your own estimates. Grades are often relative, so treat the
  numbers as guidance, not a promise.

## Backend routes

| Method | Route            | What it does                                   |
|--------|------------------|------------------------------------------------|
| POST   | `/auth/signup`   | Create an account (username + password), returns a recovery code |
| POST   | `/auth/recover`  | New password using the recovery code           |
| POST   | `/auth/login`    | Returns a login token                          |
| GET    | `/auth/me`       | The logged-in user (needs the token)           |
| GET/PATCH | `/profile`    | Your branch and institute                      |
| GET/POST  | `/semesters`  | List or add semesters (one is "current")       |
| PATCH/DELETE | `/semesters/{id}` | Make current, rename, or delete (not the current one) |
| POST   | `/courses`       | Add a course (credits, difficulty 1-5, hours/week, class strength, code) in a semester |
| GET    | `/courses`       | Courses of a semester (`?semester_id=`, default current) |
| PATCH  | `/courses/{id}`  | Change a course, or move it to another semester |
| DELETE | `/courses/{id}`  | Delete a course and its tasks                  |
| GET    | `/courses/standing` | Marks earned and what you still need, per course |
| POST   | `/curriculum/scan`  | Upload a typed curriculum PDF, get a draft of the semester plan back (saves nothing) |
| POST   | `/curriculum/apply` | Save the courses you confirmed (creates missing semesters, skips duplicates) |
| POST   | `/tasks`         | Add a task (course, type, weightage, deadline) |
| POST   | `/tasks/bulk`    | Add up to 30 tasks at once (all or nothing)    |
| GET    | `/tasks`         | Your tasks, highest priority first             |
| PATCH  | `/tasks/{id}`    | Edit a task or mark it done                    |
| DELETE | `/tasks/{id}`    | Delete a task                                  |
| GET    | `/cgpa`          | SGPA and CGPA from your expected grades (`?target_cgpa=8.5` adds the SGPA you need) |
| PUT    | `/cgpa/previous` | Save your CGPA and credits from earlier semesters |
| DELETE | `/cgpa/previous` | Clear them                                     |
| GET    | `/grading-scale` | Grade letters and points                       |
| GET    | `/health`        | Checks the server is running                   |

Send the token as the header `Authorization: Bearer <token>`.

## Tests

Backend (140+ tests; the scanner tests use a real curriculum PDF in `backend/tests/fixtures/`):

```
cd backend
pytest
```

## Curriculum upload

On the Courses page, **Upload curriculum** reads a *typed* PDF (one where you can select the text; scans and photos are
refused, there is no OCR). It finds the semester-wise plan table, shows every course with its credits, and saves only
what you tick. Audit courses (no grade) start unticked, electives come in as placeholders you rename later, and each
semester's credits are checked against the total printed in the PDF (a mismatch shows a warning). The file is never stored.
The reader is in `backend/curriculum_parser.py`. It was written for the IIT Jodhpur EE layout, so another branch's PDF may
need small changes: send a sample and it gets a test too.

## The database and migrations

The backend now uses **Alembic migrations**, and creates or updates the tables itself when it starts.

- If you ran an earlier version, **delete `backend/studyos.db` once** (it was made before migrations existed; the
  backend tells you this if it finds such a file). This erases test data.
- When you change `models.py`: `cd backend`, run `alembic revision --autogenerate -m "what changed"`, check the new
  file in `migrations/versions/`, then restart the backend.

## Project layout

```
studyos-web/
├── README.md
├── .gitignore
├── backend/
│   ├── main.py          starts the app
│   ├── config.py        reads settings from .env
│   ├── database.py      database connection
│   ├── models.py        tables: User, Course, Task
│   ├── schemas.py       checks incoming and outgoing data
│   ├── security.py      password hashing and login tokens
│   ├── auth.py          signup, login, /auth/me, recovery code
│   ├── courses.py       course routes
│   ├── tasks.py         task routes
│   ├── priority.py      the priority formula
│   ├── standing.py      marks earned, what is needed, risk factor
│   ├── grading.py       grade scale, SGPA and CGPA maths
│   ├── cgpa.py          CGPA routes
│   ├── requirements.txt
│   ├── .env.example
│   └── tests/
└── frontend/
    ├── index.html
    ├── package.json
    ├── vite.config.js
    ├── .env.example
    └── src/
        ├── main.jsx         starts React
        ├── App.jsx          pages and login protection
        ├── api.js           every call to the backend
        ├── auth.jsx         who is logged in
        ├── constants.js     task types and date helpers
        ├── styles.css       colors and layout
        ├── components/      Layout, TaskCard, TaskForm
        └── pages/           Login, Dashboard, Courses, Cgpa
```
