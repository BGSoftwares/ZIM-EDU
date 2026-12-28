# ZIM EDU Digital Resource Library

The resource library is implemented as a private, school-scoped file service. Resource metadata is stored in the `LearningResource` model; the original file is stored through Django's configured `default_storage`.

## Supported material

- Textbooks and study notes
- Past examination papers and marking guides
- Video lesson files (MP4)
- Flashcards, worked examples and other approved materials
- PDF, Microsoft Office, JPG/JPEG and PNG documents

Uploads are limited to 50 MB. The API checks the extension and basic file signature before accepting a file. The browser-supplied MIME type is not trusted for delivery; downloads are returned as attachments with `application/octet-stream` and `X-Content-Type-Options: nosniff`.

## Review lifecycle

1. A school administrator or content manager uploads a resource.
2. The resource is saved as `pending` and is not visible to learners.
3. An authorised school content manager or administrator publishes or rejects it.
4. Rejection requires a reason. Only pending resources can be published or rejected.
5. Published resources may be archived. Archived resources are not visible to learners.

Review and download events are recorded in the school audit log.

## API

All endpoints are under `/api/schools/resources/` and require an authenticated member of an approved school.

| Method | Endpoint | Purpose |
|---|---|---|
| GET | `/api/schools/resources/` | List visible resources |
| POST | `/api/schools/resources/` | Upload a resource (multipart form) |
| POST | `/api/schools/resources/{id}/review/` | Publish, reject or archive |
| GET | `/api/schools/resources/{id}/download/` | Download after access checks |

List filters: `search`, `category`, `subject`, `grade`, `class_group` and `academic_year`.

## Access rules

- School administrators and content managers can manage resources within their own approved school.
- Content managers can read academic subject, grade, class and year metadata but cannot change academic configuration.
- Teachers can access published general resources, resources for their assigned classes and resources for grades where they have teaching allocations.
- Students can access published general resources, resources for their active class enrolments and resources for their enrolled grades.
- Parents and guardians can access published general resources and class/grade resources relevant to learners explicitly linked to their parent account.
- Every list and download starts with the authenticated user's school ID. Cross-school records are not returned.

## Deployment and storage

The default development configuration stores uploads under `backend/media`. In production:

- Mount `MEDIA_ROOT` on persistent storage or configure a private object-storage backend.
- Do not expose the media directory as a public static directory or create public object URLs.
- Keep download access behind the authenticated API endpoint; if object storage is used, use private objects and short-lived signed access only after the API authorises the user.
- Back up uploaded files together with the database and test restoration.
- Configure reverse-proxy request-size limits to match the 50 MB application limit.
- Scan uploads with an antivirus/malware service before publication in production. File signatures and extensions are only basic validation and do not prove that a document is safe.
- Monitor storage capacity and define retention/deletion rules before operating at scale.

The existing resource schema is in migration `0004_learning_resource.py`. This hardening and usability update does not require another database migration.
