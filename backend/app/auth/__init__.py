"""Authentication and authorization.

* ``passwords`` – Argon2 hashing.
* ``sessions``  – server-side session tokens.
* ``throttle``  – failed-login throttling.
* ``scope``     – academic-scope validation and the view/manage matching rules.
* ``deps``      – FastAPI dependencies (current user, role checks).

Every permission decision goes through ``scope`` and ``deps`` so the rules
stay explicit and live in one place.
"""
