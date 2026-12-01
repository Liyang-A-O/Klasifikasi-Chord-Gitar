"""Basis data sesuai ERD (Gambar 3.8) dan Tabel 3.4.

Enam tabel: pengguna, chord, sampel_audio, fitur, model, riwayat_klasifikasi.
Tabel model hanya mencatat metadata model (kombinasi fitur, C, gamma, F1-score macro),
bukan berkas model itu sendiri. Berkas model ada di folder artifacts/.
"""
import json
from datetime import datetime
from pathlib import Path

from flask_login import UserMixin
from flask_sqlalchemy import SQLAlchemy

from sqlalchemy import event
from sqlalchemy.engine import Engine

db = SQLAlchemy()


@event.listens_for(Engine, "connect")
def _aktifkan_foreign_key(dbapi_conn, _):
    """SQLite tidak memeriksa kunci asing kecuali diaktifkan per koneksi."""
    if type(dbapi_conn).__module__.startswith("sqlite3"):
        cur = dbapi_conn.cursor()
        cur.execute("PRAGMA foreign_keys=ON")
        cur.close()


class Pengguna(UserMixin, db.Model):
    __tablename__ = "pengguna"
    id_pengguna = db.Column(db.Integer, primary_key=True)
    nama_lengkap = db.Column(db.String(100), nullable=False)
    email = db.Column(db.String(100), unique=True, nullable=False, index=True)
    kata_sandi_hash = db.Column(db.String(255), nullable=False)
    waktu_daftar = db.Column(db.DateTime, nullable=False, default=datetime.now)

    riwayat = db.relationship("RiwayatKlasifikasi", backref="pengguna", lazy="dynamic",
                              cascade="all, delete-orphan")

    def get_id(self):                       # dipakai Flask-Login
        return str(self.id_pengguna)


class Chord(db.Model):
    __tablename__ = "chord"
    id_chord = db.Column(db.Integer, primary_key=True)
    nama_chord = db.Column(db.String(10), unique=True, nullable=False)
    jenis_chord = db.Column(db.String(15), nullable=False)
    susunan_nada = db.Column(db.String(20), nullable=False)


class SampelAudio(db.Model):
    __tablename__ = "sampel_audio"
    id_sampel = db.Column(db.Integer, primary_key=True)
    id_chord = db.Column(db.Integer, db.ForeignKey("chord.id_chord", ondelete="RESTRICT"), nullable=False)
    nama_berkas = db.Column(db.String(100), nullable=False)
    sumber_gitar = db.Column(db.String(20), nullable=False)
    durasi = db.Column(db.Float, nullable=False)
    sampling_rate = db.Column(db.Integer, nullable=False)

    chord = db.relationship("Chord")
    fitur = db.relationship("Fitur", backref="sampel", cascade="all, delete-orphan")


class Fitur(db.Model):
    __tablename__ = "fitur"
    id_fitur = db.Column(db.Integer, primary_key=True)
    id_sampel = db.Column(db.Integer, db.ForeignKey("sampel_audio.id_sampel", ondelete="CASCADE"), nullable=False, index=True)
    jenis_fitur = db.Column(db.String(20), nullable=False)      # Chroma, MFCC, gabungan
    vektor_nilai = db.Column(db.Text, nullable=False)           # JSON list


class Model(db.Model):
    __tablename__ = "model"
    id_model = db.Column(db.Integer, primary_key=True)
    kombinasi_fitur = db.Column(db.String(20), nullable=False)
    nilai_c = db.Column(db.Float, nullable=False)
    nilai_gamma = db.Column(db.String(10), nullable=False)
    f1_macro = db.Column(db.Float)


class RiwayatKlasifikasi(db.Model):
    __tablename__ = "riwayat_klasifikasi"
    id_riwayat = db.Column(db.Integer, primary_key=True)
    id_pengguna = db.Column(db.Integer, db.ForeignKey("pengguna.id_pengguna", ondelete="CASCADE"), nullable=False, index=True)
    id_model = db.Column(db.Integer, db.ForeignKey("model.id_model", ondelete="RESTRICT"), nullable=False)
    id_chord_prediksi = db.Column(db.Integer, db.ForeignKey("chord.id_chord", ondelete="RESTRICT"), nullable=False)
    nama_berkas_uji = db.Column(db.String(100), nullable=False)
    tingkat_keyakinan = db.Column(db.Float, nullable=False)
    peluang_teratas = db.Column(db.Text, nullable=False)       # JSON [[chord, peluang], ...]
    waktu_klasifikasi = db.Column(db.DateTime, nullable=False, default=datetime.now, index=True)

    chord = db.relationship("Chord")
    model = db.relationship("Model")

    @property
    def top5(self):
        return json.loads(self.peluang_teratas)


# ---------------------------------------------------------------------------------------
# Data awal
# ---------------------------------------------------------------------------------------
CHORDS = [
    ("Am", "minor", "A, C, E"), ("Bb", "mayor", "B♭, D, F"), ("Bdim", "diminished", "B, D, F"),
    ("C", "mayor", "C, E, G"), ("Dm", "minor", "D, F, A"), ("Em", "minor", "E, G, B"),
    ("F", "mayor", "F, A, C"), ("G", "mayor", "G, B, D"),
]
FITUR_NAMA = {"S1": "Chroma", "S2": "MFCC", "S3": "Chroma + MFCC"}


def _gamma_str(g):
    return "scale" if g == "scale" else f"{float(g):g}"


def seed(root: Path, cfg: dict):
    """Isi tabel chord dan model bila masih kosong. Mengembalikan id_model yang aktif."""
    if Chord.query.count() == 0:
        db.session.add_all([Chord(nama_chord=n, jenis_chord=j, susunan_nada=s) for n, j, s in CHORDS])

    # metadata ketiga model hasil skema 1 (bila hasil modelling tersedia)
    hasil = root / "modelling" / "results" / "04_skema1.json"
    if Model.query.count() == 0 and hasil.exists():
        for s, r in json.loads(hasil.read_text(encoding="utf-8")).items():
            db.session.add(Model(kombinasi_fitur=FITUR_NAMA[s], nilai_c=float(r["best_C"]),
                                 nilai_gamma=_gamma_str(r["best_gamma"]), f1_macro=r["test"]["f1_macro"]))
    db.session.flush()

    # model yang dipakai sistem = isi artifacts/config.json
    aktif = Model.query.filter_by(kombinasi_fitur=FITUR_NAMA[cfg["scenario"]], nilai_c=float(cfg["C"]),
                                  nilai_gamma=_gamma_str(cfg["gamma"])).first()
    if aktif is None:
        aktif = Model(kombinasi_fitur=FITUR_NAMA[cfg["scenario"]], nilai_c=float(cfg["C"]),
                      nilai_gamma=_gamma_str(cfg["gamma"]), f1_macro=cfg.get("f1_macro_uji"))
        db.session.add(aktif)
    db.session.commit()
    return aktif.id_model


def impor_dataset(root: Path):
    """Isi tabel sampel_audio dan fitur dari hasil modelling (metadata.csv dan fitur.npz)."""
    import numpy as np
    import pandas as pd

    res = root / "modelling" / "results"
    meta = pd.read_csv(res / "metadata.csv")
    meta = meta[meta["ok"]]
    meta["nama"] = meta["file"].str.replace("\\", "/", regex=False).str.split("/").str[-1]
    D = np.load(res / "fitur.npz", allow_pickle=True)
    nama_fitur = {f.replace("\\", "/").split("/")[-1]: i for i, f in enumerate(D["files"])}
    chord_id = {c.nama_chord: c.id_chord for c in Chord.query.all()}

    Fitur.query.delete(); SampelAudio.query.delete()
    sampel = []
    for _, r in meta.iterrows():
        sampel.append(SampelAudio(id_chord=chord_id[r["chord"]], nama_berkas=r["nama"][:100],
                                  sumber_gitar=r["source"], durasi=float(r["duration"]), sampling_rate=int(r["sr"])))
    db.session.add_all(sampel)
    db.session.flush()                      # id_sampel terisi
    baris = []
    for s_, nama in zip(sampel, meta["nama"]):
        i = nama_fitur.get(nama)
        if i is None:                       # rekaman yang dikeluarkan saat preprocessing tidak punya fitur
            continue
        for kode, jenis in [("S1", "Chroma"), ("S2", "MFCC"), ("S3", "gabungan")]:
            baris.append({"id_sampel": s_.id_sampel, "jenis_fitur": jenis,
                          "vektor_nilai": json.dumps([round(float(v), 6) for v in D[f"X_{kode}"][i]])})
    db.session.execute(Fitur.__table__.insert(), baris)
    db.session.commit()
    return SampelAudio.query.count(), Fitur.query.count()
