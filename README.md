# Step Academy — E-Learning Platform

A bilingual, mobile-first mathematics teaching platform with dedicated **teacher**, **parent**, and **student** portals.

## Features

### Teacher

- Dashboard with student, group, lesson, correction, and message totals
- Student profiles with parents, groups, tests, lessons, courses, resources, progress, and private notes
- Groups and group-wide content assignment
- Lesson calendar and direct student/group scheduling
- Courses/series containing videos, PDFs, links, exercises, and homework
- Weekly tests with MCQ auto-scoring and written-answer correction
- Resource library, announcements, messages, and progress tracking

### Parent

- Weekly child summary, next lesson, meeting link, latest score, and teacher note
- Calendar and prior/upcoming lessons
- Test results and teacher feedback
- Assigned courses, videos, PDFs, homework, and links
- Visual skill progress
- Parent-to-teacher messaging

### Student

- Child-friendly dashboard
- Upcoming lesson and join link
- Assigned courses with unlocked/locked lessons
- Tests, results, homework, videos, resources, and teacher messages

## Languages

- `frontend/en/` — English LTR
- `frontend/fr/` — French LTR
- `frontend/ar/` — Arabic RTL
- `frontend/index.html` — language selector

All three locales run the **same shared core** (`shared/app.js`, `shared/app.css`) and translate at runtime through per-locale `i18n.js` dictionaries (`shared/localize.js`). Both languages share the same backend and database. Run `python scripts/check_i18n.py` to validate dictionary health.

## Stack

```text
Browser (HTML/CSS/JavaScript)
        │ HTTPS JSON
        ▼
Caddy static hosting + reverse proxy
        │ localhost
        ▼
FastAPI / Uvicorn
        │
        ▼
SQLite + private upload directory
```

- Frontend: HTML5, responsive CSS, vanilla JavaScript
- Backend: Python 3.11, FastAPI, Pydantic
- Authentication: bcrypt + signed JWT
- Data: SQLite
- Hosting: Caddy + systemd

## Repository layout

```text
frontend/
├── index.html
├── shared/
│   ├── app.css
│   ├── app.js
│   ├── localize.js
│   └── rtl.css
├── en/
│   ├── index.html
│   ├── i18n.js
│   └── architecture.html
├── fr/ (same shape as en/)
└── ar/ (same shape as en/)
backend/
├── server.py
├── requirements.txt
├── .env.example
└── tests/
deploy/
├── Caddyfile.example
├── run-local.sh
└── step-academy.service
scripts/
└── check_i18n.py
docs/
└── ARCHITECTURE.md
```

## Local development

```bash
git clone https://github.com/wavindi/elearning-platform.git
cd elearning-platform
cp backend/.env.example backend/.env
# Replace STEP_JWT_SECRET and STEP_ADMIN_PASSWORD in backend/.env.
chmod +x deploy/run-local.sh
./deploy/run-local.sh
```

In another terminal, serve the frontend:

```bash
python3 -m http.server 8000 --directory frontend
```

The repository frontend expects `/elearning/api`. For the simplest local development, use the supplied Caddy example or change the `API` constant in both localized `index.html` files to `http://127.0.0.1:8922/api`.

## Tests

```bash
cd backend
python3 -m venv .venv
.venv/bin/pip install -r requirements.txt
STEP_DEV_MODE=true STEP_JWT_SECRET=test-secret .venv/bin/pytest -q
```

The tests cover authentication, badges, family privacy, courses, tests, lesson booking, resources, messages, progress, and role authorization.

## Deployment

1. Copy the repository to `/opt/elearning-platform`.
2. Create `backend/.env` from `.env.example`.
3. Install the Python dependencies in `backend/.venv`.
4. Install `deploy/step-academy.service`.
5. Adapt `deploy/Caddyfile.example` to your hostname.
6. Copy or serve `frontend/` as the `/elearning` web root.

## Security

- Never commit `.env`, JWT secrets, passwords, databases, uploads, or student records.
- `STEP_DEV_MODE=true` exposes credential-free role portals and seeds demo records. Use it only for demonstrations.
- Set `STEP_DEV_MODE=false` for real users.
- Use a long random `STEP_JWT_SECRET` and strong admin password.
- Add email verification, password reset, rate limiting, audit logs, backups, and strict file-level authorization before production use with children.

## Current status

This is a functional demonstration platform. It is not yet approved for production processing of children's personal information.
