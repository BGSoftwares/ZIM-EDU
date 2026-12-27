# ZIM EDU session authentication

The browser application authenticates with Django sessions. It does not receive or persist API bearer tokens.

## Local development

Configure the backend environment using the example values:

- `DJANGO_CORS_ALLOWED_ORIGINS=http://localhost:5173`
- `DJANGO_CSRF_TRUSTED_ORIGINS=http://localhost:5173`
- `SESSION_COOKIE_SAMESITE=Lax`
- `CSRF_COOKIE_SAMESITE=Lax`

The frontend must use the backend API origin in `VITE_API_BASE_URL`. The browser API helper always sends credentials and obtains a CSRF token from `/api/auth/csrf/` before unsafe requests.

## Production deployment

1. Set a unique, high-entropy `DJANGO_SECRET_KEY` only in the backend deployment environment. Never put it in a `VITE_*` variable.
2. Set `DJANGO_DEBUG=false`, configure `DJANGO_ALLOWED_HOSTS`, and deploy the API behind HTTPS.
3. Set `DJANGO_CORS_ALLOWED_ORIGINS` to the exact frontend origin(s), including scheme and port.
4. Set `DJANGO_CSRF_TRUSTED_ORIGINS` to the exact trusted frontend origin(s), including scheme and port.
5. Keep `SESSION_COOKIE_HTTPONLY=true` and `CSRF_COOKIE_HTTPONLY=true`. Secure cookie flags are enabled automatically when `DEBUG=false`.
6. Prefer frontend and API hostnames under the same registrable site and use `SameSite=Lax`. If they are genuinely cross-site, set both SameSite variables to `None`; this requires HTTPS and secure cookies.
7. Do not use wildcard CORS origins with credentialed requests.

The CSRF token is returned by the bootstrap endpoint for use in the `X-CSRFToken` request header. The CSRF cookie itself remains HttpOnly. The session identifier is HttpOnly and is never read by JavaScript.

## Authentication endpoints

- `GET /api/auth/csrf/`: initialise CSRF cookie and return a masked CSRF token.
- `POST /api/auth/login/`: validate credentials and establish a Django session; CSRF required.
- `GET /api/auth/me/`: return the current session user.
- `POST /api/auth/change-password/`: update password and preserve the authenticated session; CSRF required.
- `POST /api/auth/logout/`: terminate the current session; CSRF required.

No database schema change is required for this migration.
