"""Bagian pengujian nonfungsional (Tabel 3.8) yang dapat diotomatiskan.
KNF-01 di sini hanya mengukur waktu di sisi server; pengukuran resmi (NF-01) dilakukan pada alamat publik
dengan tab Network di Developer Tools peramban. KNF-02 (SUS) dan KNF-03 (kompatibilitas) diuji manual."""
import time

from conftest import daftar, kirim, masuk, token, wav_bytes
from web.models import Pengguna, RiwayatKlasifikasi


def test_knf01_waktu_klasifikasi_berkas_5_detik(pengguna):
    client, t = pengguna
    data = wav_bytes(5.0)
    kirim(client, t, data, "pemanasan.wav")
    t0 = time.perf_counter()
    r = kirim(client, t, data, "lima_detik.wav")
    assert r.request.path == "/klasifikasi/hasil"
    assert time.perf_counter() - t0 < 3.0


def test_tambahan_tetap_berjalan_setelah_berkas_tidak_valid(pengguna):
    client, t = pengguna
    for data, nama in [(b"\x89PNG" + b"\x00" * 60, "a.png"), (b"", "b.wav"),
                       (wav_bytes(0.9), "c.wav"), (wav_bytes(5.1), "d.wav")]:
        r = kirim(client, t, data, nama)
        assert r.status_code == 200 and r.request.path == "/klasifikasi"
    r = kirim(client, t, wav_bytes(2.0), "sah.wav")
    assert r.request.path == "/klasifikasi/hasil"


def test_knf04a_kata_sandi_disimpan_sebagai_hash(client, app):
    daftar(client)
    with app.app_context():
        h = Pengguna.query.first().kata_sandi_hash
    assert "rahasia123" not in h and h.startswith(("scrypt:", "pbkdf2:"))


def test_knf04b_halaman_utama_dan_riwayat_tanpa_login_dialihkan(client):
    for url in ["/beranda", "/klasifikasi", "/klasifikasi/hasil", "/riwayat", "/riwayat/1"]:
        r = client.get(url)
        assert r.status_code == 302 and "/login" in r.headers["Location"], url


def test_knf04c_tidak_ada_sumber_pihak_ketiga(pengguna):
    client, t = pengguna
    for url in ["/beranda", "/klasifikasi", "/riwayat"]:
        r = client.get(url)
        assert "default-src 'self'" in r.headers["Content-Security-Policy"]
        html = r.get_data(as_text=True)
        assert "http://" not in html and "https://" not in html, url


def test_keamanan_post_tanpa_token_csrf_ditolak(pengguna):
    client, t = pengguna
    assert client.post("/riwayat/hapus-semua").status_code == 400


def test_keamanan_riwayat_pengguna_lain_tidak_dapat_diakses(client, app):
    daftar(client, email="a@contoh.com"); masuk(client, email="a@contoh.com")
    t = token(client, "/klasifikasi")
    kirim(client, t, wav_bytes(2.0), "milik_a.wav")
    client.post("/riwayat/simpan", data={"csrf_token": t})
    with app.app_context():
        rid = RiwayatKlasifikasi.query.first().id_riwayat
    client.post("/logout", data={"csrf_token": t})
    daftar(client, email="b@contoh.com"); masuk(client, email="b@contoh.com")
    t = token(client, "/klasifikasi")
    assert client.get(f"/riwayat/{rid}").status_code == 404
    assert client.post(f"/riwayat/{rid}/hapus", data={"csrf_token": t}).status_code == 404
    assert "milik_a.wav" not in client.get("/riwayat").get_data(as_text=True)


def test_keamanan_login_tidak_mengalihkan_ke_situs_luar(client):
    daftar(client)
    t = token(client, "/login")
    r = client.post("/login?next=https://situs-jahat.example/", data={
        "csrf_token": t, "email": "made@contoh.com", "kata_sandi": "rahasia123"})
    assert r.headers["Location"].endswith("/beranda")
