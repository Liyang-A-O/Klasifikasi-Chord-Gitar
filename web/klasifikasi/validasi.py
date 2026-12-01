"""Validasi masukan audio (KF-06): format WAV, ukuran maksimal 5 MB, durasi 1 sampai 5 detik.

Validasi dijalankan sebelum preprocessing. Hasilnya berupa keterangan berkas yang
ditampilkan di halaman klasifikasi (nama, durasi, sampling rate, jumlah kanal).
"""
import io
from dataclasses import dataclass

import soundfile as sf

UKURAN_MAKS = 5 * 1024 * 1024          # 5 MB
DURASI_MIN, DURASI_MAKS = 1.0, 5.0     # detik
TOLERANSI = 1e-3                       # pembulatan jumlah sampel (mis. 1,0 detik = 44.100 sampel)

PESAN = {
    "kosong_pilihan": "Berkas belum dipilih. Pilih berkas WAV atau rekam audio terlebih dahulu.",
    "format": "Format berkas tidak didukung. Gunakan berkas berformat WAV.",
    "ukuran": "Ukuran berkas melebihi 5 MB.",
    "rusak": "Berkas tidak valid: berkas kosong atau rusak sehingga tidak dapat dibaca.",
    "durasi": "Durasi berkas {d} detik di luar ketentuan. Durasi harus 1 sampai 5 detik.",
}


class ValidasiGagal(Exception):
    pass


@dataclass
class InfoBerkas:
    nama: str
    durasi: float
    sampling_rate: int
    kanal: int
    ukuran: int

    def ringkas(self):
        kanal = "mono" if self.kanal == 1 else ("stereo" if self.kanal == 2 else f"{self.kanal} kanal")
        sr = f"{self.sampling_rate:,}".replace(",", ".")
        return f"Durasi {self.durasi:.2f} detik, sampling rate {sr} Hz, {kanal}".replace(".", ",", 1)

    def as_dict(self):
        return {"nama": self.nama, "durasi": round(self.durasi, 3), "sampling_rate": self.sampling_rate,
                "kanal": self.kanal, "ukuran": self.ukuran, "ringkas": self.ringkas()}


def validasi(nama: str, data: bytes) -> InfoBerkas:
    """Periksa satu berkas. Melempar ValidasiGagal berisi pesan untuk pengguna."""
    if not nama:
        raise ValidasiGagal(PESAN["kosong_pilihan"])
    if not nama.lower().endswith(".wav"):
        raise ValidasiGagal(PESAN["format"])
    if len(data) > UKURAN_MAKS:
        raise ValidasiGagal(PESAN["ukuran"])
    if len(data) < 44:                                   # header WAV minimal 44 bita
        raise ValidasiGagal(PESAN["rusak"])
    if data[:4] != b"RIFF" or data[8:12] != b"WAVE":     # ekstensi .wav tetapi isinya bukan WAV
        raise ValidasiGagal(PESAN["format"])
    try:
        info = sf.info(io.BytesIO(data))
    except Exception:
        raise ValidasiGagal(PESAN["rusak"])
    if info.frames <= 0 or info.samplerate <= 0:
        raise ValidasiGagal(PESAN["rusak"])
    durasi = info.frames / info.samplerate
    if durasi < DURASI_MIN - TOLERANSI or durasi > DURASI_MAKS + TOLERANSI:
        raise ValidasiGagal(PESAN["durasi"].format(d=f"{durasi:.2f}".replace(".", ",")))
    return InfoBerkas(nama=nama, durasi=durasi, sampling_rate=info.samplerate,
                      kanal=info.channels, ukuran=len(data))
