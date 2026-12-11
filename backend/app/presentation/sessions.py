"""The login cookie, with its deadline inside it.

Starlette's SessionMiddleware keeps the session in a signed cookie, and signs it with the TIME IT WAS MADE: a
cookie that seems to come from the future is refused. So when the server's clock jumps back (WSL and virtual
machines correct their clock in jumps; a server can too, after a pause or a time correction), every cookie signed
in the last moments looks "from the future", and people are logged out. That made random tests fail (#14).

Here the cookie carries its DEADLINE instead ("valid until"), as a JWT does with `exp`: the only check is "is now
before the deadline?". A clock going back only makes "now" earlier, so it can never log anyone out. The cookie is
still signed with SECRET_KEY: nobody can change the session or move the deadline.

The cookie is signed again on every answer, so the deadline moves forward each time: a login lasts
SESSION_MAX_AGE after the last visit, as before.
"""
import time

import itsdangerous
from starlette.middleware.sessions import SessionMiddleware as _StarletteSessions
from starlette.types import ASGIApp


class DeadlineSigner:
    """Signs "<data>.<deadline>"; `unsign` checks the signature, then that the deadline hasn't passed."""

    def __init__(self, secret_key: str, max_age: int):
        self.max_age = max_age
        # its own salt: a cookie signed the old way (with the time it was made) is simply not valid here
        self._signer = itsdangerous.Signer(secret_key, salt="session-deadline")

    def sign(self, value: bytes) -> bytes:
        deadline = int(time.time()) + self.max_age
        return self._signer.sign(value + b"." + str(deadline).encode())

    def unsign(self, signed: bytes, max_age: int | None = None) -> bytes:
        """The session data, or itsdangerous.BadSignature (Starlette then starts an empty session: logged out)."""
        value = self._signer.unsign(signed)                    # raises BadSignature if anything was changed
        data, _, deadline = value.rpartition(b".")
        if not deadline.isdigit():
            raise itsdangerous.BadSignature("no deadline")
        if time.time() > int(deadline):
            raise itsdangerous.SignatureExpired("the login has expired")
        return data


class SessionMiddleware(_StarletteSessions):
    """Starlette's session middleware, with the deadline signer."""

    def __init__(self, app: ASGIApp, secret_key: str, max_age: int, **kwargs):
        super().__init__(app, secret_key=secret_key, max_age=max_age, **kwargs)
        self.signer = DeadlineSigner(str(secret_key), max_age)
