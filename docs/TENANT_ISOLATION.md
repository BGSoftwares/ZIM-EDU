# Tenant isolation regression coverage

ZIM EDU serves multiple schools from one application. Every school-owned API must derive the tenant boundary from the authenticated account, not from a client-supplied school identifier.

The automated API regression suite in `schools.test_tenant_isolation` verifies that:

- A school administrator's academic list and detail endpoints expose only records belonging to that administrator's school.
- A school administrator cannot change the school-member listing by adding another school's ID to the query string.
- Resource catalogues are restricted to the authenticated school.
- Cross-school resource download and moderation requests return not found rather than confirming or exposing another school's records.
- Learners cannot discover or download resources belonging to another school.

The assessment and AI tutor suites also contain cross-school checks for assessment attempts, question/subject selection, tutor subjects, and indexed knowledge retrieval.

## Engineering rule

For each new school-owned endpoint:

1. Scope the base queryset with the authenticated user's `school_id` before applying user-controlled filters.
2. Validate every related object against the same school before creating or updating records.
3. Return a non-disclosing not-found response for foreign object identifiers where appropriate.
4. Add tests using at least two approved schools and attempt access with a user from the other school.
5. Keep platform-administrator cross-school operations explicit, separately permissioned, and auditable.

These tests are regression protection, not a substitute for a full penetration test or database-level row security. New endpoints and background jobs must follow the same tenant-scoping rule.
