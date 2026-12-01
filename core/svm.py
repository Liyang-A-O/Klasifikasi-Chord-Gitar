"""Support Vector Machine multikelas (Subbab 2.6 dan 3.7), dibangun sendiri dengan numpy.

Isi modul:
  - StandardScaler      : standardisasi z = (x - mean) / std dari data latih
  - rbf_kernel          : K(xi, xj) = exp(-gamma * ||xi - xj||^2)
  - BinarySVM           : pelatihan bentuk dual dengan algoritma SMO
                          (pemilihan pasangan orde dua seperti LIBSVM)
  - fit_platt / sigmoid : Platt scaling, P = 1 / (1 + exp(-(A f + B)))
  - couple_probabilities: penggabungan peluang antarpasangan menjadi peluang 8 kelas
  - SVC                 : one-vs-one (28 pasangan untuk 8 kelas), bobot kelas seimbang,
                          prediksi dari peluang tertinggi (Subbab 3.7 langkah 6)
"""
import numpy as np


# ----------------------------------------------------------------------------
# Standardisasi
# ----------------------------------------------------------------------------
class StandardScaler:
    def fit(self, X):
        self.mean_ = X.mean(axis=0)
        self.scale_ = X.std(axis=0)
        self.scale_[self.scale_ == 0] = 1.0
        return self

    def transform(self, X):
        return (X - self.mean_) / self.scale_

    def fit_transform(self, X):
        return self.fit(X).transform(X)


# ----------------------------------------------------------------------------
# Kernel RBF
# ----------------------------------------------------------------------------
def rbf_kernel(A, B, gamma):
    sq = (A ** 2).sum(1)[:, None] + (B ** 2).sum(1)[None, :] - 2.0 * A @ B.T
    return np.exp(-gamma * np.maximum(sq, 0.0))


# ----------------------------------------------------------------------------
# SVM biner: bentuk dual diselesaikan dengan SMO
# ----------------------------------------------------------------------------
class BinarySVM:
    """Menyelesaikan  min 1/2 a^T Q a - e^T a,  syarat  y^T a = 0,  0 <= a_i <= C_i,
    dengan Q_ij = y_i y_j K_ij. Fungsi keputusan f(x) = sum a_i y_i K(x_i, x) + b."""

    def __init__(self, tol=1e-3, max_iter=100000):
        self.tol = tol
        self.max_iter = max_iter

    def fit(self, K, y, Cvec):
        n = len(y)
        y = y.astype(np.float64)
        Q = (y[:, None] * y[None, :]) * K
        a = np.zeros(n)
        G = -np.ones(n)                       # gradien Q a - e saat a = 0
        diagQ = np.diag(Q).copy()
        tau = 1e-12
        it = 0
        for it in range(self.max_iter):
            pos, neg = y > 0, y < 0
            up = (pos & (a < Cvec)) | (neg & (a > 0))
            low = (pos & (a > 0)) | (neg & (a < Cvec))
            score = -y * G
            if not up.any() or not low.any():
                break
            i = np.where(up)[0][np.argmax(score[up])]
            Gmax = score[i]
            Gmin = score[low].min()
            if Gmax - Gmin < self.tol:
                break
            # pilih j orde dua: maksimalkan penurunan fungsi objektif
            b = Gmax - score
            cand = low & (b > 0)
            if not cand.any():
                break
            quad = diagQ[i] + diagQ - 2.0 * y[i] * y * Q[i]   # K_ii + K_tt - 2 K_it
            quad = np.where(quad > 0, quad, tau)
            obj = np.where(cand, -(b ** 2) / quad, np.inf)
            j = int(np.argmin(obj))

            ai_old, aj_old = a[i], a[j]
            Ci, Cj = Cvec[i], Cvec[j]
            if y[i] != y[j]:
                qd = diagQ[i] + diagQ[j] + 2 * Q[i, j]
                qd = qd if qd > 0 else tau
                delta = (-G[i] - G[j]) / qd
                diff = a[i] - a[j]
                a[i] += delta; a[j] += delta
                if diff > 0:
                    if a[j] < 0: a[j] = 0; a[i] = diff
                else:
                    if a[i] < 0: a[i] = 0; a[j] = -diff
                if diff > Ci - Cj:
                    if a[i] > Ci: a[i] = Ci; a[j] = Ci - diff
                else:
                    if a[j] > Cj: a[j] = Cj; a[i] = Cj + diff
            else:
                qd = diagQ[i] + diagQ[j] - 2 * Q[i, j]
                qd = qd if qd > 0 else tau
                delta = (G[i] - G[j]) / qd
                s = a[i] + a[j]
                a[i] -= delta; a[j] += delta
                if s > Ci:
                    if a[i] > Ci: a[i] = Ci; a[j] = s - Ci
                else:
                    if a[j] < 0: a[j] = 0; a[i] = s
                if s > Cj:
                    if a[j] > Cj: a[j] = Cj; a[i] = s - Cj
                else:
                    if a[i] < 0: a[i] = 0; a[j] = s
            G += Q[:, i] * (a[i] - ai_old) + Q[:, j] * (a[j] - aj_old)

        # bias b = -rho (rata-rata pada support vector bebas, seperti LIBSVM)
        yG = y * G
        free = (a > 1e-12) & (a < Cvec - 1e-12)
        if free.any():
            rho = yG[free].mean()
        else:
            ub = np.inf; lb = -np.inf
            for t in range(n):
                if a[t] >= Cvec[t] - 1e-12:
                    if y[t] < 0: ub = min(ub, yG[t])
                    else: lb = max(lb, yG[t])
                elif a[t] <= 1e-12:
                    if y[t] > 0: ub = min(ub, yG[t])
                    else: lb = max(lb, yG[t])
            rho = (ub + lb) / 2
        self.sv_ = np.where(a > 1e-12)[0]            # support vector: a_i > 0
        self.coef_ = (a * y)[self.sv_]               # a_i * y_i
        self.b_ = -rho
        self.n_iter_ = it + 1
        return self

    def decision(self, K_sv):
        """K_sv: kernel antara data baru (baris) dan support vector (kolom)."""
        return K_sv @ self.coef_ + self.b_


# ----------------------------------------------------------------------------
# Platt scaling
# ----------------------------------------------------------------------------
def sigmoid(f, A, B):
    """P(y=1 | f) = 1 / (1 + exp(-(A f + B)))."""
    z = A * f + B
    out = np.empty_like(z, dtype=np.float64)
    pos = z >= 0
    out[pos] = 1.0 / (1.0 + np.exp(-z[pos]))
    ez = np.exp(z[~pos])
    out[~pos] = ez / (1.0 + ez)
    return out


def fit_platt(f, y):
    """Cari A, B dengan memaksimalkan likelihood (metode Newton, Lin dkk., 2007).

    Dikerjakan pada bentuk P = 1 / (1 + exp(A' f + B')), lalu dikembalikan sebagai
    A = -A', B = -B' agar sesuai rumus pada laporan.
    """
    prior1 = np.sum(y > 0); prior0 = np.sum(y <= 0)
    hi = (prior1 + 1.0) / (prior1 + 2.0); lo = 1.0 / (prior0 + 2.0)
    t = np.where(y > 0, hi, lo)
    A, B = 0.0, np.log((prior0 + 1.0) / (prior1 + 1.0))
    min_step, sigma, eps = 1e-10, 1e-12, 1e-5

    def fval(A, B):
        fApB = f * A + B
        return np.sum(np.where(fApB >= 0, t * fApB + np.log1p(np.exp(-fApB)),
                               (t - 1) * fApB + np.log1p(np.exp(fApB))))
    fv = fval(A, B)
    for _ in range(100):
        fApB = f * A + B
        p = np.where(fApB >= 0, np.exp(-fApB) / (1 + np.exp(-fApB)), 1 / (1 + np.exp(fApB)))
        q = 1 - p
        d2 = p * q
        h11 = sigma + np.sum(f * f * d2); h22 = sigma + np.sum(d2); h21 = np.sum(f * d2)
        d1 = t - p
        g1 = np.sum(f * d1); g2 = np.sum(d1)
        if abs(g1) < eps and abs(g2) < eps:
            break
        det = h11 * h22 - h21 * h21
        dA = -(h22 * g1 - h21 * g2) / det
        dB = -(-h21 * g1 + h11 * g2) / det
        gd = g1 * dA + g2 * dB
        step = 1.0
        while step >= min_step:
            nA, nB = A + step * dA, B + step * dB
            nf = fval(nA, nB)
            if nf < fv + 1e-4 * step * gd:
                A, B, fv = nA, nB, nf
                break
            step /= 2.0
        if step < min_step:
            break
    return -A, -B


def couple_probabilities(R):
    """Gabungkan peluang antarpasangan R[i, j] = P(kelas i | i atau j) menjadi peluang
    k kelas yang berjumlah 1 (Wu, Lin & Weng, 2004; dipakai juga oleh LIBSVM)."""
    k = R.shape[0]
    Q = np.zeros((k, k))
    for t in range(k):
        for j in range(k):
            if j != t:
                Q[t, t] += R[j, t] ** 2
                Q[t, j] = -R[j, t] * R[t, j]
    p = np.full(k, 1.0 / k)
    eps = 0.005 / k
    for _ in range(max(100, k)):
        Qp = Q @ p
        pQp = p @ Qp
        if np.max(np.abs(Qp - pQp)) < eps:
            break
        for t in range(k):
            diff = (-Qp[t] + pQp) / Q[t, t]
            p[t] += diff
            pQp = (pQp + diff * (diff * Q[t, t] + 2 * Qp[t])) / (1 + diff) ** 2
            Qp = (Qp + diff * Q[t]) / (1 + diff)
            p /= (1 + diff)
    return p


# ----------------------------------------------------------------------------
# SVM multikelas one-vs-one
# ----------------------------------------------------------------------------
class SVC:
    def __init__(self, C=1.0, gamma="scale", class_weight="balanced", probability=True,
                 platt_folds=5, tol=1e-3, random_state=42):
        self.C = C
        self.gamma = gamma
        self.class_weight = class_weight
        self.probability = probability
        self.platt_folds = platt_folds
        self.tol = tol
        self.random_state = random_state

    # -- bantu --
    def _gamma_value(self, X):
        if self.gamma == "scale":
            return 1.0 / (X.shape[1] * X.var())
        return float(self.gamma)

    def _train_pair(self, K, yb, Cvec):
        return BinarySVM(tol=self.tol).fit(K, yb, Cvec)

    def fit(self, X, y):
        X = np.asarray(X, dtype=np.float64)
        self.classes_ = np.unique(y)
        k = len(self.classes_)
        self.gamma_ = self._gamma_value(X)
        counts = np.array([np.sum(y == c) for c in self.classes_])
        if self.class_weight == "balanced":
            w = len(y) / (k * counts)
        else:
            w = np.ones(k)
        yi = np.searchsorted(self.classes_, y)
        Cs = self.C * w[yi]
        K = rbf_kernel(X, X, self.gamma_)
        rng = np.random.RandomState(self.random_state)

        self.pairs_ = []
        used = set()
        for a in range(k):
            for b in range(a + 1, k):
                idx = np.where((yi == a) | (yi == b))[0]
                yb = np.where(yi[idx] == a, 1.0, -1.0)
                Kp = K[np.ix_(idx, idx)]
                m = self._train_pair(Kp, yb, Cs[idx])
                pair = {"a": a, "b": b, "sv": idx[m.sv_], "coef": m.coef_, "bias": m.b_}
                if self.probability:
                    # nilai keputusan dari data yang tidak dipakai melatih (validasi silang internal)
                    f = np.zeros(len(idx))
                    order = rng.permutation(len(idx))
                    folds = np.array_split(order, self.platt_folds)
                    for fo in folds:
                        tr = np.setdiff1d(np.arange(len(idx)), fo)
                        if len(np.unique(yb[tr])) < 2:
                            f[fo] = 0.0
                            continue
                        mm = self._train_pair(Kp[np.ix_(tr, tr)], yb[tr], Cs[idx][tr])
                        f[fo] = mm.decision(Kp[np.ix_(fo, tr[mm.sv_])])
                    pair["A"], pair["B"] = fit_platt(f, yb)
                self.pairs_.append(pair)
                used.update(pair["sv"].tolist())

        # simpan hanya support vector yang dipakai
        self.sv_index_ = np.array(sorted(used))
        self.support_vectors_ = X[self.sv_index_]
        pos = {g: i for i, g in enumerate(self.sv_index_)}
        for p in self.pairs_:
            p["sv"] = np.array([pos[g] for g in p["sv"]], dtype=int)
        return self

    def decision_pairs(self, X):
        """Nilai f(x) untuk 28 pasangan: matriks n x 28."""
        Ksv = rbf_kernel(np.asarray(X, dtype=np.float64), self.support_vectors_, self.gamma_)
        return np.column_stack([Ksv[:, p["sv"]] @ p["coef"] + p["bias"] for p in self.pairs_])

    def predict_vote(self, X):
        """Kelas hasil pemungutan suara (pembanding, Subbab 3.7 langkah 4)."""
        D = self.decision_pairs(X)
        k = len(self.classes_)
        votes = np.zeros((len(D), k), dtype=int)
        for c, p in enumerate(self.pairs_):
            win = np.where(D[:, c] > 0, p["a"], p["b"])
            votes[np.arange(len(D)), win] += 1
        return self.classes_[np.argmax(votes, axis=1)]

    def predict_proba(self, X):
        """Platt scaling per pasangan lalu penggabungan menjadi peluang 8 kelas."""
        if not self.probability:
            raise RuntimeError("Model dilatih dengan probability=False")
        D = self.decision_pairs(X)
        k = len(self.classes_)
        out = np.zeros((len(D), k))
        for n in range(len(D)):
            R = np.zeros((k, k))
            for c, p in enumerate(self.pairs_):
                r = float(sigmoid(np.array([D[n, c]]), p["A"], p["B"])[0])
                r = min(max(r, 1e-7), 1 - 1e-7)
                R[p["a"], p["b"]] = r
                R[p["b"], p["a"]] = 1 - r
            out[n] = couple_probabilities(R)
        return out

    def predict(self, X):
        """Kelas akhir = peluang tertinggi bila probability=True, selain itu hasil voting."""
        if self.probability:
            return self.classes_[np.argmax(self.predict_proba(X), axis=1)]
        return self.predict_vote(X)
