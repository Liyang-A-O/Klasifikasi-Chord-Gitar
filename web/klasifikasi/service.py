"""Layanan klasifikasi: core (preprocessing + fitur) -> scaler -> model -> lima kelas teratas.

Artefak dimuat SATU KALI saat aplikasi dijalankan (Subbab 3.5.1):
  artifacts/model.joblib   SVM one-vs-one + 28 pasang A, B Platt + urutan kelas
  artifacts/scaler.joblib  rata-rata dan simpangan baku data latih
  artifacts/config.json    parameter preprocessing & fitur, skenario terpilih
Audio diproses di server ini saja dan tidak dikirim ke layanan pihak ketiga (KNF-04).
"""
import os
import tempfile
import time
from pathlib import Path

import joblib
import numpy as np

from core import config as cfgmod
from core.features import extract_all
from core.preprocessing import preprocess


class RekamanTerlaluPendek(Exception):
    pass


class ChordService:
    def __init__(self, artifacts_dir):
        d = Path(artifacts_dir)
        self.cfg = cfgmod.load(d / "config.json")
        self.model = joblib.load(d / "model.joblib")
        self.scaler = joblib.load(d / "scaler.joblib")
        self.scenario = self.cfg["scenario"]
        self.classes = [str(c) for c in self.model.classes_]
        n_fitur = {"S1": 24, "S2": 26, "S3": 50}[self.scenario]
        if len(self.scaler.mean_) != n_fitur:        # artefak harus dari satu pelatihan yang sama
            raise RuntimeError("Scaler tidak cocok dengan skenario pada config.json")

    def klasifikasi_bytes(self, data: bytes):
        """Simpan sementara, proses, lalu hapus berkasnya. Mengembalikan dict hasil."""
        fd, path = tempfile.mkstemp(suffix=".wav")
        try:
            with os.fdopen(fd, "wb") as f:
                f.write(data)
            return self.klasifikasi_berkas(path)
        finally:
            os.remove(path)

    def klasifikasi_berkas(self, path):
        t0 = time.perf_counter()
        y, info = preprocess(str(path), self.cfg)                      # 1. preprocessing
        if y is None:
            raise RekamanTerlaluPendek(
                f"Bunyi chord hanya {info['trimmed_duration']:.2f} detik setelah bagian hening dipangkas. "
                "Rekam ulang dengan petikan yang lebih panjang (minimal 1 detik).".replace(".", ",", 1))
        x = extract_all(y, self.cfg)[self.scenario][None, :]         # 2. ekstraksi fitur terpilih
        p = self.model.predict_proba(self.scaler.transform(x))[0]    # 3. standardisasi + SVM + Platt
        urut = np.argsort(p)[::-1]
        top5 = [[self.classes[i], float(p[i])] for i in urut[:5]]     # 4. lima kelas teratas
        return {"chord": top5[0][0], "keyakinan": top5[0][1], "top5": top5,
                "waktu_proses": time.perf_counter() - t0}
