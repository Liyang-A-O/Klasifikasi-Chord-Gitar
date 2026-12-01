"""Ekstraksi fitur Chroma dan MFCC (Subbab 2.5 dan 3.6).

Dibangun sendiri dengan numpy:
  - MFCC lengkap: pre-emphasis, framing, jendela Hamming, FFT, filter bank Mel,
    logaritma, DCT, lalu peringkasan rata-rata dan simpangan baku.
  - Chroma: pemetaan bin CQT ke 12 kelas nada, penjumlahan lintas oktaf,
    normalisasi per frame, lalu peringkasan.
Memakai pustaka:
  - Constant-Q Transform (librosa.cqt). CQT memakai filter bank multiresolusi yang
    rumit; hasilnya (matriks 252 x frame) kemudian diolah sendiri.
"""
import warnings

import numpy as np
import librosa

# librosa memberi peringatan bila filter oktaf terendah lebih panjang dari sinyal pendek
warnings.filterwarnings("ignore", message="n_fft=.*is too large", category=UserWarning)


# ----------------------------------------------------------------------------
# Peringkasan (Subbab 2.5.4)
# ----------------------------------------------------------------------------
def summarize(mat):
    """Rata-rata lalu simpangan baku setiap baris terhadap seluruh frame."""
    return np.concatenate([mat.mean(axis=1), mat.std(axis=1)])


# ----------------------------------------------------------------------------
# Chroma
# ----------------------------------------------------------------------------
def cqt_power(y, cfg):
    """Langkah 1-2: framing (hop) dan CQT 36 bin/oktaf x 7 oktaf -> |X|^2 (252 x T)."""
    C = librosa.cqt(y, sr=cfg["sr"], hop_length=cfg["hop_length"], fmin=cfg["cqt_fmin"],
                    n_bins=cfg["cqt_bins_per_octave"] * cfg["cqt_n_octaves"],
                    bins_per_octave=cfg["cqt_bins_per_octave"])
    return np.abs(C) ** 2


def chroma_fold_matrix(n_bins, bins_per_octave):
    """Matriks 12 x n_bins yang memetakan setiap bin CQT ke kelas nadanya.

    fmin = C1, sehingga bin k berada k/3 semitone di atas C1. Bin dibulatkan ke nada
    terdekat (3 bin = 1 nada), lalu nada dikelompokkan ke kelas nada (mod 12).
    Baris 0 = C, 1 = C#, ..., 11 = B.
    """
    per_semitone = bins_per_octave // 12
    M = np.zeros((12, n_bins))
    for k in range(n_bins):
        semitone = int(np.floor(k / per_semitone + 0.5))
        M[semitone % 12, k] = 1.0
    return M


def chroma_from_cqt(P, cfg):
    """Langkah 3-4: jumlahkan energi lintas oktaf ke 12 kelas, normalisasi per frame."""
    M = chroma_fold_matrix(P.shape[0], cfg["cqt_bins_per_octave"])
    chroma = M @ P                                   # 12 x T
    mx = chroma.max(axis=0, keepdims=True)
    return np.divide(chroma, mx, out=np.zeros_like(chroma), where=mx > 0)


def chroma_features(y, cfg):
    """Langkah 5: vektor Chroma 24 dimensi (12 rata-rata + 12 simpangan baku)."""
    return summarize(chroma_from_cqt(cqt_power(y, cfg), cfg))


# ----------------------------------------------------------------------------
# MFCC
# ----------------------------------------------------------------------------
def preemphasis(y, coef):
    """y(n) = x(n) - coef * x(n-1)."""
    return np.append(y[0], y[1:] - coef * y[:-1])


def hamming(N):
    """w(n) = 0,54 - 0,46 cos(2*pi*n / (N-1))."""
    n = np.arange(N)
    return 0.54 - 0.46 * np.cos(2 * np.pi * n / (N - 1))


def frames(y, n_fft, hop):
    """Framing dengan bantalan nol n_fft/2 di kedua ujung (frame berpusat pada sampel)."""
    y = np.pad(y, (n_fft // 2, n_fft // 2))
    n = 1 + (len(y) - n_fft) // hop
    idx = np.arange(n_fft)[None, :] + hop * np.arange(n)[:, None]
    return y[idx]                                    # T x n_fft


def power_spectrum(y, n_fft, hop):
    """Windowing Hamming + FFT -> spektrum daya |X(k)|^2, ukuran (n_fft/2+1) x T."""
    F = frames(y, n_fft, hop) * hamming(n_fft)[None, :]
    return (np.abs(np.fft.rfft(F, n=n_fft, axis=1)) ** 2).T


def hz_to_mel(f):
    return 2595.0 * np.log10(1.0 + np.asarray(f) / 700.0)


def mel_to_hz(m):
    return 700.0 * (10 ** (np.asarray(m) / 2595.0) - 1.0)


def mel_filterbank(sr, n_fft, n_mels, fmin, fmax):
    """Filter segitiga berskala Mel H_l(k), ukuran n_mels x (n_fft/2+1)."""
    freqs = np.linspace(0, sr / 2, n_fft // 2 + 1)
    pts = mel_to_hz(np.linspace(hz_to_mel(fmin), hz_to_mel(fmax), n_mels + 2))
    H = np.zeros((n_mels, len(freqs)))
    for l in range(n_mels):
        lo, ce, hi = pts[l], pts[l + 1], pts[l + 2]
        up = (freqs - lo) / (ce - lo)
        down = (hi - freqs) / (hi - ce)
        H[l] = np.maximum(0, np.minimum(up, down))
    return H


def dct_matrix(n_out, n_in):
    """DCT tipe II ortonormal: c(n) = s(n) * sum_l L(l) cos(pi n (2l+1) / 2M)."""
    n = np.arange(n_out)[:, None]
    l = np.arange(n_in)[None, :]
    D = np.cos(np.pi * n * (2 * l + 1) / (2 * n_in))
    D[0] *= np.sqrt(1.0 / n_in)
    D[1:] *= np.sqrt(2.0 / n_in)
    return D


def mfcc_matrix(y, cfg):
    """Matriks MFCC 13 x T."""
    sr, n_fft, hop = cfg["sr"], cfg["n_fft"], cfg["hop_length"]
    y = preemphasis(y, cfg["preemphasis"])                       # 1. pre-emphasis
    S = power_spectrum(y, n_fft, hop)                            # 2-4. framing, Hamming, FFT
    H = mel_filterbank(sr, n_fft, cfg["n_mels"], cfg["mel_fmin"], cfg["mel_fmax"])
    E = H @ S                                                    # 5. filter Mel (40 x T)
    L = 10.0 * np.log10(np.maximum(E, 1e-10))                    # 6. logaritma (dB)
    return dct_matrix(cfg["n_mfcc"], cfg["n_mels"]) @ L          # 7. DCT, 13 koefisien


def mfcc_features(y, cfg):
    """Vektor MFCC 26 dimensi (13 rata-rata + 13 simpangan baku)."""
    return summarize(mfcc_matrix(y, cfg))


# ----------------------------------------------------------------------------
# Skenario fitur (Subbab 3.6.3)
# ----------------------------------------------------------------------------
SCENARIOS = {"S1": "Chroma", "S2": "MFCC", "S3": "Chroma + MFCC"}


def extract_all(y, cfg):
    """Kembalikan vektor S1 (24), S2 (26), dan S3 (50, urutan: Chroma lalu MFCC)."""
    ch = chroma_features(y, cfg)
    mf = mfcc_features(y, cfg)
    # urutan S3: rata-rata Chroma, simpangan baku Chroma, rata-rata MFCC, simpangan baku MFCC
    return {"S1": ch, "S2": mf, "S3": np.concatenate([ch, mf])}
