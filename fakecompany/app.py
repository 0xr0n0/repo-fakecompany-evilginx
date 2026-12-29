#!/usr/bin/env python3
"""
fakecompany.com — the "real" company intranet (mock).

A small login portal protected by a password AND a TOTP second factor
(Google Authenticator compatible). It exists so the evilginx lesson has a
realistic upstream to phish.

The lesson: evilginx sits *between* the victim's browser and this app, so
when the victim completes the full login (password + 6-digit code) evilginx
quietly captures the *post-2FA session cookie*. The attacker then replays
that cookie from a clean browser and is logged in — without ever knowing
the password or the TOTP code.

Demo account:  alice / password123
TOTP secret:   printed at startup and on /enroll (scan into Google Authenticator)
Flag:          shown on /dashboard
"""

import io
import os

import pyotp
import qrcode
import qrcode.image.svg
from flask import (
    Flask,
    Response,
    redirect,
    render_template,
    request,
    session,
    url_for,
)

# --------------------------------------------------------------------------
# Configuration (all overridable via environment)
# --------------------------------------------------------------------------
FLAG = os.environ.get("FLAG", "RDTM{2fa_byp4ss3d_w1th_c00k13_r3pl4y}")
USER = os.environ.get("DEMO_USER", "alice")
PASSWORD = os.environ.get("DEMO_PASSWORD", "password123")
TOTP_SECRET = os.environ.get("TOTP_SECRET", "MFRGGZDFMZTWQ2LKNNWG23TPOBYXE43U")
ISSUER = os.environ.get("TOTP_ISSUER", "FakeCompany")

# Scope the session cookie to the whole company domain. Besides being
# realistic, this makes evilginx capture it as a ".fakecompany.com" auth
# token (cookies without a Domain attribute are keyed by bare hostname).
SESSION_COOKIE_DOMAIN = os.environ.get("SESSION_COOKIE_DOMAIN", ".fakecompany.com")

HOST = os.environ.get("HOST", "0.0.0.0")
PORT = int(os.environ.get("PORT", "443"))
TLS_CERT = os.environ.get("TLS_CERT", "/certs/fakecompany.com/fullchain.pem")
TLS_KEY = os.environ.get("TLS_KEY", "/certs/fakecompany.com/privkey.pem")

app = Flask(__name__)
app.secret_key = os.environ.get("SECRET_KEY", "fakecompany-demo-secret-key-change-me")
app.config["SESSION_COOKIE_DOMAIN"] = SESSION_COOKIE_DOMAIN


def otpauth_uri() -> str:
    return pyotp.totp.TOTP(TOTP_SECRET).provisioning_uri(
        name=USER, issuer_name=ISSUER
    )


# --------------------------------------------------------------------------
# Routes
# --------------------------------------------------------------------------
@app.route("/")
def index():
    return redirect(url_for("login"))


@app.route("/login", methods=["GET", "POST"])
def login():
    error = None
    if request.method == "POST":
        username = request.form.get("username", "")
        password = request.form.get("password", "")
        if username == USER and password == PASSWORD:
            session.clear()
            session["pre2fa"] = username
            return redirect(url_for("two_factor"))
        error = "Invalid username or password."
    return render_template("login.html", error=error)


@app.route("/2fa", methods=["GET", "POST"])
def two_factor():
    if "pre2fa" not in session:
        return redirect(url_for("login"))

    error = None
    if request.method == "POST":
        code = request.form.get("code", "")
        if pyotp.TOTP(TOTP_SECRET).verify(code, valid_window=1):
            # Full authentication succeeded -> issue the real session cookie.
            # This is the cookie evilginx captures and the attacker replays.
            session.pop("pre2fa", None)
            session["user"] = USER
            return redirect(url_for("dashboard"))
        error = "Invalid authentication code."

    return render_template("totp.html", error=error, secret=TOTP_SECRET)


@app.route("/enroll")
def enroll():
    return render_template("enroll.html", uri=otpauth_uri(), secret=TOTP_SECRET)


@app.route("/enroll/qr.svg")
def enroll_qr():
    img = qrcode.make(otpauth_uri(), image_factory=qrcode.image.svg.SvgPathImage)
    buf = io.BytesIO()
    img.save(buf)
    return Response(buf.getvalue(), mimetype="image/svg+xml")


@app.route("/dashboard")
def dashboard():
    if "user" not in session:
        return redirect(url_for("login"))
    return render_template("dashboard.html", user=session["user"], flag=FLAG)


@app.route("/logout")
def logout():
    session.clear()
    return redirect(url_for("login"))


if __name__ == "__main__":
    print(f"[*] fakecompany.com mock portal")
    print(f"[*] user={USER}  password={PASSWORD}")
    print(f"[*] TOTP secret={TOTP_SECRET}")
    print(f"[*] otpauth URI={otpauth_uri()}")
    print(f"[*] listening on https://{HOST}:{PORT}")
    app.run(host=HOST, port=PORT, ssl_context=(TLS_CERT, TLS_KEY), debug=False)
