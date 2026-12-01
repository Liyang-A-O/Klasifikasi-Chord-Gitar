"""Aplikasi web klasifikasi chord gitar.

Menjalankan (dari folder chord-classifier):
    python web/app.py                 -> http://127.0.0.1:5000
Perintah tambahan:
    flask --app web.app impor-dataset -> isi tabel sampel_audio dan fitur dari hasil modelling
"""
import os
import secrets
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]          # folder chord-classifier/
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))


def _muat_env(berkas: Path):
    """Baca pengaturan KUNCI=nilai dari berkas .env (tanpa pustaka tambahan).
    Nilai yang sudah ada di variabel lingkungan tidak ditimpa."""
    if not berkas.exists():
        return
    for baris in berkas.read_text(encoding="utf-8-sig").splitlines():
        baris = baris.strip()
        if not baris or baris.startswith("#") or "=" not in baris:
            continue
        kunci, nilai = baris.split("=", 1)
        os.environ.setdefault(kunci.strip(), nilai.strip().strip('"').strip("'"))


_muat_env(ROOT / ".env")

from flask import Flask, flash, redirect, render_template, request, url_for  # noqa: E402
from flask_login import LoginManager, current_user, login_required  # noqa: E402
from sqlalchemy.exc import OperationalError  # noqa: E402
from werkzeug.exceptions import RequestEntityTooLarge  # noqa: E402

from web import keamanan  # noqa: E402
from web.klasifikasi.service import ChordService  # noqa: E402
from web.klasifikasi.validasi import PESAN, UKURAN_MAKS  # noqa: E402
from web.models import Pengguna, SampelAudio, db, impor_dataset, seed  # noqa: E402

login_manager = LoginManager()
login_manager.login_view = "auth.login"
login_manager.login_message = "Silakan masuk terlebih dahulu untuk membuka halaman tersebut."
login_manager.login_message_category = "info"


@login_manager.user_loader
def muat_pengguna(id_pengguna):
    return db.session.get(Pengguna, int(id_pengguna))


def _secret_key(instance: Path):
    if os.environ.get("CHORD_SECRET_KEY"):
        return os.environ["CHORD_SECRET_KEY"]
    f = instance / "secret_key"
    if not f.exists():
        f.write_text(secrets.token_hex(32))
    return f.read_text().strip()


def create_app(test_config=None):
    instance = ROOT / "web" / "instance"
    instance.mkdir(exist_ok=True)
    app = Flask(__name__, instance_path=str(instance))
    app.config.update(
        SECRET_KEY=_secret_key(instance),
        # SQLite secara bawaan; bisa diganti DBMS lain lewat variabel lingkungan, mis.
        # CHORD_DATABASE_URL=mysql+pymysql://user:sandi@localhost/chord_db
        SQLALCHEMY_DATABASE_URI=os.environ.get("CHORD_DATABASE_URL", "sqlite:///" + str(instance / "chord.db")),
        IMPOR_DATASET_OTOMATIS=True,
        ARTIFACTS_DIR=str(ROOT / "artifacts"),
        MAX_CONTENT_LENGTH=UKURAN_MAKS + 256 * 1024,   # sedikit di atas 5 MB untuk data formulir
        SESSION_COOKIE_HTTPONLY=True,
        SESSION_COOKIE_SAMESITE="Lax",
        REMEMBER_COOKIE_HTTPONLY=True,
        RIWAYAT_PER_HALAMAN=10,
    )
    if test_config:
        app.config.update(test_config)

    uri = app.config["SQLALCHEMY_DATABASE_URI"]
    if uri.startswith("mysql") and not app.config.get("TESTING"):
        try:
            import pymysql  # noqa: F401
        except ImportError:
            raise SystemExit("PyMySQL belum terpasang. Jalankan: pip install pymysql")
    if not app.config.get("TESTING"):
        from sqlalchemy.engine import make_url
        print(" * Basis data:", make_url(uri).render_as_string(hide_password=True))

    db.init_app(app)
    login_manager.init_app(app)
    keamanan.init_app(app)

    @app.template_filter("persen")
    def persen(p):
        return f"{100 * float(p):.1f}".replace(".", ",") + "%"

    @app.template_filter("waktu")
    def waktu(w, pola="%d/%m/%Y %H:%M"):
        from datetime import datetime
        return (datetime.fromisoformat(w) if isinstance(w, str) else w).strftime(pola)

    # model dimuat sekali saat aplikasi dijalankan
    app.extensions["chord_service"] = ChordService(app.config["ARTIFACTS_DIR"])

    with app.app_context():
        try:
            db.create_all()
        except OperationalError as e:
            if uri.startswith("mysql"):
                raise SystemExit(
                    "Tidak dapat terhubung ke MySQL. Pastikan MySQL di XAMPP Control Panel sudah Start "
                    "dan basis data chord_db sudah dibuat di phpMyAdmin.\nDetail: " + str(e.orig))
            raise
        app.config["ID_MODEL_AKTIF"] = seed(ROOT, app.extensions["chord_service"].cfg)
        # tabel sampel_audio dan fitur diisi dari hasil modelling saat pertama kali dijalankan
        hasil = ROOT / "modelling" / "results"
        if (app.config["IMPOR_DATASET_OTOMATIS"] and SampelAudio.query.count() == 0
                and (hasil / "metadata.csv").exists() and (hasil / "fitur.npz").exists()):
            print("Mengisi tabel sampel_audio dan fitur dari modelling/results (sekali saja)...")
            n_s, n_f = impor_dataset(ROOT)
            print(f"  {n_s} sampel_audio dan {n_f} fitur tersimpan.")

    from web.auth.routes import bp as auth_bp
    from web.klasifikasi.routes import bp as klasifikasi_bp
    from web.riwayat.routes import bp as riwayat_bp
    app.register_blueprint(auth_bp)
    app.register_blueprint(klasifikasi_bp)
    app.register_blueprint(riwayat_bp)

    @app.route("/")
    def index():
        return redirect(url_for("beranda" if current_user.is_authenticated else "auth.login"))

    @app.route("/beranda")
    @login_required
    def beranda():
        return render_template("beranda.html", aktif="beranda")

    @app.route("/favicon.ico")
    def favicon():
        return "", 204

    @app.errorhandler(RequestEntityTooLarge)
    def terlalu_besar(e):
        if request.path.endswith("/periksa"):
            return {"ok": False, "pesan": PESAN["ukuran"]}
        flash(PESAN["ukuran"], "error")
        return redirect(url_for("klasifikasi.halaman"))

    @app.errorhandler(400)
    def permintaan_salah(e):
        return render_template("galat.html", kode=400, pesan=e.description), 400

    @app.errorhandler(404)
    def tidak_ditemukan(e):
        return render_template("galat.html", kode=404, pesan="Halaman atau data tidak ditemukan."), 404

    @app.cli.command("impor-dataset")
    def perintah_impor():
        """Isi tabel sampel_audio dan fitur dari modelling/results."""
        n_sampel, n_fitur = impor_dataset(ROOT)
        print(f"{n_sampel} sampel_audio dan {n_fitur} fitur tersimpan.")

    return app


if __name__ == "__main__":
    create_app().run(host="127.0.0.1", port=5000, debug=False)
