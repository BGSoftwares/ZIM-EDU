# ZIM EDU identity and school onboarding API

All endpoints are rooted at `/api/`. API authentication uses DRF token authentication. Send the token on protected requests:

```http
Authorization: Token <token>
```

## Authentication

### Sign in
`POST /api/auth/login/`

```json
{"identifier":"admin@school.co.zw","password":"your-password"}
```

The identifier accepts either the account email or username. Successful sign-in returns a token and a profile summary. Accounts cannot sign in while inactive or while their school is not approved. Login requests are throttled.

### Current account
`GET /api/auth/me/`

Returns the authenticated account's profile, role and school summary fields.

### Sign out
`POST /api/auth/logout/`

Revokes the current user's token.

### Change password
`POST /api/auth/change-password/`

```json
{"current_password":"current-password","new_password":"new-strong-password"}
```

The API validates the new password, clears the forced-change flag and rotates the token. The client must replace its stored token with the returned token.

## School onboarding

### Register a school
`POST /api/schools/register/`

```json
{
  "school_name":"Example Secondary School",
  "registration_number":"EDU-001",
  "contact_email":"office@example.co.zw",
  "contact_phone":"+263771234567",
  "address":"Masvingo, Zimbabwe",
  "admin_first_name":"Tariro",
  "admin_last_name":"Moyo",
  "admin_email":"admin@example.co.zw",
  "admin_username":"exampleadmin",
  "admin_password":"Use-a-unique-strong-password-123"
}
```

This creates a pending school and an inactive school-administrator account in one database transaction. Registration is not self-approving. A platform administrator must approve the school before the administrator can sign in.

### Platform school queue
- `GET /api/schools/platform/` — platform administrators only; optional `?status=pending`, `approved`, `suspended` or `rejected`.
- `POST /api/schools/platform/{school_uuid}/decision/` — platform administrators only.

Decision body:

```json
{"decision":"approve"}
```

Supported decisions are `approve`, `suspend` and `reject`. Approval records the approving administrator and timestamp and activates the school's registered members. Suspension/rejection disables sign-in for its members.

## School membership

- `GET /api/schools/members/` — school administrators see only members of their own approved school. Platform administrators must supply `?school={school_uuid}`.
- `POST /api/schools/members/` — school administrators can create teacher, student, parent, content-manager and finance-officer accounts inside their own school.

A newly created member is required to change their password at first sign-in. School administrators cannot assign platform-administrator or school-administrator roles.

## Roles

- `super_admin`: platform-wide administration.
- `school_admin`: administration within one approved school.
- `teacher`, `student`, `parent`, `content_manager`, `finance_officer`: school-scoped roles.

The school foreign key is assigned server-side during member creation. Clients cannot choose another school's ID when creating a member.

## Audit trail

School registration, approval, suspension, rejection and member creation are recorded in the `AuditEvent` table. Events include the actor where available, school, target, timestamp, request IP and minimal metadata. Audit records are read-only in Django admin.

## Bootstrap the first platform administrator

Run this command in the backend environment:

```bash
python manage.py createsuperuser
```

A Django superuser is treated as a platform administrator by the permission layer. Do not create a public platform-admin registration endpoint.

## Local frontend configuration

Set `VITE_API_BASE_URL=http://localhost:8000/api` in the frontend environment when the API is not at the default local address.

## Production notes

- Set a long, unique `DJANGO_SECRET_KEY`; never use the development fallback.
- Set explicit `DJANGO_ALLOWED_HOSTS`, `DJANGO_CORS_ALLOWED_ORIGINS` and `DATABASE_URL`.
- Serve the API only over HTTPS.
- Token authentication currently uses DRF's persistent tokens. Plan token rotation/revocation policy, expiry, password reset, email verification, MFA for privileged users and monitoring before public production launch.
- School isolation is enforced in the membership endpoint in this milestone. Every future school-owned queryset, detail lookup, background job, export and file access must independently enforce tenant scoping and object-level authorization.
