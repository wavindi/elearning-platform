# Step Academy — E-Learning Platform

[![tests](https://github.com/wavindi/elearning-platform/actions/workflows/tests.yml/badge.svg)](https://github.com/wavindi/elearning-platform/actions/workflows/tests.yml)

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

- `frontend/en/` — complete English LTR experience
- `frontend/ar/` — complete Arabic RTL experience
- `frontend/index.html` — language selector

Both languages share the same backend and database.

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
├── en/
│   ├── index.html
│   └── architecture.html
└── ar/
    ├── index.html
    └── architecture.html
backend/
├── server.py
├── requirements.txt
├── .env.example
└── tests/
deploy/
├── Caddyfile.example
├── run-local.sh
└── step-academy.service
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

The tests cover authentication, family privacy, courses, tests, lesson booking, resources, messages, progress, and role authorization.

### Browser tests

Playwright opens the real pages, in English and Arabic, on desktop and phone sizes. With the backend's virtual environment active:

```bash
cd e2e
npm ci
npx playwright install chromium
npm test
```

Each run starts its own server with a temporary demo database.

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
