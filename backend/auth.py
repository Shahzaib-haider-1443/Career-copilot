"""Auth module: sign up, log in, bearer-token sessions."""
import hashlib
import os
import secrets
import sqlite3

from fastapi import APIRouter, Depends, Header, HTTPException
from pydantic import BaseModel

from db import db

router = APIRouter(prefix="/api", tags=["auth"])


def hash_pw(password, salt=None):
    salt = salt or secrets.token_hex(16)
    h = hashlib.pbkdf2_hmac("sha256", password.encode(), bytes.fromhex(salt), 100_000)
    return h.hex(), salt


class Auth(BaseModel):
    name: str = ""
    email: str
    password: str


@router.post("/register")
def register(a: Auth):
    if not a.name.strip():
        raise HTTPException(400, "Name is required")
    if len(a.password) < 6:
        raise HTTPException(400, "Password must be at least 6 characters")
    pw_hash, salt = hash_pw(a.password)
    con = db()
    is_first = con.execute("SELECT COUNT(*) c FROM users").fetchone()["c"] == 0
    try:
        cur = con.execute("INSERT INTO users(name,email,pw_hash,pw_salt,is_admin) VALUES(?,?,?,?,?)",
                          (a.name.strip(), a.email.lower().strip(), pw_hash, salt, 1 if is_first else 0))
    except sqlite3.IntegrityError:
        raise HTTPException(400, "An account with this email already exists")
    token = secrets.token_hex(16)
    con.execute("INSERT INTO tokens(token,user_id) VALUES(?,?)", (token, cur.lastrowid))
    return {"token": token, "name": a.name.strip(), "is_admin": is_first}


@router.post("/login")
def login(a: Auth):
    con = db()
    row = con.execute("SELECT * FROM users WHERE email=?", (a.email.lower().strip(),)).fetchone()
    if not row or hash_pw(a.password, row["pw_salt"])[0] != row["pw_hash"]:
        raise HTTPException(401, "Email or password is incorrect")
    token = secrets.token_hex(16)
    con.execute("INSERT INTO tokens(token,user_id) VALUES(?,?)", (token, row["id"]))
    return {"token": token, "name": row["name"], "is_admin": bool(row["is_admin"])}


def user(authorization: str = Header(None)):
    if not authorization or not authorization.startswith("Bearer "):
        raise HTTPException(401, "Log in first")
    token = authorization.removeprefix("Bearer ").strip()
    row = db().execute(
        "SELECT u.id,u.name,u.email,u.is_admin FROM tokens t JOIN users u ON u.id=t.user_id WHERE t.token=?",
        (token,)).fetchone()
    if not row:
        raise HTTPException(401, "Session expired, log in again")
    return dict(row)


def admin(u=Depends(user)):
    if not u["is_admin"]:
        raise HTTPException(403, "Admin access only")
    return u
