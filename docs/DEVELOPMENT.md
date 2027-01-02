# Local development

## Prerequisites

- Python 3.11 or newer
- Node.js 20 or newer
- npm

PostgreSQL is recommended for shared development and production. SQLite is selected automatically for a local quick start when `DATABASE_URL` is empty.

## Backend setup

1. Copy the root `.env.example` to `.env`.
2. Set a unique, randomly generated `DJANGO_SECRET_KEY`. Keep the real `.env` file out of version control.
3. Create and activate a Python virtual environment.
4. Install dependencies:

   ```bash
   pip install -r backend/requirements.txt
   ```

5. Apply migrations and run checks:

   ```bash
   python backend/manage.py check
   python backend/manage.py makemigrations --check --dry-run
   python backend/manage.py migrate
   python backend/manage.py test
   ```

6. Start the API:

   ```bash
   python backend/manage.py runserver
   ```

Health endpoint: `GET http://localhost:8000/api/health/`.

## Frontend setup

1. Enter `frontend/`.
2. Install dependencies:

   ```bash
   npm install
   ```

3. Set `VITE_API_BASE_URL` in the root `.env` if the API is not running at `http://localhost:8000/api`.
4. Start the development server:

   ```bash
   npm run dev
   ```

5. Open `http://localhost:5173`.

Create a production frontend build with `npm run build`.

## Implemented application areas

The current codebase includes:

- Session-based authentication, logout, current-user profile, forced temporary-password change and expiring password-reset tokens.
- Multi-school registration and platform-admin approval lifecycle.
- School-scoped member management and audit events.
- Academic years, terms, curricula, grades/forms, subjects, topics, objectives, classes, enrolments, teacher allocations and parent–student links.
- Moderated learning-resource uploads, metadata search and permission-checked downloads.
- Assessment creation, question banks, learner attempts, objective auto-marking, teacher marking and role-scoped results.
- Learning analytics and role-specific dashboard panels.
- A backend-only AI tutor integration with approved-resource retrieval, source-aware responses and generated practice questions.

Consult `docs/ROADMAP.md` for outstanding work. A feature should be considered complete only when its authorization, validation, tests, frontend integration, error handling and documentation are verified.

## Environment and security

- Never commit `.env`, API keys, SMTP credentials, production database URLs or other secrets.
- AI provider credentials are read by Django only. Do not add secrets to `VITE_*` variables; Vite variables are exposed to the browser bundle.
- Set `DJANGO_DEBUG=false`, a strong `DJANGO_SECRET_KEY`, explicit `DJANGO_ALLOWED_HOSTS`, CORS origins and CSRF trusted origins for deployment.
- Use PostgreSQL and persistent private media storage in production.
- Serve the application over HTTPS. Production settings enable secure session and CSRF cookies and SSL redirection by default.
- Keep uploaded learning resources private and publish only material for which the school has distribution rights.
- Back up the database and verify a restore before applying production schema migrations.

## Continuous integration

GitHub Actions runs Django system checks, migration consistency checks, migrations and backend tests, followed by the TypeScript/Vite production build. A successful CI run is necessary but does not replace deployment-specific security, backup, accessibility and performance checks.

## Project status

ZIM EDU is in active development and is not yet production-ready. Payment processing, subscription entitlements, email verification, multi-factor authentication, video/flashcard experiences, low-bandwidth download improvements, production monitoring and deployment/restore drills remain outstanding. External integrations must not be advertised as operational until their credentials and end-to-end workflows have been configured and verified.


## Redis and background workers

For local development, the default cache is process-local memory. To run Redis and asynchronous tasks, use Docker Compose, which starts Redis, the API, a Celery worker and one Celery Beat scheduler. The worker runs the daily subscription-notification command through a retrying task. See [Performance and scaling](PERFORMANCE_AND_SCALING.md) for cache policy, k6 testing, database index validation and horizontal scaling requirements.
