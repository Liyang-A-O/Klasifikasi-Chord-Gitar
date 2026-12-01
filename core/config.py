"""Konfigurasi bersama untuk modelling dan web.

Semua parameter preprocessing dan ekstraksi fitur dikumpulkan di sini, lalu ikut
disimpan ke artifacts/config.json saat model final dilatih (Subbab 3.5.1), agar
aplikasi web memakai nilai yang sama persis dengan data latih.
"""
import json
from pathlib import Path

CLASSES = ["Am", "Bb", "Bdim", "C", "Dm", "Em", "F", "G"]

DEFAULT = {
    # --- Preprocessing (Subbab 3.3) ---
    "sr": 22050,               # sampling rate tujuan resampling
    "top_db": 30.0,            # ambang pemangkasan hening (dB di bawah puncak)
    "trim_frame": 2048,        # panjang frame untuk menghitung energi saat memangkas hening
    "trim_hop": 512,
    "duration": 2.0,           # durasi target (detik); dipilih ulang oleh 02_pilih_durasi.py
    "min_duration": 1.0,       # rekaman < 1 detik (setelah trim) dikeluarkan

    # --- Chroma (Subbab 3.6.1) ---
    "hop_length": 512,
    "cqt_fmin": 32.70319566257483,   # C1
    "cqt_bins_per_octave": 36,
    "cqt_n_octaves": 7,

    # --- MFCC (Subbab 3.6.2) ---
    "preemphasis": 0.97,
    "n_fft": 2048,
    "n_mels": 40,
    "mel_fmin": 0.0,
    "mel_fmax": 8000.0,        # dibatasi 8 kHz karena sebagian rekaman asli ber-sr 16 kHz
    "n_mfcc": 13,

    # --- SVM & grid search (Subbab 3.7 dan 3.9.3) ---
    "grid_C": [0.1, 1, 10, 100],
    "grid_gamma": [0.001, 0.01, 0.1, "scale"],
    "cv_folds": 5,
    "random_state": 42,
}


def load(path):
    cfg = dict(DEFAULT)
    p = Path(path)
    if p.exists():
        cfg.update(json.loads(p.read_text(encoding="utf-8")))
    return cfg


def save(cfg, path):
    Path(path).parent.mkdir(parents=True, exist_ok=True)
    Path(path).write_text(json.dumps(cfg, indent=2, ensure_ascii=False), encoding="utf-8")
