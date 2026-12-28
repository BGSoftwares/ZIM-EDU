from rest_framework.throttling import AnonRateThrottle

class LoginRateThrottle(AnonRateThrottle):
    scope = "login"


class PasswordResetRateThrottle(AnonRateThrottle):
    scope = "password_reset"

from rest_framework.throttling import ScopedRateThrottle


class MfaChallengeRateThrottle(ScopedRateThrottle):
    scope = "mfa_challenge"


class MfaRateThrottle(ScopedRateThrottle):
    scope = "mfa"
