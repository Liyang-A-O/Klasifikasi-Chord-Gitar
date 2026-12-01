"""Preprocessing audio (Subbab 2.4 dan 3.3).

Urutan: baca berkas -> mono -> resampling -> pangkas hening -> samakan durasi -> normalisasi.
Pembacaan berkas dan resampling memakai librosa; langkah lainnya ditulis sendiri.
"""
import numpy as np
import librosa


def load_audio(path, sr):
    """Langkah 1-3: baca berkas, ubah ke mono (rata-rata kanal), resample ke `sr`."""
    y, _ = librosa.load(path, sr=sr, mono=True)
    return y.astype(np.float64)


def frame_rms_db(y, frame, hop):
    """Energi (RMS) setiap frame dalam dB relatif terhadap frame terkuat."""
    if len(y) < frame:
        y = np.pad(y, (0, frame - len(y)))
    n = 1 + (len(y) - frame) // hop
    idx = np.arange(frame)[None, :] + hop * np.arange(n)[:, None]
    rms = np.sqrt(np.mean(y[idx] ** 2, axis=1))
    ref = rms.max() if rms.max() > 0 else 1.0
    return 20 * np.log10(np.maximum(rms, 1e-10) / ref)


def trim_silence(y, top_db=30.0, frame=2048, hop=512):
    """Langkah 4: buang bagian awal dan akhir yang energinya > top_db di bawah puncak."""
    if len(y) == 0 or np.max(np.abs(y)) == 0:
        return y[:0]
    db = frame_rms_db(y, frame, hop)
    loud = np.where(db > -top_db)[0]
    if len(loud) == 0:
        return y[:0]
    start = loud[0] * hop
    end = min(len(y), loud[-1] * hop + frame)
    return y[start:end]


def fix_duration(y, n_samples):
    """Langkah 5: potong bagian awal sepanjang n_samples, atau tambah nol di akhir."""
    if len(y) >= n_samples:
        return y[:n_samples]
    return np.pad(y, (0, n_samples - len(y)))


def normalize_peak(y):
    """Langkah 6: bagi setiap sampel dengan nilai mutlak terbesar -> rentang [-1, 1]."""
    peak = np.max(np.abs(y))
    return y / peak if peak > 0 else y


def preprocess(path, cfg):
    """Jalankan seluruh preprocessing.

    Mengembalikan (sinyal, info). Sinyal bernilai None bila rekaman setelah dipangkas
    lebih pendek dari cfg['min_duration'] (rekaman dikeluarkan, Subbab 3.3).
    """
    sr = cfg["sr"]
    y = load_audio(path, sr)
    raw_dur = len(y) / sr
    y = trim_silence(y, cfg["top_db"], cfg["trim_frame"], cfg["trim_hop"])
    trimmed_dur = len(y) / sr
    info = {"raw_duration": raw_dur, "trimmed_duration": trimmed_dur}
    if trimmed_dur < cfg["min_duration"]:
        return None, info
    n = int(round(cfg["duration"] * sr))
    info["zero_fraction"] = max(0, n - len(y)) / n
    y = fix_duration(y, n)
    y = normalize_peak(y)
    return y, info
