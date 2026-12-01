import hashlib
import hmac
import secrets


def password_hash(password, salt=None):
    salt = salt or secrets.token_hex(16)
    digest = hashlib.pbkdf2_hmac("sha256", password.encode(), bytes.fromhex(salt), 600_000)
    return f"{salt}:{digest.hex()}"


def password_matches(password, stored):
    salt, _ = stored.split(":", 1)
    return hmac.compare_digest(password_hash(password, salt), stored)


def token_digest(token):
    return hashlib.sha256(token.encode()).hexdigest()


def current_user(db, request):
    token = request.cookies.get("finance_session")
    if token:
        return db.execute(
            """SELECT u.id, u.email, u.initial_balance FROM users u
               JOIN sessions s ON s.user_id = u.id
               WHERE s.digest = %s AND s.expires_at > now()""",
            (token_digest(token),),
        ).fetchone()
    return None
