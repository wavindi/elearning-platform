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

The frontend is a responsive single-page application implemented separately for English and Arabic:

- English: LTR
- Arabic: RTL with a safe DOM localization layer
- Desktop: fixed sidebar and multi-column dashboard
- Mobile: hidden desktop sidebar, horizontally scrollable full-role bottom navigation, single-column content, bottom-sheet forms, safe-area support

Each role receives a dedicated menu and dashboard.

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
12. Notifications and dashboard summaries

## Database tables

- `users`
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
