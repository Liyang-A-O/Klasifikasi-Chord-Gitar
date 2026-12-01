"""Prediksi satu rekaman memakai artefak hasil 07_latih_final.py.

Dipakai aplikasi web (modul klasifikasi). Validasi masukan (format WAV, ukuran
maksimal 5 MB, durasi 1-5 detik; KF-06) dilakukan di sisi web SEBELUM memanggil ini.

    from core.predict import ChordClassifier
    clf = ChordClassifier("artifacts")      # muat sekali saat aplikasi dijalankan
    hasil = clf.predict_file("rekaman.wav")
    # {"chord": "C", "confidence": 0.87, "top5": [("C", 0.87), ("Am", 0.06), ...]}
"""
from pathlib import Path

import joblib
import numpy as np

from . import config as cfgmod
from .features import extract_all
from .preprocessing import preprocess


class ChordClassifier:
    def __init__(self, artifacts_dir="artifacts"):
        d = Path(artifacts_dir)
        self.cfg = cfgmod.load(d / "config.json")
        self.model = joblib.load(d / "model.joblib")
        self.scaler = joblib.load(d / "scaler.joblib")
        self.scenario = self.cfg["scenario"]

    def predict_file(self, path):
        y, info = preprocess(str(path), self.cfg)
        if y is None:
            raise ValueError("Bunyi chord terlalu pendek setelah bagian hening dipangkas "
                             f"({info['trimmed_duration']:.2f} detik).")
        x = extract_all(y, self.cfg)[self.scenario][None, :]
        p = self.model.predict_proba(self.scaler.transform(x))[0]
        order = np.argsort(p)[::-1]
        classes = self.model.classes_
        return {"chord": str(classes[order[0]]),                 # kelas peluang tertinggi
                "confidence": float(p[order[0]]),
                "top5": [(str(classes[i]), float(p[i])) for i in order[:5]],
                "info": info}
