import io
import re
import sys
from pathlib import Path

import numpy as np
import pytest
import soundfile as sf

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from web.app import create_app  # noqa: E402

SANDI = "rahasia123"


# ---------------------------------------------------------------------------------------
# Pembuat berkas WAV uji (tanpa dataset)
# ---------------------------------------------------------------------------------------
NADA = {"C": 261.63, "E": 329.63, "G": 392.00, "A": 220.00, "D": 293.66, "F": 349.23, "B": 246.94}


def chord_sintetis(nada=("C", "E", "G"), durasi=2.4, sr=44100, kanal=1):
    """Bunyi menyerupai gitar: tiap nada punya 6 harmonik dan meluruh setelah dipetik."""
    t = np.arange(int(round(durasi * sr))) / sr
    y = np.zeros_like(t)
    for n in nada:
        f0 = NADA[n]
        for h in range(1, 7):
            y += (0.6 ** h) * np.sin(2 * np.pi * f0 * h * t)
    y *= np.exp(-1.2 * t) * 0.3
    if kanal == 2:
        y = np.stack([y, y], axis=1)
    return y, sr


def wav_bytes(durasi=2.4, sr=44100, kanal=1, nada=("C", "E", "G"), subtype="PCM_16"):
    y, sr = chord_sintetis(nada, durasi, sr, kanal)
    buf = io.BytesIO()
    sf.write(buf, y, sr, format="WAV", subtype=subtype)
    return buf.getvalue()


# ---------------------------------------------------------------------------------------
# Aplikasi dan klien
# ---------------------------------------------------------------------------------------
@pytest.fixture
def app(tmp_path):
    return create_app({"TESTING": True, "IMPOR_DATASET_OTOMATIS": False, "SQLALCHEMY_DATABASE_URI": f"sqlite:///{tmp_path / 'uji.db'}"})


@pytest.fixture
def client(app):
    return app.test_client()


def token(client, path="/login"):
    html = client.get(path).get_data(as_text=True)
    m = re.search(r'name="csrf_token" value="([^"]+)"', html)
    return m.group(1)


def daftar(client, email="made@contoh.com", nama="Made Pemelajar", sandi=SANDI, konfirmasi=None):
    t = token(client, "/registrasi")
    return client.post("/registrasi", data={"csrf_token": t, "nama_lengkap": nama, "email": email,
                                            "kata_sandi": sandi, "konfirmasi_kata_sandi": konfirmasi or sandi},
                       follow_redirects=True)


def masuk(client, email="made@contoh.com", sandi=SANDI):
    t = token(client, "/login")
    return client.post("/login", data={"csrf_token": t, "email": email, "kata_sandi": sandi},
                       follow_redirects=True)


@pytest.fixture
def pengguna(client):
    """Klien yang sudah terdaftar dan login. Mengembalikan (client, csrf_token)."""
    daftar(client)
    masuk(client)
    return client, token(client, "/klasifikasi")


def kirim(client, t, data, nama="uji.wav", url="/klasifikasi", ikuti=True):
    berkas = {"berkas": (io.BytesIO(data), nama)} if nama is not None else {}
    return client.post(url, data={"csrf_token": t, **berkas}, headers={"X-CSRF-Token": t},
                       content_type="multipart/form-data", follow_redirects=ikuti)
