"""Metrik evaluasi, pembagian fold, grid search, dan nested cross validation
(Subbab 2.7 dan 3.9), dibangun sendiri."""
import itertools
import numpy as np
from joblib import Parallel, delayed

from .svm import SVC, StandardScaler


# ----------------------------------------------------------------------------
# Metrik
# ----------------------------------------------------------------------------
def confusion_matrix(y_true, y_pred, classes):
    idx = {c: i for i, c in enumerate(classes)}
    M = np.zeros((len(classes), len(classes)), dtype=int)
    for t, p in zip(y_true, y_pred):
        M[idx[t], idx[p]] += 1
    return M          # baris = aktual, kolom = prediksi


def scores(y_true, y_pred, classes):
    M = confusion_matrix(y_true, y_pred, classes)
    tp = np.diag(M).astype(float)
    fp = M.sum(0) - tp
    fn = M.sum(1) - tp
    prec = np.divide(tp, tp + fp, out=np.zeros_like(tp), where=(tp + fp) > 0)
    rec = np.divide(tp, tp + fn, out=np.zeros_like(tp), where=(tp + fn) > 0)
    f1 = np.divide(2 * prec * rec, prec + rec, out=np.zeros_like(tp), where=(prec + rec) > 0)
    return {
        "accuracy": tp.sum() / M.sum(),
        "precision_macro": prec.mean(),
        "recall_macro": rec.mean(),
        "f1_macro": f1.mean(),
        "per_class": {c: {"precision": prec[i], "recall": rec[i], "f1": f1[i]}
                      for i, c in enumerate(classes)},
        "confusion_matrix": M,
    }


# ----------------------------------------------------------------------------
# Stratified k-fold
# ----------------------------------------------------------------------------
def stratified_kfold(y, k=5, random_state=42):
    """Bagi indeks menjadi k fold dengan proporsi kelas yang sama.
    Mengembalikan daftar (indeks_latih, indeks_uji)."""
    rng = np.random.RandomState(random_state)
    y = np.asarray(y)
    folds = [[] for _ in range(k)]
    for c in np.unique(y):
        idx = rng.permutation(np.where(y == c)[0])
        for f, part in enumerate(np.array_split(idx, k)):
            folds[f].extend(part.tolist())
    out = []
    all_idx = np.arange(len(y))
    for f in range(k):
        te = np.array(sorted(folds[f]))
        tr = np.setdiff1d(all_idx, te)
        out.append((tr, te))
    return out


# ----------------------------------------------------------------------------
# Grid search
# ----------------------------------------------------------------------------
def _fit_eval(X, y, tr, te, C, gamma, classes, probability):
    sc = StandardScaler().fit(X[tr])                  # scaler hanya dari data latih fold
    m = SVC(C=C, gamma=gamma, probability=probability).fit(sc.transform(X[tr]), y[tr])
    pred = m.predict(sc.transform(X[te]))
    return scores(y[te], pred, classes)["f1_macro"]


def grid_search(X, y, classes, grid_C, grid_gamma, k=5, random_state=42, n_jobs=-1,
                probability=False):
    """Coba semua kombinasi C x gamma dengan stratified k-fold pada data latih.
    Skor = rata-rata F1-score macro. Selama penyetelan, prediksi memakai voting
    (probability=False) agar cepat; model akhir tetap memakai Platt scaling."""
    folds = stratified_kfold(y, k, random_state)
    combos = list(itertools.product(grid_C, grid_gamma))
    jobs = [(C, g, tr, te) for (C, g) in combos for (tr, te) in folds]
    res = Parallel(n_jobs=n_jobs)(delayed(_fit_eval)(X, y, tr, te, C, g, classes, probability)
                                  for (C, g, tr, te) in jobs)
    table = []
    for ci, (C, g) in enumerate(combos):
        vals = res[ci * k:(ci + 1) * k]
        table.append({"C": C, "gamma": g, "f1_mean": float(np.mean(vals)),
                      "f1_std": float(np.std(vals))})
    best = max(table, key=lambda r: r["f1_mean"])
    return best, table


def fit_final(X, y, C, gamma, probability=True, random_state=42):
    """Latih scaler + SVC pada seluruh data yang diberikan."""
    sc = StandardScaler().fit(X)
    m = SVC(C=C, gamma=gamma, probability=probability,
            random_state=random_state).fit(sc.transform(X), y)
    return sc, m


def grid_search_expand(X, y, classes, grid_C, grid_gamma, k=5, random_state=42, n_jobs=-1,
                       max_expand=4):
    """Grid search dengan perluasan rentang (Subbab 3.7).
    Bila kombinasi terbaik jatuh di tepi rentang C atau gamma (nilai angka, bukan "scale"),
    rentang diperluas satu tingkat (x10 atau /10) ke arah tepi tersebut dan pencarian diulang.
    Kombinasi yang sudah dicoba tidak dihitung ulang. Fold sama di setiap putaran.
    Mengembalikan (best, table, riwayat_perluasan)."""
    Cs, gs = list(grid_C), list(grid_gamma)
    done = {}
    history = []
    for it in range(max_expand + 1):
        # hitung hanya kombinasi baru
        pending = [(c, g) for c in Cs for g in gs if (c, g) not in done]
        if pending:
            for c in sorted({c for c, _ in pending}):
                g_list = [g for (cc, g) in pending if cc == c]
                _, tab = grid_search(X, y, classes, [c], g_list, k, random_state, n_jobs)
                for r in tab:
                    done[(r["C"], r["gamma"])] = r
        table = [done[(c, g)] for c in Cs for g in gs]
        best = max(table, key=lambda r: r["f1_mean"])
        history.append({"putaran": it, "grid_C": list(Cs), "grid_gamma": list(gs),
                        "C": best["C"], "gamma": best["gamma"], "f1_mean": best["f1_mean"]})
        num = [g for g in gs if g != "scale"]
        expanded = False
        if best["C"] == max(Cs):
            Cs = Cs + [max(Cs) * 10]; expanded = True
        elif best["C"] == min(Cs):
            Cs = [min(Cs) / 10] + Cs; expanded = True
        if best["gamma"] != "scale" and best["gamma"] == min(num):
            gs = [min(num) / 10] + gs; expanded = True
        elif best["gamma"] != "scale" and best["gamma"] == max(num):
            gs = [g for g in gs if g != "scale"] + [max(num) * 10] + (["scale"] if "scale" in gs else [])
            expanded = True
        if not expanded:
            break
    return best, table, history
