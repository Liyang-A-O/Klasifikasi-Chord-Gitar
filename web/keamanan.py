"""Perlindungan CSRF sederhana dan header keamanan (KNF-04).

- Setiap permintaan POST wajib membawa token CSRF dari sesi (kolom formulir csrf_token
  atau header X-CSRF-Token untuk permintaan fetch).
- Content-Security-Policy hanya mengizinkan sumber dari server ini sendiri, sehingga
  peramban tidak memuat skrip, gaya, atau font dari pihak ketiga dan audio tidak dapat
  dikirim ke layanan lain.
"""
import hmac
import secrets

from flask import abort, request, session

CSP = ("default-src 'self'; script-src 'self'; style-src 'self' 'unsafe-inline'; "
       "img-src 'self' data:; media-src 'self' blob:; connect-src 'self'; font-src 'self'; "
       "object-src 'none'; base-uri 'self'; form-action 'self'; frame-ancestors 'none'")


def csrf_token():
    if "_csrf" not in session:
        session["_csrf"] = secrets.token_urlsafe(32)
    return session["_csrf"]


def init_app(app):
    app.jinja_env.globals["csrf_token"] = csrf_token

    @app.before_request
    def periksa_csrf():
        if request.method == "POST" and app.config.get("CSRF_ENABLED", True):
            token = request.headers.get("X-CSRF-Token") or request.form.get("csrf_token", "")
            if not token or not hmac.compare_digest(token, session.get("_csrf", "")):
                abort(400, "Sesi formulir tidak valid. Muat ulang halaman lalu coba lagi.")

    @app.after_request
    def header_keamanan(resp):
        resp.headers.setdefault("Content-Security-Policy", CSP)
        resp.headers.setdefault("X-Content-Type-Options", "nosniff")
        resp.headers.setdefault("X-Frame-Options", "DENY")
        resp.headers.setdefault("Referrer-Policy", "same-origin")
        resp.headers.setdefault("Permissions-Policy", "microphone=(self)")
        return resp
