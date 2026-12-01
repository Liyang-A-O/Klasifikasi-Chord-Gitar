"""Halaman klasifikasi: unggah atau rekam audio, validasi, klasifikasi, dan hasil (KF-04 sampai KF-10)."""
from datetime import datetime

from flask import Blueprint, current_app, flash, redirect, render_template, request, session, url_for
from flask_login import login_required

from web.klasifikasi.service import RekamanTerlaluPendek
from web.klasifikasi.validasi import PESAN, ValidasiGagal, validasi

bp = Blueprint("klasifikasi", __name__, url_prefix="/klasifikasi")


def _ambil_berkas():
    """Berkas dari kolom 'berkas' (unggah maupun hasil rekaman). Mengembalikan (nama, isi)."""
    f = request.files.get("berkas")
    if f is None or not f.filename:
        return "", b""
    nama = f.filename.replace("\\", "/").split("/")[-1][:100]
    return nama, f.read()


@bp.route("", methods=["GET"])
@login_required
def halaman():
    return render_template("klasifikasi.html", aktif="klasifikasi")


@bp.route("/periksa", methods=["POST"])
@login_required
def periksa():
    """Validasi saat berkas dipilih, agar keterangan berkas tampil sebelum diklasifikasikan."""
    nama, data = _ambil_berkas()
    try:
        info = validasi(nama, data)
    except ValidasiGagal as e:
        return {"ok": False, "pesan": str(e)}          # 200 agar konsol peramban bersih
    return {"ok": True, "info": info.as_dict()}


@bp.route("", methods=["POST"])
@login_required
def proses():
    nama, data = _ambil_berkas()
    try:
        validasi(nama, data)                                        # KF-06
        hasil = current_app.extensions["chord_service"].klasifikasi_bytes(data)   # KF-07 s.d. KF-09
    except (ValidasiGagal, RekamanTerlaluPendek) as e:
        flash(str(e), "error")
        return redirect(url_for("klasifikasi.halaman"))
    except Exception:
        current_app.logger.exception("Klasifikasi gagal")
        flash(PESAN["rusak"], "error")
        return redirect(url_for("klasifikasi.halaman"))
    # hasil belum disimpan ke riwayat; disimpan hanya bila pengguna menekan tombol simpan
    session["hasil"] = {"nama_berkas": nama, "chord": hasil["chord"], "keyakinan": hasil["keyakinan"],
                        "top5": hasil["top5"], "waktu": datetime.now().isoformat(timespec="seconds"),
                        "waktu_proses": round(hasil["waktu_proses"], 3)}
    return redirect(url_for("klasifikasi.hasil"))


@bp.route("/hasil")
@login_required
def hasil():
    h = session.get("hasil")
    if not h:
        return redirect(url_for("klasifikasi.halaman"))
    return render_template("hasil.html", aktif="klasifikasi", h=h, dari_riwayat=False)
