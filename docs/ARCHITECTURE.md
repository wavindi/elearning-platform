# Architecture

## System context

```text
Teacher / Parent / Student
            │
            │ HTTPS
            ▼
     Caddy web server
     ├── /elearning/*     → bilingual static frontend
     └── /elearning/api/* → FastAPI on 127.0.0.1:8922
                                  │
                                  ├── SQLite data/step.db
                                  └── private uploads/
```

## Frontend

The frontend is a responsive single-page application built from **one shared core** with per-language runtime localization:

- `shared/app.css` — design tokens and all styles (mobile-first, safe-area aware)
- `shared/rtl.css` — Arabic-only RTL overrides, loaded by `ar/`
- `shared/app.js` — the complete application logic in English (router, views, forms)
- `shared/localize.js` — safe DOM localization layer; each locale ships an `i18n.js` dictionary (`window.I18N`) and text is translated at runtime, including dynamically rendered views (via MutationObserver)
- `en/`, `fr/`, `ar/` — thin shells holding the localized static chrome plus their dictionary

Design properties:

- English: LTR · French: LTR · Arabic: full RTL
- Desktop: fixed sidebar and multi-column dashboard
- Mobile: hidden desktop sidebar, horizontally scrollable full-role bottom navigation, single-column content, bottom-sheet forms, safe-area support
- UX layer: skeleton loaders on every view, friendly empty states with calls to action, busy-state submit buttons, optimistic lesson booking, celebration feedback for high test scores
- Dynamic layer: unread notification badges poll `/api/badges` every 15 seconds while the tab is visible; student dashboards compute stars, points and weekly streaks from real attempt data
- Teacher efficiency: correction queue of unmarked written answers, bulk assignment to several students/groups at once, client-side student search

Each role receives a dedicated menu and dashboard. Translation dictionaries are validated by `scripts/check_i18n.py`.

## Backend modules

The FastAPI modular monolith includes:

1. Authentication and JWT sessions
2. Role authorization
3. Parent-child relations
4. Student management
5. Groups and group membership
6. Tests, assignments, attempts, auto-scoring, and correction
7. Lesson slots and direct student/group scheduling
8. Courses, course lessons, and assignments
9. Resources and uploads
10. Messages and announcements
11. Progress entries and teacher notes
12. Notifications, badge polling, and dashboard summaries

## Database tables

- `users`
- `sessions` (JWT `jti` revocation)
- `parent_children`
- `groups`
- `group_members`
- `tests`
- `test_assignments`
- `test_attempts`
- `slots`
- `resources`
- `messages`
- `notifications`
- `progress`
- `courses`
- `course_lessons`
- `course_assignments`
- `teacher_notes`
- `settings`

## Authorization model

- Admin/teacher: all management operations
- Parent: linked children only
- Student: own profile and assigned content only
- Content targeting: student, group, or all students
- Mutating management routes use staff guards

## Development mode

When `STEP_DEV_MODE=true`, startup creates coherent demo data and exposes role-specific credential-free login endpoints. This is designed for UI demonstrations only.

When disabled, `STEP_JWT_SECRET` is mandatory and development login returns 404.

## Production evolution

Recommended next steps:

1. PostgreSQL and migrations
2. Object storage for uploads
3. Background jobs for reminders and email
4. Password reset and email verification
5. Audit log
6. Rate limiting
7. Per-file authorization
8. Database and upload backups
9. Privacy/consent controls for children
10. Automated accessibility and browser testing
