"""
app/core/security.py

WHY HASH PASSWORDS AT ALL, AND WHY bcrypt SPECIFICALLY?
----------------------------------------------------------
Never store a plaintext password anywhere, ever -- if your database
leaks (and databases do leak), every user's real password leaks with
it, and most people reuse passwords across sites. Hashing is one-way:
you can check "does this password match?" without ever being able to
recover the original password from the stored hash.

Why bcrypt over a general-purpose hash like SHA-256? SHA-256 is FAST --
which is exactly wrong for passwords. A fast hash lets an attacker who
steals your database try billions of password guesses per second.
bcrypt is deliberately SLOW and has a tunable "cost factor" you can
increase over time as hardware gets faster, keeping brute-forcing
impractical. This is a very standard interview question: "how would you
store user passwords?" -- the answer is always "a slow, salted hash
like bcrypt/argon2/scrypt, never plain or fast-hashed."

SALTING happens automatically inside `bcrypt.hashpw` -- a random value
mixed into each hash so two users with the same password get completely
different stored hashes -- another thing you should be able to explain
but never have to hand-roll yourself.

A REAL DEPENDENCY-ROT LESSON FROM BUILDING THIS FILE:
--------------------------------------------------------
`requirements.txt` originally pinned `passlib[bcrypt]==1.7.4`, the
"standard" FastAPI-tutorial choice for years. But passlib hasn't been
updated since 2020, and it broke against the modern `bcrypt` package
(>=4.1) that pip installs today -- passlib's version-detection code
called `bcrypt.__about__.__version__`, an attribute recent bcrypt
versions removed. This is EXACTLY the kind of "tutorial code doesn't
run anymore" problem you hit constantly in real backend work: pinned
versions in a requirements.txt drift apart from each other over time.
The fix here is to drop the unmaintained wrapper and call the actively-
maintained `bcrypt` library directly -- one less moving part, one less
compatibility seam to break later.
"""

import bcrypt

# bcrypt truncates/rejects passwords over 72 BYTES (not characters --
# multi-byte UTF-8 characters count for more than 1 byte each). This is
# a bcrypt algorithm limitation, not a passlib quirk, so encoding to
# bytes and slicing defensively belongs here regardless of which
# wrapper library we use.
_MAX_PASSWORD_BYTES = 72


def hash_password(plain_password: str) -> str:
    password_bytes = plain_password.encode("utf-8")[:_MAX_PASSWORD_BYTES]
    hashed = bcrypt.hashpw(password_bytes, bcrypt.gensalt())
    return hashed.decode("utf-8")


def verify_password(plain_password: str, hashed_password: str) -> bool:
    password_bytes = plain_password.encode("utf-8")[:_MAX_PASSWORD_BYTES]
    return bcrypt.checkpw(password_bytes, hashed_password.encode("utf-8"))
