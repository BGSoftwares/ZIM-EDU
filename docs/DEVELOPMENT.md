# Local development

## Prerequisites
- Python 3.11 or newer
- Node.js 20 or newer
- npm

PostgreSQL is recommended for shared development and production. SQLite is used automatically for a local quick start when DATABASE_URL is not set.

## Backend
1. Copy the root `.env.example` to `.env` and set a unique DJANGO_SECRET_KEY.
2. Create and activate a virtual environment.
3. Install dependencies: `pip install -r backend/requirements.txt`.
4. Run migrations: `python backend/manage.py migrate`.
5. Start the API: `python backend/manage.py runserver`.

Health endpoint: `GET http://localhost:8000/api/health/`.

## Frontend
1. Enter `frontend/`.
2. Install dependencies: `npm install`.
3. Start Vite: `npm run dev`.
4. Open `http://localhost:5173`.

## Security
- Never commit a real `.env` file or production credentials.
- Replace the development secret before deployment.
- Configure explicit allowed hosts and CORS origins.
- Use PostgreSQL for production.
- Enable HTTPS and secure cookies in production.

## Current scope
This milestone provides the application shell and a minimal API health endpoint. Authentication, tenant-aware school data, academic management, resource delivery, AI, payments and reporting are planned milestones, not completed functionality.
