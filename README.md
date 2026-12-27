# ZIM EDU

**Digital Learning for Academic Excellence.**

ZIM EDU is a Zimbabwe-focused, multi-school digital learning platform designed to connect schools, teachers, learners and parents through curriculum-aligned resources, assessments and AI-assisted learning.

## Product goals

- Support ZIMSEC and Cambridge curricula through configurable academic structures.
- Provide digital textbooks, authorised past papers, notes, video lessons, flashcards and quizzes.
- Offer a curriculum-grounded AI tutor with clear source attribution and uncertainty handling.
- Give students, teachers, parents, school administrators and platform administrators role-appropriate experiences.
- Support low-bandwidth use and offline access to previously downloaded resources.
- Provide configurable subscriptions and auditable school partnership allocations.

## Initial architecture

| Layer | Technology |
|---|---|
| Web client | React, TypeScript, Vite, Tailwind CSS |
| API | Python, Django, Django REST Framework |
| Database | PostgreSQL |
| Background processing | Celery and Redis |
| AI | Provider-agnostic LLM integration with retrieval-augmented generation |
| Testing | pytest, Django tests, frontend component tests and Playwright |
| Deployment | Docker, environment-based configuration and CI |

The first implementation milestone establishes the repository structure, Django API foundation, frontend shell, environment templates and automated checks. Production integrations (payments, AI provider credentials, object storage and email delivery) must be configured and verified before they are advertised as operational.

## Development principles

1. Enforce authorization on the server for every protected operation.
2. Scope school-owned records by institution; never trust a client-supplied school ID as authorization.
3. Keep secrets out of source control.
4. Use migrations for schema changes and back up production data before migrations.
5. Label generated learning content and distinguish it from verified examination material.
6. Do not publish copyrighted resources without permission.
7. Test real workflows; never treat placeholder screens as completed functionality.

## Local development

See [docs/DEVELOPMENT.md](docs/DEVELOPMENT.md) for setup instructions and [docs/ROADMAP.md](docs/ROADMAP.md) for implementation milestones.

## Project status

**Foundation / active development.** This repository is not yet a production-ready learning platform.
