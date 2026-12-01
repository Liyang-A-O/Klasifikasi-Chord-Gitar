"""Registrasi, login, dan logout (KF-01 sampai KF-03)."""
import re
from urllib.parse import urlsplit

from flask import Blueprint, flash, redirect, render_template, request, url_for
from flask_login import current_user, login_required, login_user, logout_user
from werkzeug.security import check_password_hash, generate_password_hash

from web.models import Pengguna, db

bp = Blueprint("auth", __name__)
POLA_EMAIL = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")


@bp.route("/registrasi", methods=["GET", "POST"])
def registrasi():
    if current_user.is_authenticated:
        return redirect(url_for("beranda"))
    isian = {"nama_lengkap": "", "email": ""}
    if request.method == "POST":
        nama = request.form.get("nama_lengkap", "").strip()
        email = request.form.get("email", "").strip().lower()
        sandi = request.form.get("kata_sandi", "")
        konfirmasi = request.form.get("konfirmasi_kata_sandi", "")
        isian = {"nama_lengkap": nama, "email": email}

        galat = None
        if not nama or not email or not sandi or not konfirmasi:
            galat = "Seluruh kolom wajib diisi."
        elif len(nama) > 100:
            galat = "Nama lengkap maksimal 100 karakter."
        elif not POLA_EMAIL.match(email) or len(email) > 100:
            galat = "Format surel tidak valid."
        elif len(sandi) < 8:
            galat = "Kata sandi minimal 8 karakter."
        elif sandi != konfirmasi:
            galat = "Konfirmasi kata sandi tidak sesuai."
        elif Pengguna.query.filter_by(email=email).first():
            galat = "Surel sudah terdaftar. Gunakan surel lain atau masuk dengan akun tersebut."

        if galat:
            flash(galat, "error")
        else:
            db.session.add(Pengguna(nama_lengkap=nama, email=email,
                                    kata_sandi_hash=generate_password_hash(sandi)))
            db.session.commit()
            flash("Akun berhasil dibuat. Silakan masuk.", "sukses")
            return redirect(url_for("auth.login"))
    return render_template("registrasi.html", isian=isian)


@bp.route("/login", methods=["GET", "POST"])
def login():
    if current_user.is_authenticated:
        return redirect(url_for("beranda"))
    email = ""
    if request.method == "POST":
        email = request.form.get("email", "").strip().lower()
        sandi = request.form.get("kata_sandi", "")
        p = Pengguna.query.filter_by(email=email).first()
        if p and check_password_hash(p.kata_sandi_hash, sandi):
            login_user(p, remember=bool(request.form.get("ingat_saya")))
            tujuan = request.args.get("next", "")
            # hanya izinkan pengalihan ke alamat di server ini sendiri
            if not tujuan or urlsplit(tujuan).netloc or not tujuan.startswith("/"):
                tujuan = url_for("beranda")
            return redirect(tujuan)
        # pesan sengaja tidak menyebut bagian mana yang salah (Subbab 3.8.1)
        flash("Surel atau kata sandi tidak sesuai.", "error")
    return render_template("login.html", email=email)


@bp.route("/lupa-sandi")
def lupa_sandi():
    return render_template("lupa_sandi.html")


@bp.route("/logout", methods=["POST"])
@login_required
def logout():
    logout_user()
    flash("Anda telah keluar.", "info")
    return redirect(url_for("auth.login"))
