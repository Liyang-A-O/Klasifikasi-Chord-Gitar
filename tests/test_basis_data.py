"""Basis data sesuai ERD (Gambar 3.8) dan Tabel 3.4."""
import json

import pytest
from sqlalchemy import inspect
from sqlalchemy.exc import IntegrityError

from conftest import daftar
from web.models import Chord, Model, Pengguna, RiwayatKlasifikasi, db

TABEL_3_4 = {
    "pengguna": ["id_pengguna", "nama_lengkap", "email", "kata_sandi_hash", "waktu_daftar"],
    "chord": ["id_chord", "nama_chord", "jenis_chord", "susunan_nada"],
    "sampel_audio": ["id_sampel", "id_chord", "nama_berkas", "sumber_gitar", "durasi", "sampling_rate"],
    "fitur": ["id_fitur", "id_sampel", "jenis_fitur", "vektor_nilai"],
    "model": ["id_model", "kombinasi_fitur", "nilai_c", "nilai_gamma", "f1_macro"],
    "riwayat_klasifikasi": ["id_riwayat", "id_pengguna", "id_model", "id_chord_prediksi", "nama_berkas_uji",
                            "tingkat_keyakinan", "peluang_teratas", "waktu_klasifikasi"],
}
RELASI = {("sampel_audio", "id_chord", "chord"), ("fitur", "id_sampel", "sampel_audio"),
          ("riwayat_klasifikasi", "id_pengguna", "pengguna"), ("riwayat_klasifikasi", "id_model", "model"),
          ("riwayat_klasifikasi", "id_chord_prediksi", "chord")}


def test_tabel_dan_kolom_sesuai_tabel_3_4(app):
    with app.app_context():
        ins = inspect(db.engine)
        assert set(ins.get_table_names()) == set(TABEL_3_4)
        for t, kolom in TABEL_3_4.items():
            assert [c["name"] for c in ins.get_columns(t)] == kolom, t
            assert ins.get_pk_constraint(t)["constrained_columns"] == [kolom[0]]


def test_relasi_sesuai_erd(app):
    with app.app_context():
        ins = inspect(db.engine)
        ada = {(t, fk["constrained_columns"][0], fk["referred_table"])
               for t in TABEL_3_4 for fk in ins.get_foreign_keys(t)}
        assert ada == RELASI


def test_data_awal_chord_dan_model(app):
    with app.app_context():
        assert [c.nama_chord for c in Chord.query.order_by(Chord.id_chord)] == \
            ["Am", "Bb", "Bdim", "C", "Dm", "Em", "F", "G"]
        assert Chord.query.filter_by(nama_chord="Bdim").first().jenis_chord == "diminished"
        aktif = db.session.get(Model, app.config["ID_MODEL_AKTIF"])
        assert aktif.kombinasi_fitur == "Chroma"


def test_kunci_asing_ditegakkan(app):
    with app.app_context():
        db.session.add(RiwayatKlasifikasi(id_pengguna=999, id_model=999, id_chord_prediksi=999,
                                          nama_berkas_uji="x.wav", tingkat_keyakinan=0.5, peluang_teratas="[]"))
        with pytest.raises(IntegrityError):
            db.session.commit()


def test_email_unik(app):
    with app.app_context():
        db.session.add_all([Pengguna(nama_lengkap="A", email="a@b.c", kata_sandi_hash="h"),
                            Pengguna(nama_lengkap="B", email="a@b.c", kata_sandi_hash="h")])
        with pytest.raises(IntegrityError):
            db.session.commit()


def test_hapus_pengguna_menghapus_riwayatnya(client, app):
    daftar(client)
    with app.app_context():
        p = Pengguna.query.first()
        db.session.add(RiwayatKlasifikasi(id_pengguna=p.id_pengguna, id_model=app.config["ID_MODEL_AKTIF"],
                                          id_chord_prediksi=1, nama_berkas_uji="a.wav", tingkat_keyakinan=0.9,
                                          peluang_teratas=json.dumps([["Am", 0.9]])))
        db.session.commit()
        db.session.delete(p); db.session.commit()
        assert RiwayatKlasifikasi.query.count() == 0


def test_impor_dataset_mengisi_sampel_dan_fitur(app):
    from conftest import ROOT
    from web.models import Fitur, SampelAudio, impor_dataset
    hasil = ROOT / "modelling" / "results"
    if not (hasil / "fitur.npz").exists():
        pytest.skip("hasil modelling belum ada")
    with app.app_context():
        n_s, n_f = impor_dataset(ROOT)
        assert n_s == SampelAudio.query.count() > 0
        assert n_f == Fitur.query.count()
        f = Fitur.query.filter_by(jenis_fitur="Chroma").first()
        assert len(json.loads(f.vektor_nilai)) == 24 and f.sampel.chord is not None
