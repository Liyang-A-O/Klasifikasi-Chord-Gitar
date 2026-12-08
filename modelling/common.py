"""Fungsi pembantu yang dipakai bersama oleh notebook 01-08.

Bukan langkah modelling tersendiri. Setiap notebook cukup menjalankan:
    from common import *
"""
import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd
import matplotlib.pyplot as plt
from joblib import Parallel, delayed

ROOT = Path(__file__).resolve().parents[1]          # folder chord-classifier/
sys.path.insert(0, str(ROOT))

from core import config as cfgmod                    # noqa: E402
from core.config import CLASSES                      # noqa: E402,F401

RESULTS = ROOT / "modelling" / "results"
ARTIFACTS = ROOT / "artifacts"
DEFAULT_DATA = ROOT / "modelling" / "data" / "archive"
CHOSEN = RESULTS / "config_terpilih.json"           # konfigurasi + durasi terpilih (hasil 02)
RESULTS.mkdir(parents=True, exist_ok=True)


def load_cfg():
    return cfgmod.load(CHOSEN)


def save_json(obj, path):
    def conv(o):
        if isinstance(o, np.ndarray):
            return o.tolist()
        if isinstance(o, np.integer):
            return int(o)
        if isinstance(o, np.floating):
            return float(o)
        raise TypeError(type(o))
    Path(path).write_text(json.dumps(obj, indent=2, ensure_ascii=False, default=conv), encoding="utf-8")


def load_json(path):
    return json.loads(Path(path).read_text(encoding="utf-8"))


def guitar_of(filename):
    """Nama berkas: <Chord>_<Gitar>_<Petikan>.wav -> <Gitar>.
    Beberapa nama berkas memuat spasi atau titik ganda, jadi dibersihkan dulu."""
    stem = Path(filename).stem.strip().rstrip(".")
    parts = [p.strip() for p in stem.split("_")]
    return "_".join(parts[1:-1]).strip()


def source_of(guitar):
    """Gitar virtual (sintetis) pada dataset ini dibuat dengan plugin (nama memuat "Plug")
    atau GarageBand (nama memuat "GB"/"BG", misalnya RockGB_JO dan acusticBG_JO)."""
    g = guitar.replace(" ", "")
    return "virtual" if ("plug" in g.lower() or "GB" in g or "BG" in g) else "nyata"


def read_metadata():
    """Metadata hasil notebook 01 (hanya berkas yang tidak rusak)."""
    path = RESULTS / "metadata.csv"
    if not path.exists():
        raise FileNotFoundError("Jalankan 01_verifikasi_data.ipynb terlebih dahulu.")
    meta = pd.read_csv(path)
    meta["file"] = meta["file"].str.replace("\\", "/", regex=False)   # metadata dari Windows
    return meta[meta["ok"]].reset_index(drop=True)


def _one(path, cfg):
    from core.preprocessing import preprocess
    from core.features import extract_all
    y, info = preprocess(path, cfg)
    return (None, info) if y is None else (extract_all(y, cfg), info)


def extract_dataset(rows, data_dir, cfg, n_jobs=-1):
    """Preprocessing + ekstraksi fitur paralel untuk banyak berkas.

    rows: list of dict (kolom metadata). Mengembalikan (dataset, daftar_dikeluarkan).
    dataset berisi X_S1 (24), X_S2 (26), X_S3 (50), chord, split, guitar, source, files,
    zero_fraction."""
    out = Parallel(n_jobs=n_jobs)(delayed(_one)(str(Path(data_dir) / r["file"]), cfg) for r in rows)
    keep, excluded, zero = [], [], []
    feats = {"S1": [], "S2": [], "S3": []}
    for r, (f, info) in zip(rows, out):
        if f is None:
            excluded.append({"file": r["file"], "trimmed_duration": round(info["trimmed_duration"], 3)})
            continue
        keep.append(r)
        zero.append(info["zero_fraction"])
        for s in feats:
            feats[s].append(f[s])
    ds = {f"X_{s}": np.array(v) for s, v in feats.items()}
    for k in ["chord", "split", "guitar", "source"]:
        ds[k] = np.array([r[k] for r in keep])
    ds["files"] = np.array([r["file"] for r in keep])
    ds["zero_fraction"] = np.array(zero)
    return ds, excluded


def plot_cm(M, title, path=None):
    """Gambar confusion matrix 8 x 8 (baris = aktual, kolom = prediksi)."""
    M = np.array(M)
    fig, ax = plt.subplots(figsize=(5.5, 4.5))
    ax.imshow(M, cmap="Blues")
    ax.set_xticks(range(8)); ax.set_xticklabels(CLASSES)
    ax.set_yticks(range(8)); ax.set_yticklabels(CLASSES)
    ax.set_xlabel("Prediksi"); ax.set_ylabel("Aktual"); ax.set_title(title)
    for i in range(8):
        for j in range(8):
            ax.text(j, i, M[i, j], ha="center", va="center", fontsize=8,
                    color="white" if M[i, j] > M.max() / 2 else "black")
    fig.tight_layout()
    if path:
        fig.savefig(path, dpi=150)
    plt.show()
