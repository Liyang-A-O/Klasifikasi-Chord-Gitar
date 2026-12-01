"""Riwayat klasifikasi: simpan, tampil, cari, saring, hapus (KF-11 sampai KF-14).

Setiap kueri selalu dibatasi pada id_pengguna yang sedang login, sehingga pengguna
tidak dapat melihat atau menghapus riwayat milik pengguna lain.
"""
import json
from datetime import datetime

from flask import Blueprint, abort, current_app, flash, redirect, render_template, request, session, url_for
from flask_login import current_user, login_required

from web.models import Chord, RiwayatKlasifikasi, db

bp = Blueprint("riwayat", __name__, url_prefix="/riwayat")


def _milik_saya():
    return RiwayatKlasifikasi.query.filter_by(id_pengguna=current_user.id_pengguna)


@bp.route("/simpan", methods=["POST"])
@login_required
def simpan():
    h = session.pop("hasil", None)
    if not h:
        flash("Tidak ada hasil klasifikasi yang dapat disimpan.", "error")
        return redirect(url_for("klasifikasi.halaman"))
    chord = Chord.query.filter_by(nama_chord=h["chord"]).first()
    db.session.add(RiwayatKlasifikasi(
        id_pengguna=current_user.id_pengguna, id_model=current_app.config["ID_MODEL_AKTIF"],
        id_chord_prediksi=chord.id_chord, nama_berkas_uji=h["nama_berkas"],
        tingkat_keyakinan=h["keyakinan"], peluang_teratas=json.dumps(h["top5"]),
        waktu_klasifikasi=datetime.now()))
    db.session.commit()
    flash("Hasil klasifikasi tersimpan ke riwayat.", "sukses")
    return redirect(url_for("riwayat.daftar"))


@bp.route("")
@login_required
def daftar():
    q = request.args.get("q", "").strip()
    chord = request.args.get("chord", "").strip()
    halaman = max(request.args.get("halaman", 1, type=int), 1)

    kueri = _milik_saya()
    if q:
        # tanda % dan _ pada kata kunci diperlakukan sebagai karakter biasa
        aman = q.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")
        kueri = kueri.filter(RiwayatKlasifikasi.nama_berkas_uji.ilike(f"%{aman}%", escape="\\"))
    if chord:
        kueri = kueri.join(Chord).filter(Chord.nama_chord == chord)
    kueri = kueri.order_by(RiwayatKlasifikasi.waktu_klasifikasi.desc(), RiwayatKlasifikasi.id_riwayat.desc())
    hal = kueri.paginate(page=halaman, per_page=current_app.config["RIWAYAT_PER_HALAMAN"], error_out=False)
    return render_template("riwayat.html", aktif="riwayat", hal=hal, q=q, chord=chord,
                           daftar_chord=[c.nama_chord for c in Chord.query.order_by(Chord.id_chord)],
                           total_semua=_milik_saya().count())


@bp.route("/<int:id_riwayat>")
@login_required
def lihat(id_riwayat):
    r = _milik_saya().filter_by(id_riwayat=id_riwayat).first_or_404()
    h = {"nama_berkas": r.nama_berkas_uji, "chord": r.chord.nama_chord, "keyakinan": r.tingkat_keyakinan,
         "top5": r.top5, "waktu": r.waktu_klasifikasi.isoformat(timespec="seconds")}
    return render_template("hasil.html", aktif="riwayat", h=h, dari_riwayat=True)


@bp.route("/<int:id_riwayat>/hapus", methods=["POST"])
@login_required
def hapus(id_riwayat):
    r = _milik_saya().filter_by(id_riwayat=id_riwayat).first()
    if r is None:
        abort(404)
    db.session.delete(r)
    db.session.commit()
    flash("Satu data riwayat telah dihapus.", "sukses")
    kembali = request.form.get("kembali", "")
    if not kembali.startswith("/riwayat") or kembali.startswith("//"):
        kembali = url_for("riwayat.daftar")
    return redirect(kembali)


@bp.route("/hapus-semua", methods=["POST"])
@login_required
def hapus_semua():
    n = _milik_saya().delete(synchronize_session=False)
    db.session.commit()
    flash(f"{n} data riwayat telah dihapus.", "sukses")
    return redirect(url_for("riwayat.daftar"))
