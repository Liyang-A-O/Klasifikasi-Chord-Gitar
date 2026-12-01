"""Uji unit modul core: preprocessing, fitur, dan SVM."""
import numpy as np
import pytest

from conftest import chord_sintetis
from core import config as cfgmod
from core.features import SCENARIOS, chroma_from_cqt, cqt_power, extract_all, mfcc_matrix
from core.preprocessing import fix_duration, normalize_peak, trim_silence
from core.svm import SVC, StandardScaler

CFG = dict(cfgmod.DEFAULT)
KELAS_NADA = ["C", "C#", "D", "D#", "E", "F", "F#", "G", "G#", "A", "A#", "B"]


def test_trim_silence_membuang_hening_awal_dan_akhir():
    sr = 22050
    bunyi = 0.5 * np.sin(2 * np.pi * 440 * np.arange(sr) / sr)
    y = np.concatenate([np.zeros(sr), bunyi, np.zeros(sr)])
    out = trim_silence(y, 30, 2048, 512)
    assert sr <= len(out) < sr + 2 * 2048


def test_fix_duration_potong_dan_tambah_nol():
    y = np.arange(10.0)
    assert np.array_equal(fix_duration(y, 4), [0, 1, 2, 3])
    out = fix_duration(y, 15)
    assert len(out) == 15 and np.all(out[10:] == 0)


def test_normalize_peak():
    out = normalize_peak(np.array([0.1, -0.4, 0.2]))
    assert np.max(np.abs(out)) == pytest.approx(1.0)


def test_dimensi_fitur_ketiga_skenario():
    y, _ = chord_sintetis(durasi=2.0, sr=22050)
    f = extract_all(y.astype(float), CFG)
    assert {k: len(v) for k, v in f.items()} == {"S1": 24, "S2": 26, "S3": 50}
    assert np.allclose(f["S3"], np.concatenate([f["S1"], f["S2"]]))
    assert set(f) == set(SCENARIOS)


def test_chroma_chord_c_mayor_menonjolkan_c_e_g():
    y, _ = chord_sintetis(("C", "E", "G"), durasi=2.0, sr=22050)
    ch = chroma_from_cqt(cqt_power(y.astype(float), CFG), CFG)
    tiga = {KELAS_NADA[i] for i in np.argsort(ch.mean(axis=1))[-3:]}
    assert tiga == {"C", "E", "G"}


def test_mfcc_sama_dengan_librosa():
    librosa = pytest.importorskip("librosa")
    import scipy.fftpack
    from core.features import hamming, preemphasis
    y, _ = chord_sintetis(durasi=2.0, sr=22050)
    y = y.astype(float)
    own = mfcc_matrix(y, CFG)
    S = librosa.feature.melspectrogram(y=preemphasis(y, 0.97), sr=22050, n_fft=2048, hop_length=512,
                                       window=hamming(2048), center=True, pad_mode="constant", power=2.0,
                                       n_mels=40, fmin=0, fmax=8000, htk=True, norm=None)
    ref = scipy.fftpack.dct(librosa.power_to_db(S, ref=1.0, amin=1e-10, top_db=None), type=2, norm="ortho", axis=0)[:13]
    assert np.abs(own - ref).max() < 1e-4


def test_svm_memisahkan_data_sederhana():
    rng = np.random.RandomState(0)
    pusat = np.array([[0, 0], [4, 0], [0, 4]])
    X = np.vstack([c + rng.randn(30, 2) * 0.5 for c in pusat])
    y = np.repeat(["a", "b", "c"], 30)
    sc = StandardScaler().fit(X)
    m = SVC(C=10, gamma="scale", probability=True).fit(sc.transform(X), y)
    p = m.predict_proba(sc.transform(pusat.astype(float)))
    assert list(m.predict(sc.transform(pusat.astype(float)))) == ["a", "b", "c"]
    assert np.allclose(p.sum(axis=1), 1) and len(m.pairs_) == 3
