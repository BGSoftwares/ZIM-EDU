# ZIM EDU learning resources

## Upload and moderation
School administrators and school content managers can upload resources through the authenticated API at `/api/schools/resources/`. Uploads accept PDF, Office documents, JPEG/PNG images and MP4 files up to 50 MB. Every upload is placed in the pending-review queue; it is not visible to learners until a school content manager or school administrator publishes it.

Resources can optionally be associated with a subject, grade, class group and academic year. All selected academic records must belong to the uploader's school, and class/grade/year combinations are checked for consistency.

## Access and downloads
The API does not return a public media URL. Files are downloaded through `/api/schools/resources/<id>/download/`, which checks the authenticated user's school and access to the resource. Students must be actively enrolled in a class for class-restricted resources. Teachers must have a teaching allocation for that class. Parents must be linked to a learner who is actively enrolled in that class. Published general resources are visible to active members of the same approved school.

Downloads are streamed as attachments with private/no-store cache headers and `X-Content-Type-Options: nosniff`. Upload, moderation and download events are recorded in the audit log.

## Deployment requirements
- Keep `MEDIA_ROOT` on private persistent storage. Do not expose the media directory through a public static web server or public object-storage bucket.
- Back up the media storage together with the database; database backups alone do not preserve uploaded resource files.
- Configure reverse-proxy request-body limits consistently with the 50 MB application limit.
- Use HTTPS in production and monitor storage capacity.
- For horizontally scaled deployments, replace local media storage with a private object-storage backend and short-lived, authenticated delivery. Do not put storage credentials or provider secrets in Vite environment variables.

## Current limitations
The current library provides moderated file uploads and authenticated downloads. Interactive flashcards, video playback, in-browser document viewing, resumable downloads, malware scanning and fine-grained paid entitlements are not yet implemented.
