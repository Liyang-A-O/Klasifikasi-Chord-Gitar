"""Blackbox testing BB-01 sampai BB-25 sesuai Tabel 3.5.

Jalankan dari folder chord-classifier:   pytest -v
Setiap fungsi diberi nama sesuai kode skenario agar hasilnya mudah disalin ke Tabel 4.x.
"""
import json
import subprocess
from datetime import datetime, timedelta
from pathlib import Path

import pytest
import soundfile as sf

from conftest import ROOT, SANDI, daftar, kirim, masuk, token, wav_bytes
from web.models import Chord, Pengguna, RiwayatKlasifikasi, db


# ---------------------------------------------------------------- autentikasi (KF-01..03)
def test_bb01_registrasi_data_sah(client, app):
    r = daftar(client)
    assert r.request.path == "/login"
    assert "Akun berhasil dibuat" in r.get_data(as_text=True)
    with app.app_context():
        assert Pengguna.query.filter_by(email="made@contoh.com").count() == 1


def test_bb02_registrasi_surel_terdaftar(client, app):
    daftar(client)
    r = daftar(client, nama="Orang Lain")
    assert "Surel sudah terdaftar" in r.get_data(as_text=True)
    with app.app_context():
        assert Pengguna.query.count() == 1


def test_bb03_registrasi_sandi_7_karakter(client, app):
    r = daftar(client, sandi="abc1234")
    assert "Kata sandi minimal 8 karakter" in r.get_data(as_text=True)
    with app.app_context():
        assert Pengguna.query.count() == 0


def test_bb04_registrasi_konfirmasi_berbeda(client, app):
    r = daftar(client, sandi="rahasia123", konfirmasi="rahasia124")
    assert "Konfirmasi kata sandi tidak sesuai" in r.get_data(as_text=True)
    with app.app_context():
        assert Pengguna.query.count() == 0


def test_bb05_login_benar(client):
    daftar(client)
    r = masuk(client)
    assert r.request.path == "/beranda"
    assert "Kenali Chord Gitar Anda dari Suaranya" in r.get_data(as_text=True)


def test_bb06_login_sandi_salah(client):
    daftar(client)
    r = masuk(client, sandi="salahsekali")
    html = r.get_data(as_text=True)
    assert r.request.path == "/login"
    assert "Surel atau kata sandi tidak sesuai" in html


def test_bb07_akses_klasifikasi_tanpa_login(client):
    r = client.get("/klasifikasi")
    assert r.status_code == 302 and "/login" in r.headers["Location"]


def test_bb08_logout(pengguna):
    client, t = pengguna
    r = client.post("/logout", data={"csrf_token": t}, follow_redirects=True)
    assert r.request.path == "/login"
    assert client.get("/beranda").status_code == 302          # sesi sudah berakhir


# ---------------------------------------------------------------- masukan audio (KF-04..06)
def test_bb09_unggah_wav_sah(pengguna):
    client, t = pengguna
    r = kirim(client, t, wav_bytes(2.4), "Am_real_07.wav", url="/klasifikasi/periksa")
    assert r.status_code == 200 and r.json["ok"]
    assert r.json["info"]["nama"] == "Am_real_07.wav"
    assert r.json["info"]["ringkas"] == "Durasi 2,40 detik, sampling rate 44.100 Hz, mono"


def test_bb10_unggah_png(pengguna):
    client, t = pengguna
    png = b"\x89PNG\r\n\x1a\n" + b"\x00" * 100
    r = kirim(client, t, png, "gambar.png", url="/klasifikasi/periksa")
    assert not r.json["ok"] and "Format berkas tidak didukung" in r.json["pesan"]
    r = kirim(client, t, png, "gambar.png")                    # kirim langsung juga ditolak
    assert "Format berkas tidak didukung" in r.get_data(as_text=True)


def test_bb11_unggah_8mb(pengguna):
    client, t = pengguna
    besar = wav_bytes(durasi=47.6, sr=44100, kanal=2)          # sekitar 8 MB
    assert len(besar) > 8 * 1000 * 1000
    r = kirim(client, t, besar, "besar.wav", url="/klasifikasi/periksa")
    assert not r.json["ok"] and "melebihi 5 MB" in r.json["pesan"]
    r = kirim(client, t, besar, "besar.wav")
    assert "Ukuran berkas melebihi 5 MB" in r.get_data(as_text=True)


def test_bb12_unggah_0kb(pengguna):
    client, t = pengguna
    r = kirim(client, t, b"", "kosong.wav", url="/klasifikasi/periksa")
    assert not r.json["ok"] and "Berkas tidak valid" in r.json["pesan"]
    r = kirim(client, t, b"RIFF\x00\x00\x00\x00WAVEbukan-audio" + b"\x00" * 40, "rusak.wav", url="/klasifikasi/periksa")
    assert not r.json["ok"] and "Berkas tidak valid" in r.json["pesan"]


@pytest.mark.parametrize("kode,durasi,diterima", [
    ("BB-13", 0.9, False), ("BB-14", 1.0, True), ("BB-15", 5.0, True), ("BB-16", 5.1, False)])
def test_bb13_16_batas_durasi(pengguna, kode, durasi, diterima):
    client, t = pengguna
    r = kirim(client, t, wav_bytes(durasi), f"durasi_{durasi}.wav", url="/klasifikasi/periksa")
    assert r.json["ok"] is diterima, kode
    if not diterima:
        assert "di luar ketentuan" in r.json["pesan"]


def test_bb17_rekaman_mikrofon(pengguna, tmp_path):
    """Berkas dibentuk dengan kode recorder.js yang sama (dijalankan di Node.js), lalu dikirim.
    Pengujian akses mikrofon itu sendiri tetap dilakukan manual di peramban."""
    client, t = pengguna
    js = (ROOT / "web" / "static" / "js" / "recorder.js").read_text(encoding="utf-8")
    keluaran = tmp_path / "rekaman.wav"
    skrip = js + f"""
    const r = new window.PerekamWav({{ maksDetik: 5, onSelesai: async (file, durasi) => {{
        require('fs').writeFileSync({json.dumps(str(keluaran))}, Buffer.from(await file.arrayBuffer()));
    }} }});
    const sr = 48000, n = 3 * sr, s = new Float32Array(n);
    for (let i = 0; i < n; i++) s[i] = 0.3 * Math.sin(2 * Math.PI * 261.63 * i / sr) * Math.exp(-i / sr);
    Object.assign(r, {{ aktif: true, potongan: [s], jumlah: n, ctx: {{ sampleRate: sr, close() {{}} }},
        proses: {{ disconnect() {{}} }}, sumber: {{ disconnect() {{}} }}, stream: {{ getTracks: () => [] }} }});
    r.berhenti();
    """
    try:
        subprocess.run(["node", "-e", "globalThis.window = globalThis;" + skrip], check=True, timeout=30)
    except FileNotFoundError:
        pytest.skip("Node.js tidak terpasang")
    info = sf.info(str(keluaran))
    assert info.channels == 1 and info.samplerate == 48000 and abs(info.duration - 3.0) < 1e-6
    r = kirim(client, t, keluaran.read_bytes(), "rekaman_20261130_101500.wav", url="/klasifikasi/periksa")
    assert r.json["ok"]


def test_bb18_klasifikasi_tanpa_berkas(pengguna):
    client, t = pengguna
    r = kirim(client, t, b"", nama=None)
    assert "Berkas belum dipilih" in r.get_data(as_text=True)


# ---------------------------------------------------------------- klasifikasi & riwayat (KF-07..14)
def test_bb19_klasifikasi_berkas_sah(pengguna):
    client, t = pengguna
    r = kirim(client, t, wav_bytes(2.4), "C_sintetis.wav")
    html = r.get_data(as_text=True)
    assert r.request.path == "/klasifikasi/hasil"
    assert "Chord Terdeteksi" in html and "Tingkat keyakinan" in html
    assert html.count('class="batang"') == 5                    # lima kelas teratas
    with client.session_transaction() as s:
        h = s["hasil"]
    assert h["chord"] in ["Am", "Bb", "Bdim", "C", "Dm", "Em", "F", "G"]
    assert abs(sum(p for _, p in h["top5"]) - 1) < 0.2 and 0 < h["keyakinan"] <= 1


def test_bb20_simpan_ke_riwayat(pengguna, app):
    client, t = pengguna
    kirim(client, t, wav_bytes(2.4), "C_sintetis.wav")
    with app.app_context():
        assert RiwayatKlasifikasi.query.count() == 0             # tidak tersimpan otomatis
    r = client.post("/riwayat/simpan", data={"csrf_token": t}, follow_redirects=True)
    assert r.request.path == "/riwayat" and "C_sintetis.wav" in r.get_data(as_text=True)
    with app.app_context():
        assert RiwayatKlasifikasi.query.count() == 1


def isi_riwayat(app, email, data):
    """Siapkan data riwayat langsung di basis data: data = [(nama_berkas, chord, menit_lalu)]."""
    with app.app_context():
        p = Pengguna.query.filter_by(email=email).first()
        for nama, chord, menit in data:
            c = Chord.query.filter_by(nama_chord=chord).first()
            db.session.add(RiwayatKlasifikasi(
                id_pengguna=p.id_pengguna, id_model=app.config["ID_MODEL_AKTIF"], id_chord_prediksi=c.id_chord,
                nama_berkas_uji=nama, tingkat_keyakinan=0.9, peluang_teratas=json.dumps([[chord, 0.9]]),
                waktu_klasifikasi=datetime.now() - timedelta(minutes=menit)))
        db.session.commit()


def baris(html):
    import re
    return re.findall(r"<td>([^<]+\.wav)</td>", html)


def test_bb21_tampil_riwayat_milik_sendiri_terbaru_di_atas(pengguna, app, client):
    c, t = pengguna
    isi_riwayat(app, "made@contoh.com", [("lama.wav", "C", 30), ("baru.wav", "G", 1), ("tengah.wav", "Am", 10)])
    # pengguna lain dengan riwayatnya sendiri
    with app.app_context():
        db.session.add(Pengguna(nama_lengkap="Lain", email="lain@contoh.com", kata_sandi_hash="x"))
        db.session.commit()
    isi_riwayat(app, "lain@contoh.com", [("milik_orang_lain.wav", "C", 0)])
    html = c.get("/riwayat").get_data(as_text=True)
    assert baris(html) == ["baru.wav", "tengah.wav", "lama.wav"]


def test_bb22_cari_nama_berkas(pengguna, app):
    c, t = pengguna
    isi_riwayat(app, "made@contoh.com", [("Am_real_07.wav", "Am", 3), ("G_virtual_12.wav", "G", 2),
                                         ("rekaman_003.wav", "Dm", 1)])
    html = c.get("/riwayat?q=real").get_data(as_text=True)
    assert baris(html) == ["Am_real_07.wav"]


def test_bb23_saring_chord_am(pengguna, app):
    c, t = pengguna
    isi_riwayat(app, "made@contoh.com", [("a1.wav", "Am", 3), ("c1.wav", "C", 2), ("a2.wav", "Am", 1)])
    html = c.get("/riwayat?chord=Am").get_data(as_text=True)
    assert baris(html) == ["a2.wav", "a1.wav"]


def test_bb24_hapus_satu(pengguna, app):
    c, t = pengguna
    isi_riwayat(app, "made@contoh.com", [("a.wav", "Am", 2), ("b.wav", "C", 1)])
    with app.app_context():
        rid = RiwayatKlasifikasi.query.filter_by(nama_berkas_uji="a.wav").first().id_riwayat
    r = c.post(f"/riwayat/{rid}/hapus", data={"csrf_token": t}, follow_redirects=True)
    assert baris(r.get_data(as_text=True)) == ["b.wav"]


def test_bb25_hapus_semua(pengguna, app):
    c, t = pengguna
    isi_riwayat(app, "made@contoh.com", [("a.wav", "Am", 2), ("b.wav", "C", 1)])
    r = c.post("/riwayat/hapus-semua", data={"csrf_token": t}, follow_redirects=True)
    html = r.get_data(as_text=True)
    assert baris(html) == [] and "Belum ada riwayat klasifikasi" in html
