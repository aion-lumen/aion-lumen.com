#!/usr/bin/env python3
"""
verify_fall5.py — Executable numerical truth probe for Science Minesweeper Stage 2, Case 5.

Tests whether the D2-DMC mechanism (displaced phonon vacuum, arXiv:2612.39730v1)
transfers constructively to Open Path Integrals for nuclear momentum distributions
(arXiv:2612.37703v1), separating:
  (A) Standard Open-PIMC (Baseline: normal-mode/staging + centroid Metropolis)
  (B) Trivial global/static coordinate shift (Negative Control)
  (C1) Displaced harmonic reference reweighting (and unshifted C1-bare control)
  (C2) Centroid-displaced bath coordinates (unit-Jacobian Lang-Firsov-like decoupling)

All ground truths (<p^2> and g(r)) are computed via exact numerical diagonalization
in pure Python (standard library only, 100% deterministic).
"""

import math
import random
import time


# =============================================================================
# 1. Pure-Python Symmetric Eigensolver (Householder Tridiagonalization + QL)
# =============================================================================

def symmetric_eigh(mat):
    """
    Compute all eigenvalues and eigenvectors of a real symmetric matrix (list of lists).
    Uses Householder tridiagonalization followed by implicit QL with Wilkinson shifts.
    Returns (evals_sorted, evecs_cols) where evecs_cols[i][k] is component i of eigenvector k.
    """
    n = len(mat)
    a = [row[:] for row in mat]
    d = [0.0] * n
    e = [0.0] * n

    # Householder reduction to tridiagonal form
    for i in range(n - 1, 0, -1):
        l = i - 1
        h = 0.0
        scale = 0.0
        if l > 0:
            for k in range(l + 1):
                scale += abs(a[i][k])
            if scale == 0.0:
                e[i] = a[i][l]
            else:
                inv_scale = 1.0 / scale
                for k in range(l + 1):
                    a[i][k] *= inv_scale
                    h += a[i][k] * a[i][k]
                f = a[i][l]
                g = -math.copysign(math.sqrt(h), f)
                e[i] = scale * g
                h -= f * g
                a[i][l] = f - g
                f = 0.0
                for j in range(l + 1):
                    a[j][i] = a[i][j] / h
                    g = 0.0
                    for k in range(j + 1):
                        g += a[j][k] * a[i][k]
                    for k in range(j + 1, l + 1):
                        g += a[k][j] * a[i][k]
                    e[j] = g / h
                    f += e[j] * a[i][j]
                hh = f / (h + h)
                for j in range(l + 1):
                    f = a[i][j]
                    g = e[j] - hh * f
                    e[j] = g
                    for k in range(j + 1):
                        a[j][k] -= f * e[k] + g * a[i][k]
        else:
            e[i] = a[i][l]
        d[i] = h

    d[0] = 0.0
    e[0] = 0.0
    for i in range(n):
        l = i - 1
        if d[i] != 0.0:
            for j in range(l + 1):
                g = 0.0
                for k in range(l + 1):
                    g += a[i][k] * a[k][j]
                for k in range(l + 1):
                    a[k][j] -= g * a[k][i]
        d[i] = a[i][i]
        a[i][i] = 1.0
        for j in range(l + 1):
            a[j][i] = 0.0
            a[i][j] = 0.0

    # Implicit QL algorithm on tridiagonal matrix
    for i in range(1, n):
        e[i - 1] = e[i]
    e[n - 1] = 0.0

    for l in range(n):
        iter_count = 0
        while True:
            m = l
            while m < n - 1:
                dd = abs(d[m]) + abs(d[m + 1])
                if abs(e[m]) <= 1e-15 * dd:
                    break
                m += 1
            if m == l:
                break
            iter_count += 1
            if iter_count > 60:
                raise RuntimeError("QL eigensolver failed to converge")
            g = (d[l + 1] - d[l]) / (2.0 * e[l])
            r = math.hypot(g, 1.0)
            g = d[m] - d[l] + e[l] / (g + math.copysign(r, g))
            s = 1.0
            c = 1.0
            p = 0.0
            for i in range(m - 1, l - 1, -1):
                f = s * e[i]
                b = c * e[i]
                r = math.hypot(f, g)
                e[i + 1] = r
                if r == 0.0:
                    d[i + 1] -= p
                    e[m] = 0.0
                    break
                s = f / r
                c = g / r
                g = d[i + 1] - p
                r = (d[i] - g) * s + 2.0 * c * b
                p = s * r
                d[i + 1] = g + p
                g = c * r - b
                for k in range(n):
                    f = a[k][i + 1]
                    a[k][i + 1] = s * a[k][i] + c * f
                    a[k][i] = c * a[k][i] - s * f
            else:
                d[l] -= p
                e[l] = g
                e[m] = 0.0

    # Sort eigenvalues ascending
    order = sorted(range(n), key=lambda idx: d[idx])
    evals = [d[idx] for idx in order]
    evecs = [[a[row][idx] for idx in order] for row in range(n)]
    return evals, evecs


def cholesky_decomp(mat):
    """Lower-triangular Cholesky decomposition L such that A = L L^T."""
    n = len(mat)
    L = [[0.0] * n for _ in range(n)]
    for i in range(n):
        for j in range(i + 1):
            s = mat[i][j]
            for k in range(j):
                s -= L[i][k] * L[j][k]
            if i == j:
                if s <= 0.0:
                    raise ValueError("Matrix is not positive definite")
                L[i][j] = math.sqrt(s)
            else:
                L[i][j] = s / L[j][j]
    return L


def cholesky_solve(L, b):
    """Solve (L L^T) x = b given lower-triangular Cholesky factor L."""
    n = len(L)
    y = [0.0] * n
    for i in range(n):
        s = b[i]
        for k in range(i):
            s -= L[i][k] * y[k]
        y[i] = s / L[i][i]
    x = [0.0] * n
    for i in range(n - 1, -1, -1):
        s = y[i]
        for k in range(i + 1, n):
            s -= L[k][i] * x[k]
        x[i] = s / L[i][i]
    return x


def solve_lt(L, z):
    """Solve L^T x = z so that if z ~ N(0, I), x ~ N(0, (L L^T)^{-1})."""
    n = len(L)
    x = [0.0] * n
    for i in range(n - 1, -1, -1):
        s = z[i]
        for k in range(i + 1, n):
            s -= L[k][i] * x[k]
        x[i] = s / L[i][i]
    return x


# =============================================================================
# 2. Exact Numerical Diagonalization (1D FGH/Sinc-DVR and 2D Polaron Basis)
# =============================================================================

def exact_1d_diag(V_func, beta, q_center=2.0, L=12.0, N=96, r_grid=None):
    """
    Exact 1D quantum diagonalization on a uniform periodic grid (Fourier Grid Hamiltonian,
    hbar = m = 1) with grid spacing dq = L / N.
    If r_grid entries are exact integer multiples of dq, g(r) has zero interpolation error.
    """
    dq = L / N
    qs = [q_center - 0.5 * L + k * dq for k in range(N)]

    # Exact FGH kinetic matrix on periodic grid (even N):
    # T_{jk} = (1/N) sum_{m=-N/2+1}^{N/2} (1/2) (2 pi m / L)^2 cos(2 pi m (j-k) / N)
    # Using exact closed-form trigonometric sum for periodic grid:
    T_row = [0.0] * N
    dk = 2.0 * math.pi / L
    half_n = N // 2
    for d in range(N):
        val = 0.0
        for m in range(1, half_n):
            k_m = m * dk
            val += (k_m * k_m) * math.cos(2.0 * math.pi * m * d / N)
        # Nyquist mode m = N/2 (counted once)
        k_nyq = half_n * dk
        val += 0.5 * (k_nyq * k_nyq) * ((-1) ** d)
        T_row[d] = val / N  # (1/2) factor absorbed by doubling m=1..N/2-1

    H = [[0.0] * N for _ in range(N)]
    for i in range(N):
        for j in range(N):
            H[i][j] = T_row[(i - j) % N]
        H[i][i] += V_func(qs[i])

    evals, evecs = symmetric_eigh(H)
    e0 = evals[0]
    weights = [math.exp(-beta * (ev - e0)) for ev in evals]
    Z = sum(weights)
    probs = [w / Z for w in weights]

    # <q> and <p^2> = 2 <T>
    mean_q = 0.0
    mean_p2 = 0.0
    for n_idx, pn in enumerate(probs):
        if pn < 1e-16:
            continue
        psi = [evecs[i][n_idx] for i in range(N)]
        q_exp = sum(psi[i] * psi[i] * qs[i] for i in range(N))
        # <T> = <H> - <V>
        v_exp = sum(psi[i] * psi[i] * V_func(qs[i]) for i in range(N))
        t_exp = evals[n_idx] - v_exp
        mean_q += pn * q_exp
        mean_p2 += pn * (2.0 * t_exp)

    g_vals = {}
    if r_grid is not None:
        for r in r_grid:
            shift = int(round(r / dq))
            if abs(shift * dq - r) > 1e-9:
                raise ValueError(f"r={r} is not an integer multiple of dq={dq}")
            gr = 0.0
            for n_idx, pn in enumerate(probs):
                if pn < 1e-16:
                    continue
                s = 0.0
                for i in range(N):
                    j = (i + shift) % N
                    s += evecs[i][n_idx] * evecs[j][n_idx]
                gr += pn * s
            g_vals[r] = gr

    return {
        "E0": e0,
        "mean_q": mean_q,
        "p2": mean_p2,
        "g": g_vals,
        "evals": evals[:6],
    }


def exact_2d_polaron_diag(V_sys, omega_b, c_coup, beta, q_center=2.0, Lq=10.0,
                          Nq_grid=80, n_sys_basis=14, n_bath_basis=14, r_grid=None):
    """
    Exact 2D diagonalization of the coupled system + harmonic bath Hamiltonian (hbar=m=M=1):
      H = p^2/2 + V_sys(q) + P^2/2 + (1/2) omega_b^2 (Q - (c/omega_b^2) q)^2
    Method:
      1. Solve 1D system Hamiltonian H_s = p^2/2 + V_sys(q) + (c^2 / (2 omega_b^2)) (q - q_bar)^2
         on a fine grid to get orthonormal system eigenstates |u_a> (a = 0..n_sys_basis-1).
      2. Center the harmonic bath basis at Q_bar = (c / omega_b^2) q_bar so that
         H_b = P^2/2 + (1/2) omega_b^2 (Q - Q_bar)^2 has exact Fock states |v_b> (b = 0..n_bath_basis-1).
      3. In the product basis |u_a>|v_b>, the coupling is -c (q - q_bar)(Q - Q_bar),
         which is exact and sparse (tridiagonal in bath index b).
      4. Diagonalize the (n_sys_basis * n_bath_basis) matrix and compute exact <p^2> and g(r).
    """
    dq = Lq / Nq_grid
    qs = [q_center - 0.5 * Lq + k * dq for k in range(Nq_grid)]
    q_bar = q_center  # shift reference for bath basis only (exact unitary change of basis)

    # 1D kinetic matrix on periodic grid
    T_row = [0.0] * Nq_grid
    dk = 2.0 * math.pi / Lq
    half_n = Nq_grid // 2
    for d in range(Nq_grid):
        val = 0.0
        for m in range(1, half_n):
            k_m = m * dk
            val += (k_m * k_m) * math.cos(2.0 * math.pi * m * d / Nq_grid)
        k_nyq = half_n * dk
        val += 0.5 * (k_nyq * k_nyq) * ((-1) ** d)
        T_row[d] = val / Nq_grid

    # H_s includes counterterm (c^2 / (2 omega_b^2)) (q - q_bar)^2
    k_ct = (c_coup * c_coup) / (omega_b * omega_b)
    Hs = [[0.0] * Nq_grid for _ in range(Nq_grid)]
    for i in range(Nq_grid):
        for j in range(Nq_grid):
            Hs[i][j] = T_row[(i - j) % Nq_grid]
        dq_bar = qs[i] - q_bar
        Hs[i][i] += V_sys(qs[i]) + 0.5 * k_ct * dq_bar * dq_bar

    es_vals, es_vecs = symmetric_eigh(Hs)
    ns = n_sys_basis
    nb = n_bath_basis

    # Precompute system matrix elements: <a|(q - q_bar)|a'>, <a|T_q|a'>, and shift overlap <a|S_r|a'>
    q_mat = [[0.0] * ns for _ in range(ns)]
    t_mat = [[0.0] * ns for _ in range(ns)]
    for a in range(ns):
        for ap in range(a, ns):
            s_q = 0.0
            s_v = 0.0
            for i in range(Nq_grid):
                prod = es_vecs[i][a] * es_vecs[i][ap]
                dq_bar = qs[i] - q_bar
                s_q += prod * dq_bar
                s_v += prod * (V_sys(qs[i]) + 0.5 * k_ct * dq_bar * dq_bar)
            q_mat[a][ap] = s_q
            q_mat[ap][a] = s_q
            # <a|T|ap> = es_vals[a] delta_{a,ap} - <a|V_s_tot|ap>
            t_val = (es_vals[a] if a == ap else 0.0) - s_v
            t_mat[a][ap] = t_val
            t_mat[ap][a] = t_val

    # Build full 2D Hamiltonian in |a, b> basis, idx = a * nb + b
    dim = ns * nb
    H2d = [[0.0] * dim for _ in range(dim)]
    for a in range(ns):
        for b in range(nb):
            idx = a * nb + b
            H2d[idx][idx] = es_vals[a] + omega_b * (b + 0.5)
    # Coupling: -c (q - q_bar) (Q - Q_bar), where <b|Q - Q_bar|b+1> = sqrt((b+1)/(2 omega_b))
    for a in range(ns):
        for ap in range(ns):
            q_el = -c_coup * q_mat[a][ap]
            for b in range(nb - 1):
                qb_el = math.sqrt((b + 1) / (2.0 * omega_b))
                idx1 = a * nb + b
                idx2 = ap * nb + (b + 1)
                H2d[idx1][idx2] += q_el * qb_el
                H2d[idx2][idx1] += q_el * qb_el

    evals2, evecs2 = symmetric_eigh(H2d)
    e0 = evals2[0]
    w2 = [math.exp(-beta * (ev - e0)) for ev in evals2]
    Z2 = sum(w2)
    probs2 = [w / Z2 for w in w2]

    # Reduced system density matrix in |a> basis: rho_sys[a][ap] = sum_n p_n sum_b C_{a,b}^n C_{ap,b}^n
    rho_sys = [[0.0] * ns for _ in range(ns)]
    for n_idx, pn in enumerate(probs2):
        if pn < 1e-16:
            continue
        for a in range(ns):
            base_a = a * nb
            for ap in range(a, ns):
                base_ap = ap * nb
                s = 0.0
                for b in range(nb):
                    s += evecs2[base_a + b][n_idx] * evecs2[base_ap + b][n_idx]
                rho_sys[a][ap] += pn * s
    for a in range(ns):
        for ap in range(a + 1, ns):
            rho_sys[ap][a] = rho_sys[a][ap]

    # Exact <p^2> = 2 Tr(rho_sys T_q)
    mean_p2 = 0.0
    mean_q = q_bar
    for a in range(ns):
        for ap in range(ns):
            mean_p2 += 2.0 * rho_sys[a][ap] * t_mat[ap][a]
            mean_q += rho_sys[a][ap] * q_mat[ap][a]

    # Exact g(r) = Tr(rho_sys S_r)
    g_vals = {}
    if r_grid is not None:
        for r in r_grid:
            shift = int(round(r / dq))
            if abs(shift * dq - r) > 1e-9:
                raise ValueError(f"r={r} is not an integer multiple of dq={dq}")
            gr = 0.0
            for a in range(ns):
                for ap in range(ns):
                    if abs(rho_sys[a][ap]) < 1e-16:
                        continue
                    ov = 0.0
                    for i in range(Nq_grid):
                        j = (i + shift) % Nq_grid
                        ov += es_vecs[i][a] * es_vecs[j][ap]
                    gr += rho_sys[a][ap] * ov
            g_vals[r] = gr

    return {
        "E0": e0,
        "mean_q": mean_q,
        "p2": mean_p2,
        "g": g_vals,
    }


# =============================================================================
# 3. Statistical Helpers (Autocorrelation Time, Block SE, Kish ESS)
# =============================================================================

def stats_mcmc(series, n_blocks=20):
    """
    Compute mean, block-averaged standard error, Sokal-windowed integrated
    autocorrelation time tau_int, and ESS = N / tau_int for an MCMC trace.
    """
    n = len(series)
    mean = sum(series) / n
    centered = [x - mean for x in series]
    var = sum(x * x for x in centered) / n

    # Non-overlapping block means for robust SE
    bsize = n // n_blocks
    bmeans = []
    for b in range(n_blocks):
        chunk = series[b * bsize:(b + 1) * bsize]
        bmeans.append(sum(chunk) / bsize)
    bmean_avg = sum(bmeans) / n_blocks
    bvar = sum((bm - bmean_avg) ** 2 for bm in bmeans) / (n_blocks - 1)
    se_block = math.sqrt(bvar / n_blocks)

    # Sokal automatic windowing for tau_int (c_window = 6)
    if var <= 1e-30:
        tau_int = 1.0
    else:
        max_lag = min(n // 10, 400)
        tau_int = 1.0
        for lag in range(1, max_lag + 1):
            cov = 0.0
            lim = n - lag
            for i in range(lim):
                cov += centered[i] * centered[i + lag]
            rho = (cov / lim) / var
            if rho <= 0.0 and lag > 5:
                break
            tau_int += 2.0 * rho
            if lag >= 6.0 * tau_int:
                break
        tau_int = max(1.0, tau_int)

    ess = n / tau_int
    return mean, se_block, tau_int, ess


def stats_reweighted(obs, log_w, n_blocks=20):
    """
    Compute ratio estimate sum(w_i O_i) / sum(w_i), block-averaged SE,
    and Kish ESS = (sum w)^2 / sum(w^2) from log weights.
    """
    n = len(obs)
    m_lw = max(log_w)
    ws = [math.exp(lw - m_lw) for lw in log_w]
    sum_w = sum(ws)
    sum_w2 = sum(w * w for w in ws)
    est = sum(w * o for w, o in zip(ws, obs)) / sum_w
    ess = (sum_w * sum_w) / sum_w2

    bsize = n // n_blocks
    bests = []
    for b in range(n_blocks):
        lo = b * bsize
        hi = lo + bsize
        sw = sum(ws[lo:hi])
        so = sum(ws[i] * obs[i] for i in range(lo, hi))
        bests.append(so / sw)
    bavg = sum(bests) / n_blocks
    bvar = sum((bm - bavg) ** 2 for bm in bests) / (n_blocks - 1)
    se_block = math.sqrt(bvar / n_blocks)
    return est, se_block, ess


def stats_ratio_of_means(log_w_num, log_w_den, prefactor=1.0, n_blocks=20):
    """
    Compute prefactor * <exp(log_w_num)> / <exp(log_w_den)> with block SE and Kish ESS of numerator.
    """
    n = len(log_w_num)
    mn = max(log_w_num)
    md = max(log_w_den)
    wn = [math.exp(lw - mn) for lw in log_w_num]
    wd = [math.exp(lw - md) for lw in log_w_den]
    log_shift = mn - md
    scale = prefactor * math.exp(log_shift)
    est = scale * (sum(wn) / sum(wd))
    ess_num = (sum(wn) ** 2) / sum(w * w for w in wn)

    bsize = n // n_blocks
    bests = []
    for b in range(n_blocks):
        lo = b * bsize
        hi = lo + bsize
        bests.append(scale * (sum(wn[lo:hi]) / sum(wd[lo:hi])))
    bavg = sum(bests) / n_blocks
    bvar = sum((bm - bavg) ** 2 for bm in bests) / (n_blocks - 1)
    se_block = math.sqrt(bvar / n_blocks)
    return est, se_block, ess_num


# =============================================================================
# 4. Exact Discretized Harmonic Open-Path Reference Geometry
# =============================================================================

def harmonic_p2_estimators_exact(P, beta, omega0):
    """
    Exact finite-P harmonic oscillator formulas (hbar = m = 1, a = beta * omega0 / (2P)):
      - Closed-path centroid-virial estimator: p2_cv = omega0 * coth(P * asinh(a)) / (2 * sqrt(1 + a^2))
      - Open-path end-to-end curvature:        -g_P''(0) = (1 + a^2) * p2_cv
    """
    a = 0.5 * beta * omega0 / P
    s = math.sqrt(1.0 + a * a)
    p2_cv = 0.5 * omega0 / (s * math.tanh(P * math.asinh(a)))
    neg_gpp0 = (1.0 + a * a) * p2_cv
    return p2_cv, neg_gpp0


def trotter_1d_transfer_Z(V_func, beta, P, q_center=0.0, L=10.0, N_grid=80, mass=1.0):
    """
    Exact 1D symmetric P-bead Trotter partition function Z_P(V) on a uniform grid
    (P must be a power of 2) via repeated squaring of the symmetric Trotter kernel:
      K_{ij} = dq * sqrt(mass / (2 pi tau)) * exp(-tau/2 * (V_i + V_j) - mass*(q_i - q_j)^2 / (2 tau)).
    """
    if P & (P - 1) != 0:
        raise ValueError("P must be a power of 2 for repeated squaring")
    tau = beta / P
    dq = L / N_grid
    qs = [q_center - 0.5 * L + (k + 0.5) * dq for k in range(N_grid)]
    vs = [V_func(q) for q in qs]
    pref = dq * math.sqrt(mass / (2.0 * math.pi * tau))
    half_v = [math.exp(-0.5 * tau * v) for v in vs]

    K = [[0.0] * N_grid for _ in range(N_grid)]
    inv_2tau = mass / (2.0 * tau)
    for i in range(N_grid):
        hi = half_v[i]
        qi = qs[i]
        for j in range(i, N_grid):
            diff = qi - qs[j]
            val = pref * hi * half_v[j] * math.exp(-inv_2tau * diff * diff)
            K[i][j] = val
            K[j][i] = val

    # Repeated squaring log2(P) times (stabilized by rescaling to avoid underflow/overflow)
    log_scale = 0.0
    n_sq = int(round(math.log2(P)))
    for _ in range(n_sq):
        # Rescale before squaring
        m_val = max(max(row) for row in K)
        if m_val > 0.0:
            inv_m = 1.0 / m_val
            K = [[x * inv_m for x in row] for row in K]
            log_scale = 2.0 * (log_scale + math.log(m_val))
        else:
            log_scale *= 2.0
        # Matrix multiply K @ K (K is symmetric)
        K2 = [[0.0] * N_grid for _ in range(N_grid)]
        for i in range(N_grid):
            Ki = K[i]
            for j in range(i, N_grid):
                Kj = K[j]
                s = 0.0
                for k in range(N_grid):
                    s += Ki[k] * Kj[k]
                K2[i][j] = s
                K2[j][i] = s
        K = K2

    tr = sum(K[i][i] for i in range(N_grid))
    return log_scale + math.log(tr)


def trotter_1d_virial_p2(V_func, beta, P, q_center=2.0, L=10.0, N_grid=80, dm=1e-5):
    """
    Exact finite-P closed-path centroid-virial <p^2>_CV via logarithmic mass derivative:
      <p^2>_CV = (2/beta) * (d ln Z_P / d ln m)|_{m=1} + 1/beta ... wait:
    Recall Z_P(m) = integral dq (m/(2 pi tau))^{P/2} exp(-m/(2 tau) sum (dq)^2 - tau sum V).
    By scaling q_j -> qbar + m^{-1/2} (q_j - qbar) (exact centroid-virial identity!):
      d ln Z_P / d ln m = (1/2) - (beta / 2) * (1/P) sum_j <(q_j - qbar) V'(q_j)>
      Wait: check sign!
      Rescaling internal modes u_j = m^{1/2} (q_j - qbar) removes m from the kinetic action
      and leaves Jacobian m^{-(P-1)/2}, canceling all but m^{1/2} of the prefactor m^{P/2}!
      Thus Z_P(m) = m^{1/2} * integral dqbar du exp(-S_kin[u] - tau sum V(qbar + m^{-1/2} u_j)).
      Differentiating ln Z_P(m) wrt ln m at m=1 gives:
        d ln Z_P / d ln m = 1/2 + (beta / 2) * (1/P) sum_j <(q_j - qbar) V'(q_j)> = (beta / 2) * p^2_CV!
    Therefore: p^2_CV = (2 / beta) * (d ln Z_P / d ln m)|_{m=1}.
    """
    lnZ_p = trotter_1d_transfer_Z(V_func, beta, P, q_center=q_center, L=L, N_grid=N_grid, mass=1.0 + dm)
    lnZ_m = trotter_1d_transfer_Z(V_func, beta, P, q_center=q_center, L=L, N_grid=N_grid, mass=1.0 - dm)
    dlnZ_dlnm = (lnZ_p - lnZ_m) / (math.log(1.0 + dm) - math.log(1.0 - dm))
    return (2.0 / beta) * dlnZ_dlnm


def build_harmonic_ring_prec(P, beta, omega0):
    """
    Build the exact P x P closed-ring precision matrix M for a 1D harmonic oscillator
    (m = 1, hbar = 1) with frequency omega0, plus its Cholesky factor L, exact open-path
    variance sigma_p2_P = c0 - b^T M^{-1} b, and linear mean-shift vector u = -M^{-1} b.
    """
    tau = beta / P
    M = [[0.0] * P for _ in range(P)]
    diag = 2.0 / tau + tau * omega0 * omega0
    off = -1.0 / tau
    for j in range(P):
        M[j][j] = diag
        M[j][(j + 1) % P] += off
        M[j][(j - 1) % P] += off
    L = cholesky_decomp(M)

    b = [0.0] * P
    b[1] += 0.5 / tau
    b[P - 1] -= 0.5 / tau
    Minv_b = cholesky_solve(L, b)
    c0 = 0.5 / tau + 0.25 * tau * omega0 * omega0
    b_Minv_b = sum(b[j] * Minv_b[j] for j in range(P))
    sigma_p2_P = c0 - b_Minv_b
    u_shift = [-v for v in Minv_b]  # mu(r) = r * u_shift
    return L, sigma_p2_P, u_shift


def build_free_bridge_cholesky(P, beta):
    """
    Build Cholesky factor for the (P-1) x (P-1) internal free-particle bridge precision matrix
    (pinned endpoints u_0 = u_P = 0) so we can perform exact staging / internal normal-mode draws.
    """
    tau = beta / P
    m_int = P - 1
    K = [[0.0] * m_int for _ in range(m_int)]
    for i in range(m_int):
        K[i][i] = 2.0 / tau
        if i > 0:
            K[i][i - 1] = -1.0 / tau
        if i < m_int - 1:
            K[i][i + 1] = -1.0 / tau
    return cholesky_decomp(K)


# =============================================================================
# 5. Experiment 1: 1D Anharmonic Oscillators (Baseline A, Shift B, Reweight C1)
# =============================================================================

def run_1d_pimc_mcmc(V_func, dV_func, beta, P, n_samples, n_burn, r_grid,
                     seed, coord_shift=0.0, step_centroid=0.65):
    """
    Standard Closed-Path Staging + Centroid PIMC (Baseline A if coord_shift=0,
    Trivial Coordinate Shift Negative Control B if coord_shift != 0).
    Uses exact free-particle internal bridge staging proposals (accepting on V diff)
    + centroid Metropolis translation.
    Evaluates:
      - <p^2> via exact centroid-virial estimator: 1/beta + (1/P) sum_j (q_j - q_bar) V'(q_j)
      - g(r) via exact Lin-Morrone-Car-Parrinello (2010) displaced-path identity on closed paths.
    """
    rng = random.Random(seed)
    tau = beta / P
    L_bridge = build_free_bridge_cholesky(P, beta)
    s_lin = [j / P - 0.5 for j in range(P + 1)]
    w_end = [0.5] + [1.0] * (P - 1) + [0.5]

    # Working coordinates q'_j = q_j - coord_shift; physical coordinate is q_j = q'_j + coord_shift
    def V_eff(qp):
        return V_func(qp + coord_shift)

    def dV_eff(qp):
        return dV_func(qp + coord_shift)

    # Initialize at physical q = 0 -> q' = -coord_shift (equilibrium burn-in removes start bias)
    q = [-coord_shift] * P
    v_beads = [V_eff(x) for x in q]
    v_sum = sum(v_beads)

    def sample_bridge():
        z = [rng.gauss(0.0, 1.0) for _ in range(P - 1)]
        return solve_lt(L_bridge, z)

    t0 = time.perf_counter()
    acc_cent = 0
    acc_stage = 0
    total_steps = n_burn + n_samples

    p2_trace = []
    gr_traces = {r: [] for r in r_grid}

    for step in range(total_steps):
        # Move 1: Centroid shift
        dq = rng.uniform(-step_centroid, step_centroid)
        q_new = [x + dq for x in q]
        v_new = [V_eff(x) for x in q_new]
        v_new_sum = sum(v_new)
        dS = tau * (v_new_sum - v_sum)
        if dS <= 0.0 or rng.random() < math.exp(-dS):
            q = q_new
            v_beads = v_new
            v_sum = v_new_sum
            if step >= n_burn:
                acc_cent += 1

        # Move 2: Exact free-particle staging redraw of all internal beads (pinned at random bead k0)
        k0 = rng.randrange(P)
        anchor = q[k0]
        u = sample_bridge()
        q_prop = q[:]
        v_prop = v_beads[:]
        v_prop_sum = v_beads[k0]
        for m in range(1, P):
            idx = (k0 + m) % P
            val = anchor + u[m - 1]
            q_prop[idx] = val
            vv = V_eff(val)
            v_prop[idx] = vv
            v_prop_sum += vv
        dS_stage = tau * (v_prop_sum - v_sum)
        if dS_stage <= 0.0 or rng.random() < math.exp(-dS_stage):
            q = q_prop
            v_beads = v_prop
            v_sum = v_prop_sum
            if step >= n_burn:
                acc_stage += 1

        if step >= n_burn:
            # Centroid-virial estimator for <p^2>
            qbar = sum(q) / P
            vir = 0.0
            for j in range(P):
                vir += (q[j] - qbar) * dV_eff(q[j])
            p2_trace.append(1.0 / beta + vir / P)

            # Exact LMCP displaced-path estimator for g(r)
            for r in r_grid:
                dS_r = 0.0
                for j in range(P + 1):
                    idx = j % P
                    dS_r += w_end[j] * (V_eff(q[idx] + s_lin[j] * r) - v_beads[idx])
                gr_traces[r].append(math.exp(-0.5 * r * r / beta - tau * dS_r))

    elapsed = time.perf_counter() - t0
    p2_mean, p2_se, p2_tau, p2_ess = stats_mcmc(p2_trace)
    g_stats = {}
    for r in r_grid:
        gm, gse, gtau, gess = stats_mcmc(gr_traces[r])
        g_stats[r] = (gm, gse, gtau, gess)

    return {
        "p2": (p2_mean, p2_se, p2_tau, p2_ess),
        "g": g_stats,
        "time": elapsed,
        "acc_cent": acc_cent / n_samples,
        "acc_stage": acc_stage / n_samples,
    }


def run_1d_open_chain_mcmc(V_func, beta, P, n_samples, n_burn, r_grid,
                           seed, coord_shift=0.0, step_cent=0.65, step_r=0.80, dr_bin=0.08):
    """
    Direct Unconstrained Open-Path PIMC (as in Morrone et al. 2007 / Zheng-Manolopoulos-Ceriotti 2026)
    sampling (q_0, ..., q_P) directly from pi_open to verify g(r) = p_open(r) / p_open(0).
    """
    rng = random.Random(seed)
    tau = beta / P
    L_bridge = build_free_bridge_cholesky(P, beta)
    s_lin = [j / P - 0.5 for j in range(P + 1)]
    w_end = [0.5] + [1.0] * (P - 1) + [0.5]

    def V_eff(qp):
        return V_func(qp + coord_shift)

    # Represent open path by (x_mid, r, u_1..u_{P-1}) where q_j = x_mid + s_j * r + u_j
    x_mid = -coord_shift
    r_cur = 0.0
    u_cur = [0.0] * (P - 1)

    def eval_V_action(xm, rv, uv):
        s = w_end[0] * V_eff(xm - 0.5 * rv) + w_end[P] * V_eff(xm + 0.5 * rv)
        for j in range(1, P):
            s += V_eff(xm + s_lin[j] * rv + uv[j - 1])
        return tau * s

    v_act = eval_V_action(x_mid, r_cur, u_cur)
    t0 = time.perf_counter()

    r_trace = []
    for step in range(n_burn + n_samples):
        # Move 1: midpoint x_mid shift
        xm_new = x_mid + rng.uniform(-step_cent, step_cent)
        va_new = eval_V_action(xm_new, r_cur, u_cur)
        dS = va_new - v_act
        if dS <= 0.0 or rng.random() < math.exp(-dS):
            x_mid = xm_new
            v_act = va_new

        # Move 2: end-to-end r shift (includes kinetic r^2 / (2 beta))
        r_new = r_cur + rng.uniform(-step_r, step_r)
        va_new = eval_V_action(x_mid, r_new, u_cur)
        dS = (va_new - v_act) + (r_new * r_new - r_cur * r_cur) / (2.0 * beta)
        if dS <= 0.0 or rng.random() < math.exp(-dS):
            r_cur = r_new
            v_act = va_new

        # Move 3: exact free-bridge redraw of u_1..u_{P-1}
        z = [rng.gauss(0.0, 1.0) for _ in range(P - 1)]
        u_new = solve_lt(L_bridge, z)
        va_new = eval_V_action(x_mid, r_cur, u_new)
        dS = va_new - v_act
        if dS <= 0.0 or rng.random() < math.exp(-dS):
            u_cur = u_new
            v_act = va_new

        if step >= n_burn:
            r_trace.append(abs(r_cur))

    elapsed = time.perf_counter() - t0
    # Compute g(r) = p_open(r) / p_open(0) using symmetric bins of half-width dr_bin
    # Note: for r = 0, |r| in [0, dr_bin] has width dr_bin; for r > 0, |r| in [r - dr_bin, r + dr_bin] has width 2*dr_bin
    n_blocks = 20
    bsize = n_samples // n_blocks
    g_stats = {}
    _, _, r_tau, r_ess = stats_mcmc([x * x for x in r_trace])
    for r in r_grid:
        bests = []
        c0_tot = 0
        cr_tot = 0
        for b in range(n_blocks):
            chunk = r_trace[b * bsize:(b + 1) * bsize]
            c0 = sum(1 for val in chunk if val < dr_bin)
            cr = sum(1 for val in chunk if abs(val - r) < dr_bin)
            c0_tot += c0
            cr_tot += cr
            if c0 > 0:
                bests.append((0.5 * cr) / c0)
        est = (0.5 * cr_tot) / c0_tot if c0_tot > 0 else 0.0
        if len(bests) >= 2:
            bavg = sum(bests) / len(bests)
            bvar = sum((x - bavg) ** 2 for x in bests) / (len(bests) - 1)
            se = math.sqrt(bvar / len(bests))
        else:
            se = float("nan")
        g_stats[r] = (est, se, r_tau, r_ess)

    return {"g": g_stats, "r2_tau": r_tau, "r2_ess": r_ess, "time": elapsed}


def run_1d_reweighted_harmonic(V_func, dV_func, beta, P, n_samples, r_grid,
                               seed, q_ref, omega_ref):
    """
    Candidate (C1): Displaced Harmonic Reference Reweighting.
    Draws exact i.i.d. closed and open paths from H_ref = p^2/2 + (1/2) omega_ref^2 (q - q_ref)^2
    and reweights by exp(-tau sum_j w_j [V(q_j) - V_ref(q_j)]).
    """
    rng = random.Random(seed)
    tau = beta / P
    L_ring, sigma_p2_P, u_shift = build_harmonic_ring_prec(P, beta, omega_ref)
    w_end = [0.5] + [1.0] * (P - 1) + [0.5]

    def dV_pot(q):
        dq = q - q_ref
        return V_func(q) - 0.5 * omega_ref * omega_ref * dq * dq

    t0 = time.perf_counter()

    # Closed paths (r = 0) for <p^2> and denominator of g(r)
    p2_obs = []
    lw0 = []
    for _ in range(n_samples):
        z = [rng.gauss(0.0, 1.0) for _ in range(P)]
        y = solve_lt(L_ring, z)
        q = [q_ref + yj for yj in y]
        qbar = sum(q) / P
        vir = 0.0
        dS = 0.0
        for j in range(P):
            vir += (q[j] - qbar) * dV_func(q[j])
            dS += dV_pot(q[j])
        p2_obs.append(1.0 / beta + vir / P)
        lw0.append(-tau * dS)

    p2_mean, p2_se, p2_ess = stats_reweighted(p2_obs, lw0)
    time_p2 = time.perf_counter() - t0

    # Open paths at each r for g(r) = g_ref(r) * <w_r> / <w_0>
    # Reuse the same number of samples n_samples for fair per-r comparison (fresh draws per r)
    g_stats = {}
    for r in r_grid:
        g_ref_r = math.exp(-0.5 * sigma_p2_P * r * r)
        lwr = []
        for _ in range(n_samples):
            z = [rng.gauss(0.0, 1.0) for _ in range(P)]
            y = solve_lt(L_ring, z)
            # Conditional harmonic open path: z_vec = y + r * u_shift
            # q_0 = q_ref + x - r/2, q_j = q_ref + y_j + r*u_shift[j], q_P = q_ref + x + r/2
            x_mid = y[0] + r * u_shift[0]
            q0 = q_ref + x_mid - 0.5 * r
            qP = q_ref + x_mid + 0.5 * r
            dS = 0.5 * (dV_pot(q0) + dV_pot(qP))
            for j in range(1, P):
                qj = q_ref + y[j] + r * u_shift[j]
                dS += dV_pot(qj)
            lwr.append(-tau * dS)
        gm, gse, gess = stats_ratio_of_means(lwr, lw0, prefactor=g_ref_r)
        g_stats[r] = (gm, gse, 1.0, gess)

    elapsed = time.perf_counter() - t0
    return {
        "p2": (p2_mean, p2_se, 1.0, p2_ess),
        "g": g_stats,
        "time": elapsed,
        "time_p2": time_p2,
    }


# =============================================================================
# 6. Experiment 2: 2D Coupled Polaron (System + Bath) & Multi-Bath Scaling
# =============================================================================

def run_2d_polaron_pimc(V_sys, dV_sys, omega_b, c_coup, beta, P, n_samples, n_burn,
                        r_grid, seed, mode="bare", static_Q_shift=0.0,
                        step_q=0.45, step_Q=0.45):
    """
    2D Coupled System (q) + Bath (Q) Open-PIMC:
      V(q, Q) = V_sys(q) + (1/2) omega_b^2 (Q - (c/omega_b^2) q)^2
    Modes:
      - 'bare'     : (A) Standard bare-coordinate PIMC (uncoupled staging + centroid on q and Q)
      - 'static'   : (B) Trivial static phonon shift Q = Q' + static_Q_shift (literal D2-DMC static shift)
      - 'centroid' : (C2) Centroid-displaced bath coordinates Q_j = Q_tilde_j + (c/omega_b^2) q_bar
                          (unit-Jacobian adiabatic/Lang-Firsov-like coordinate decoupling, zero reweighting!)
    """
    rng = random.Random(seed)
    tau = beta / P
    L_bridge = build_free_bridge_cholesky(P, beta)
    s_lin = [j / P - 0.5 for j in range(P + 1)]
    w_end = [0.5] + [1.0] * (P - 1) + [0.5]
    lam = c_coup / (omega_b * omega_b)

    def eval_total_V(q_arr, Q_arr):
        s = 0.0
        for j in range(P):
            qj = q_arr[j]
            Qj = Q_arr[j]
            if mode == "static":
                Q_phys = Qj + static_Q_shift
            elif mode == "centroid":
                qbar = sum(q_arr) / P
                Q_phys = Qj + lam * qbar
            else:
                Q_phys = Qj
            diff = Q_phys - lam * qj
            s += V_sys(qj) + 0.5 * omega_b * omega_b * diff * diff
        return s

    # Slightly optimized potential evaluation for centroid mode
    def eval_V_fast(q_arr, Q_arr):
        s = 0.0
        if mode == "centroid":
            qbar = sum(q_arr) / P
            shift = lam * qbar
            for j in range(P):
                qj = q_arr[j]
                diff = Q_arr[j] + shift - lam * qj
                s += V_sys(qj) + 0.5 * omega_b * omega_b * diff * diff
        elif mode == "static":
            for j in range(P):
                qj = q_arr[j]
                diff = Q_arr[j] + static_Q_shift - lam * qj
                s += V_sys(qj) + 0.5 * omega_b * omega_b * diff * diff
        else:
            for j in range(P):
                qj = q_arr[j]
                diff = Q_arr[j] - lam * qj
                s += V_sys(qj) + 0.5 * omega_b * omega_b * diff * diff
        return s

    # Initialize near equilibrium
    q = [2.0] * P
    if mode == "static":
        Q = [lam * 2.0 - static_Q_shift] * P
    elif mode == "centroid":
        Q = [0.0] * P
    else:
        Q = [lam * 2.0] * P

    v_sum = eval_V_fast(q, Q)
    t0 = time.perf_counter()

    p2_trace = []
    q_trace = []
    gr_traces = {r: [] for r in r_grid}

    for step in range(n_burn + n_samples):
        # 1. System centroid shift
        dq = rng.uniform(-step_q, step_q)
        q_new = [x + dq for x in q]
        v_new = eval_V_fast(q_new, Q)
        dS = tau * (v_new - v_sum)
        if dS <= 0.0 or rng.random() < math.exp(-dS):
            q = q_new
            v_sum = v_new

        # 2. Bath centroid shift
        dQ = rng.uniform(-step_Q, step_Q)
        Q_new = [x + dQ for x in Q]
        v_new = eval_V_fast(q, Q_new)
        dS = tau * (v_new - v_sum)
        if dS <= 0.0 or rng.random() < math.exp(-dS):
            Q = Q_new
            v_sum = v_new

        # 3. System free-particle staging redraw
        k0 = rng.randrange(P)
        anchor = q[k0]
        u = solve_lt(L_bridge, [rng.gauss(0.0, 1.0) for _ in range(P - 1)])
        q_prop = q[:]
        for m in range(1, P):
            q_prop[(k0 + m) % P] = anchor + u[m - 1]
        v_new = eval_V_fast(q_prop, Q)
        dS = tau * (v_new - v_sum)
        if dS <= 0.0 or rng.random() < math.exp(-dS):
            q = q_prop
            v_sum = v_new

        # 4. Bath free-particle staging redraw
        k0 = rng.randrange(P)
        anchor = Q[k0]
        u = solve_lt(L_bridge, [rng.gauss(0.0, 1.0) for _ in range(P - 1)])
        Q_prop = Q[:]
        for m in range(1, P):
            Q_prop[(k0 + m) % P] = anchor + u[m - 1]
        v_new = eval_V_fast(q, Q_prop)
        dS = tau * (v_new - v_sum)
        if dS <= 0.0 or rng.random() < math.exp(-dS):
            Q = Q_prop
            v_sum = v_new

        if step >= n_burn:
            qbar = sum(q) / P
            q_trace.append(qbar)
            # Reconstruct physical Q_phys for exact estimators
            if mode == "centroid":
                shift = lam * qbar
                Q_phys = [Qj + shift for Qj in Q]
            elif mode == "static":
                Q_phys = [Qj + static_Q_shift for Qj in Q]
            else:
                Q_phys = Q

            # Exact centroid-virial estimator for system <p^2>:
            # dV/dq_j = V_sys'(q_j) - c (Q_phys_j - lam q_j)
            vir = 0.0
            for j in range(P):
                dV_dq = dV_sys(q[j]) - c_coup * (Q_phys[j] - lam * q[j])
                vir += (q[j] - qbar) * dV_dq
            p2_trace.append(1.0 / beta + vir / P)

            # Exact LMCP estimator for reduced g(r) (bath path stays closed!)
            for r in r_grid:
                dS_r = 0.0
                for j in range(P + 1):
                    idx = j % P
                    qj_old = q[idx]
                    qj_new = qj_old + s_lin[j] * r
                    Qp = Q_phys[idx]
                    v_old = V_sys(qj_old) + 0.5 * omega_b * omega_b * (Qp - lam * qj_old) ** 2
                    v_new_j = V_sys(qj_new) + 0.5 * omega_b * omega_b * (Qp - lam * qj_new) ** 2
                    dS_r += w_end[j] * (v_new_j - v_old)
                gr_traces[r].append(math.exp(-0.5 * r * r / beta - tau * dS_r))

    elapsed = time.perf_counter() - t0
    p2_stats = stats_mcmc(p2_trace)
    q_stats = stats_mcmc(q_trace)
    g_stats = {r: stats_mcmc(gr_traces[r]) for r in r_grid}
    return {
        "p2": p2_stats,
        "q": q_stats,
        "g": g_stats,
        "time": elapsed,
    }


def run_2d_polaron_reweighted_harmonic(V_sys, dV_sys, omega_s_ref, q_ref, omega_b, c_coup,
                                       beta, P, n_samples, r_grid, seed):
    """
    Candidate (C1) on the 2D Coupled Polaron Model:
    Exact i.i.d. sampling from the coupled displaced 2D harmonic reference:
      V_ref(q, Q) = (1/2) omega_s_ref^2 (q - q_ref)^2 + (1/2) omega_b^2 (Q - (c/omega_b^2) q)^2
    and reweighting by Delta V = V_sys(q) - (1/2) omega_s_ref^2 (q - q_ref)^2.
    """
    rng = random.Random(seed)
    tau = beta / P
    lam = c_coup / (omega_b * omega_b)

    # Build exact 2P x 2P closed-ring precision matrix for y = (q - q_ref, Q - lam*q_ref)
    # Note: Q - lam*q = (Q - lam*q_ref) - lam*(q - q_ref) = y_Q - lam*y_q
    dim = 2 * P
    M2 = [[0.0] * dim for _ in range(dim)]
    k_ct = c_coup * c_coup / (omega_b * omega_b)
    for j in range(P):
        # System kinetic + potential
        M2[j][j] += 2.0 / tau + tau * (omega_s_ref * omega_s_ref + k_ct)
        M2[j][(j + 1) % P] -= 1.0 / tau
        M2[j][(j - 1) % P] -= 1.0 / tau
        # Bath kinetic + potential
        jb = P + j
        M2[jb][jb] += 2.0 / tau + tau * omega_b * omega_b
        M2[jb][P + (j + 1) % P] -= 1.0 / tau
        M2[jb][P + (j - 1) % P] -= 1.0 / tau
        # Bilinear coupling -tau c y_q y_Q
        M2[j][jb] -= tau * c_coup
        M2[jb][j] -= tau * c_coup

    L2 = cholesky_decomp(M2)

    # Open-path linear shift for system coordinate q (bath remains closed!):
    # Same b vector on q_1 and q_{P-1}, plus endpoint counterterm on q_0, q_P!
    # Check endpoint bath term at j=0, P: Q_0 couples to (1/2)(q_0 + q_P) = x_mid!
    # Wait: (1/2)[(Q_0 - lam(x - r/2))^2 + (Q_0 - lam(x + r/2))^2] = (Q_0 - lam x)^2 + (1/4) lam^2 r^2!
    # Exact! Cross term in r cancels identically, adding (tau/4) omega_b^2 lam^2 r^2 = (tau/4) k_ct r^2 to c0!
    b2 = [0.0] * dim
    b2[1] += 0.5 / tau
    b2[P - 1] -= 0.5 / tau
    Minv_b2 = cholesky_solve(L2, b2)
    c0_2 = 0.5 / tau + 0.25 * tau * (omega_s_ref * omega_s_ref + k_ct)
    sigma_p2_P = c0_2 - sum(b2[i] * Minv_b2[i] for i in range(dim))
    u_shift2 = [-v for v in Minv_b2]

    def dV_sys_pot(q):
        dq = q - q_ref
        return V_sys(q) - 0.5 * omega_s_ref * omega_s_ref * dq * dq

    t0 = time.perf_counter()
    p2_obs = []
    q_obs = []
    lw0 = []
    for _ in range(n_samples):
        z = [rng.gauss(0.0, 1.0) for _ in range(dim)]
        y = solve_lt(L2, z)
        q = [q_ref + y[j] for j in range(P)]
        Qp = [lam * q_ref + y[P + j] for j in range(P)]
        qbar = sum(q) / P
        vir = 0.0
        dS = 0.0
        for j in range(P):
            dV_dq = dV_sys(q[j]) - c_coup * (Qp[j] - lam * q[j])
            vir += (q[j] - qbar) * dV_dq
            dS += dV_sys_pot(q[j])
        p2_obs.append(1.0 / beta + vir / P)
        q_obs.append(qbar)
        lw0.append(-tau * dS)

    p2_mean, p2_se, p2_ess = stats_reweighted(p2_obs, lw0)
    q_mean, q_se, _ = stats_reweighted(q_obs, lw0)
    time_p2 = time.perf_counter() - t0

    g_stats = {}
    for r in r_grid:
        g_ref_r = math.exp(-0.5 * sigma_p2_P * r * r)
        lwr = []
        for _ in range(n_samples):
            z = [rng.gauss(0.0, 1.0) for _ in range(dim)]
            y = solve_lt(L2, z)
            x_mid = y[0] + r * u_shift2[0]
            q0 = q_ref + x_mid - 0.5 * r
            qP = q_ref + x_mid + 0.5 * r
            dS = 0.5 * (dV_sys_pot(q0) + dV_sys_pot(qP))
            for j in range(1, P):
                qj = q_ref + y[j] + r * u_shift2[j]
                dS += dV_sys_pot(qj)
            lwr.append(-tau * dS)
        gm, gse, gess = stats_ratio_of_means(lwr, lw0, prefactor=g_ref_r)
        g_stats[r] = (gm, gse, 1.0, gess)

    elapsed = time.perf_counter() - t0
    return {
        "p2": (p2_mean, p2_se, 1.0, p2_ess),
        "q": (q_mean, q_se, 1.0, p2_ess),
        "g": g_stats,
        "time": elapsed,
        "time_p2": time_p2,
    }


def run_condensed_phase_scaling(nb_list, beta=4.0, P=16, omega_b=1.5, gam_b=0.35, lam_b=0.50,
                                n_samples=4000, seed=777):
    """
    Experiment 2B: Global Product-Reweighting Scaling for N_b Uncoupled Anharmonic Modes
    (Ceriotti et al., Proc. R. Soc. A 2012).
    N_b independent moderately anharmonic modes:
      V_bath(Q_a) = (1/2) omega_b^2 Q_a^2 + gam_b Q_a^3 + lam_b Q_a^4
    Reweighted globally from the optimal displaced harmonic reference U(Q) = (1/2) w_ref^2 (Q - q_ref)^2.
    Also computes the exact large-N transfer-matrix per-mode asymptotic factor:
      rho_exact = Z_P(V)^2 / (Z_P(U) * Z_P(2V - U)).
    """
    rng = random.Random(seed)
    tau = beta / P
    V_1m = lambda q: 0.5 * omega_b * omega_b * q * q + gam_b * q ** 3 + lam_b * q ** 4
    ex_1m = exact_1d_diag(V_1m, beta, q_center=0.0, L=10.0, N=80)
    q_ref = ex_1m["mean_q"]
    w_ref = omega_b
    for _ in range(30):
        q2_ref = (0.5 / w_ref) / math.tanh(0.5 * beta * w_ref)
        w_ref = math.sqrt(omega_b * omega_b + 6.0 * gam_b * q_ref + 12.0 * lam_b * (q_ref * q_ref + q2_ref))
    L_ring, _, _ = build_harmonic_ring_prec(P, beta, w_ref)

    # Exact transfer-matrix asymptotic per-mode ESS factor Z_P(V)^2 / (Z_P(U) * Z_P(2V - U))
    U_1m = lambda q: 0.5 * w_ref * w_ref * (q - q_ref) ** 2
    V2mU = lambda q: 2.0 * V_1m(q) - U_1m(q)
    lnZ_V = trotter_1d_transfer_Z(V_1m, beta, P, q_center=0.0, L=10.0, N_grid=80)
    lnZ_U = trotter_1d_transfer_Z(U_1m, beta, P, q_center=0.0, L=10.0, N_grid=80)
    lnZ_2VU = trotter_1d_transfer_Z(V2mU, beta, P, q_center=0.0, L=10.0, N_grid=80)
    rho_exact = math.exp(2.0 * lnZ_V - lnZ_U - lnZ_2VU)

    def mode_dS():
        z = [rng.gauss(0.0, 1.0) for _ in range(P)]
        y = solve_lt(L_ring, z)
        s = 0.0
        for yj in y:
            qj = q_ref + yj
            s += V_1m(qj) - 0.5 * w_ref * w_ref * yj * yj
        return -tau * s

    results = []
    for nb in nb_list:
        lws = []
        for _ in range(n_samples):
            tot = 0.0
            for _a in range(nb):
                tot += mode_dS()
            lws.append(tot)
        mlw = max(lws)
        ws = [math.exp(lw - mlw) for lw in lws]
        sw = sum(ws)
        sw2 = sum(w * w for w in ws)
        ess = (sw * sw) / sw2
        mean_lw = sum(lws) / n_samples
        var_lw = sum((lw - mean_lw) ** 2 for lw in lws) / n_samples
        results.append((nb, q_ref, w_ref, var_lw, ess, 100.0 * ess / n_samples, 100.0 * (rho_exact ** nb)))
    return results, rho_exact


# =============================================================================
# 7. Main Verification Suite
# =============================================================================

def run_unit_tests():
    print("=" * 92)
    print("UNIT TESTS: Exact Diagonalization & Finite-P Harmonic Estimator Separation (p2_CV vs -g''(0))")
    print("=" * 92)
    # Test 1: 1D Shifted Harmonic Oscillator
    omega = 1.5
    q_star = 2.0
    beta = 4.0
    r_test = [0.25, 0.5, 1.0, 1.5]
    V_ho = lambda q: 0.5 * omega * omega * (q - q_star) ** 2
    diag = exact_1d_diag(V_ho, beta, q_center=q_star, L=12.0, N=96, r_grid=r_test)
    p2_exact = 0.5 * omega / math.tanh(0.5 * beta * omega)
    err_p2 = abs(diag["p2"] - p2_exact)
    err_g = max(abs(diag["g"][r] - math.exp(-0.5 * p2_exact * r * r)) for r in r_test)
    err_q = abs(diag["mean_q"] - q_star)
    print(f"[Test 1] 1D HO exact diag: |err <p^2>| = {err_p2:.2e}, |err g(r)| = {err_g:.2e}, |err <q>| = {err_q:.2e}")
    assert err_p2 < 1e-10 and err_g < 1e-10 and err_q < 1e-10

    # Test 2: Explicit separation of finite-P closed centroid-virial p^2_CV vs open curvature -g_P''(0)
    # Closed-ring identity: p^2_CV = (omega^2 / P) * Tr(M^{-1}) = omega * coth(P * asinh(a)) / (2 * sqrt(1 + a^2))
    # Open-path identity:   -g_P''(0) = c0 - b^T M^{-1} b = (1 + a^2) * p^2_CV,  a = beta * omega / (2 P)
    errs_cv = []
    errs_open = []
    print("[Test 2] Analytical finite-P harmonic estimator separation (exact continuum <p^2> = %.6f):" % p2_exact)
    for P_t in (8, 16, 32, 64):
        L_ring, sp2_open, _ = build_harmonic_ring_prec(P_t, beta, omega)
        # Direct matrix trace Tr(M^{-1})
        tr_Minv = 0.0
        for j in range(P_t):
            ej = [0.0] * P_t
            ej[j] = 1.0
            tr_Minv += cholesky_solve(L_ring, ej)[j]
        p2_cv_mat = (omega * omega / P_t) * tr_Minv
        p2_cv_ana, neg_gpp0_ana = harmonic_p2_estimators_exact(P_t, beta, omega)
        assert abs(p2_cv_mat - p2_cv_ana) < 1e-12
        assert abs(sp2_open - neg_gpp0_ana) < 1e-12
        if P_t == 16:
            assert abs(p2_cv_ana - 0.740947) < 1e-6
            assert abs(neg_gpp0_ana - 0.766996) < 1e-6
        errs_cv.append((P_t, p2_cv_ana, abs(p2_cv_ana - p2_exact)))
        errs_open.append((P_t, sp2_open, abs(sp2_open - p2_exact)))
        print(f"         P={P_t:2d}: p2_CV = {p2_cv_ana:.6f} (err {p2_cv_ana - p2_exact:+.6f}) | "
              f"-g_P''(0) = {sp2_open:.6f} (err {sp2_open - p2_exact:+.6f}) | ratio = {sp2_open / p2_cv_ana:.6f}")
    assert errs_cv[-1][2] < 1e-3 and 3.95 < errs_cv[2][2] / errs_cv[3][2] < 4.05
    assert errs_open[-1][2] < 1e-3 and 3.95 < errs_open[2][2] / errs_open[3][2] < 4.05

    # Test 3: Exact 2D Coupled Harmonic Polaron vs 2-Normal-Mode Analytic Formula
    w_s = 1.4
    w_b = 1.2
    c = 2.0
    V_sys_ho = lambda q: 0.5 * w_s * w_s * (q - q_star) ** 2
    diag2 = exact_2d_polaron_diag(V_sys_ho, w_b, c, beta, q_center=q_star, Lq=10.0,
                                  Nq_grid=80, n_sys_basis=14, n_bath_basis=14, r_grid=r_test)
    H2 = [[w_s * w_s + c * c / (w_b * w_b), -c], [-c, w_b * w_b]]
    nm_evals, nm_vecs = symmetric_eigh(H2)
    p2_2d_exact = 0.0
    for k in range(2):
        wk = math.sqrt(nm_evals[k])
        p2_2d_exact += (nm_vecs[0][k] ** 2) * (0.5 * wk / math.tanh(0.5 * beta * wk))
    err_2d_p2 = abs(diag2["p2"] - p2_2d_exact)
    err_2d_g = max(abs(diag2["g"][r] - math.exp(-0.5 * p2_2d_exact * r * r)) for r in r_test)
    print(f"[Test 3] 2D Coupled HO exact diag: |err <p^2>| = {err_2d_p2:.2e}, |err g(r)| = {err_2d_g:.2e}")
    assert err_2d_p2 < 1e-6 and err_2d_g < 1e-6
    print("ALL UNIT TESTS PASSED.\n")


def main():
    t_global = time.perf_counter()
    run_unit_tests()

    beta = 4.0
    P = 16
    r_grid = [0.25, 0.50, 1.00, 1.50, 2.00]
    n_samples = 20000
    n_burn = 4000

    # =========================================================================
    # EXPERIMENT 1A: Displaced Asymmetric Anharmonic Oscillator (Regime I)
    # =========================================================================
    print("=" * 92)
    print("EXPERIMENT 1A: 1D Displaced Asymmetric Anharmonic Oscillator (Regime I)")
    print("  V(q) = 0.5*1.5^2*(q-2)^2 + 0.25*(q-2)^3 + 0.20*(q-2)^4,  beta=4.0, P=16")
    print("=" * 92)
    q_star = 2.0
    w0 = 1.5
    gam = 0.25
    lam4 = 0.20
    V_reg1 = lambda q: 0.5 * w0 * w0 * (q - q_star) ** 2 + gam * (q - q_star) ** 3 + lam4 * (q - q_star) ** 4
    dV_reg1 = lambda q: w0 * w0 * (q - q_star) + 3.0 * gam * (q - q_star) ** 2 + 4.0 * lam4 * (q - q_star) ** 3

    exact_1a = exact_1d_diag(V_reg1, beta, q_center=q_star, L=12.0, N=96, r_grid=r_grid)
    tm_1a_16 = trotter_1d_virial_p2(V_reg1, beta, 16, q_center=q_star, L=10.0, N_grid=80)
    tm_1a_32 = trotter_1d_virial_p2(V_reg1, beta, 32, q_center=q_star, L=10.0, N_grid=80)
    tm_1a_64 = trotter_1d_virial_p2(V_reg1, beta, 64, q_center=q_star, L=10.0, N_grid=80)
    print(f"Exact Diag Ground Truth: <q> = {exact_1a['mean_q']:.5f}, <p^2> = {exact_1a['p2']:.5f}")
    print(f"Exact Trotter Transfer-Matrix p^2_CV: P=16: {tm_1a_16:.6f} (err {tm_1a_16-exact_1a['p2']:+.6f}), "
          f"P=32: {tm_1a_32:.6f} (err {tm_1a_32-exact_1a['p2']:+.6f}), "
          f"P=64: {tm_1a_64:.6f} (err {tm_1a_64-exact_1a['p2']:+.6f})")
    print(f"  O(P^-2) bias ratios: |err16/err32| = {abs((tm_1a_16-exact_1a['p2'])/(tm_1a_32-exact_1a['p2'])):.3f}, "
          f"|err32/err64| = {abs((tm_1a_32-exact_1a['p2'])/(tm_1a_64-exact_1a['p2'])):.3f}")
    print("  g_exact(r): " + ", ".join(f"g({r:.2f})={exact_1a['g'][r]:.5f}" for r in r_grid))

    q_ref_opt = exact_1a["mean_q"]
    w_ref_opt = 1.78
    for _ in range(15):
        var_q = (0.5 / w_ref_opt) / math.tanh(0.5 * beta * w_ref_opt)
        dq0 = q_ref_opt - q_star
        w_ref_opt = math.sqrt(w0 * w0 + 6.0 * gam * dq0 + 12.0 * lam4 * (dq0 * dq0 + var_q))
    print(f"Displaced Harmonic Reference (FK-like): q_ref = {q_ref_opt:.4f}, omega_ref = {w_ref_opt:.4f}\n")

    res_1a_A = run_1d_pimc_mcmc(V_reg1, dV_reg1, beta, P, n_samples, n_burn, r_grid,
                                seed=101, coord_shift=0.0, step_centroid=0.65)
    res_1a_B = run_1d_pimc_mcmc(V_reg1, dV_reg1, beta, P, n_samples, n_burn, r_grid,
                                seed=202, coord_shift=q_star, step_centroid=0.65)
    res_1a_open_A = run_1d_open_chain_mcmc(V_reg1, beta, P, n_samples, n_burn, r_grid,
                                           seed=105, coord_shift=0.0)
    res_1a_open_B = run_1d_open_chain_mcmc(V_reg1, beta, P, n_samples, n_burn, r_grid,
                                           seed=205, coord_shift=q_star)
    res_1a_Cbare = run_1d_reweighted_harmonic(V_reg1, dV_reg1, beta, P, n_samples, r_grid,
                                              seed=303, q_ref=0.0, omega_ref=w_ref_opt)
    res_1a_Cdisp = run_1d_reweighted_harmonic(V_reg1, dV_reg1, beta, P, n_samples, r_grid,
                                              seed=404, q_ref=q_ref_opt, omega_ref=w_ref_opt)
    res_1a_P32 = run_1d_reweighted_harmonic(V_reg1, dV_reg1, beta, 32, 20000, [],
                                            seed=405, q_ref=q_ref_opt, omega_ref=w_ref_opt)
    res_1a_P64 = run_1d_reweighted_harmonic(V_reg1, dV_reg1, beta, 64, 10000, [],
                                            seed=406, q_ref=q_ref_opt, omega_ref=w_ref_opt)

    print(f"{'Method':<26} | {'p2_CV +/- SE':<18} | {'vs Exakt':>8} | {'ESS_type':>10} | {'ESS':>7} | {'T_tot(s)':>8} | {'T*SE^2(p2)':>10}")
    print("-" * 104)
    for label, res, etype in [
        ("(A) Baseline Open-PIMC", res_1a_A, "MCMC"),
        ("(B) Trivial Shift (q*=2)", res_1a_B, "MCMC"),
        ("(C1-bare) Unshifted q0=0", res_1a_Cbare, "Kish"),
        ("(C1-disp) Displaced Ref", res_1a_Cdisp, "Kish"),
        ("(C1-disp, P=32 check)", res_1a_P32, "Kish"),
        ("(C1-disp, P=64 check)", res_1a_P64, "Kish"),
    ]:
        m, se, tau_i, ess = res["p2"]
        bias = m - exact_1a["p2"]
        t_eff = res.get("time_p2", res["time"])
        cost_var = t_eff * se * se
        print(f"{label:<26} | {m:.5f} +/- {se:.5f} | {bias:+.5f} | {etype:>10} | {ess:7.1f} | {res['time']:8.2f} | {cost_var:10.2e}")

    print("\n  g(r) comparison (Regime I) [value +/- SE, T_tot*SE^2, descriptive ESS]:")
    for r in r_grid:
        gex = exact_1a["g"][r]
        gA = res_1a_A["g"][r]
        gB = res_1a_B["g"][r]
        goA = res_1a_open_A["g"][r]
        gCb = res_1a_Cbare["g"][r]
        gCd = res_1a_Cdisp["g"][r]
        cvA = res_1a_A["time"] * gA[1] * gA[1]
        cvCd = res_1a_Cdisp["time"] * gCd[1] * gCd[1]
        print(f"  r={r:.2f} | Exact={gex:.5f} | (A)={gA[0]:.5f}+/-{gA[1]:.5f} (T*SE2={cvA:.1e}, MCMC={gA[3]:.0f}) "
              f"| (B)={gB[0]:.5f}+/-{gB[1]:.5f} "
              f"| (C1-disp)={gCd[0]:.5f}+/-{gCd[1]:.5f} (T*SE2={cvCd:.1e}, Kish_num={gCd[3]:.0f}) "
              f"| (C1-bare Kish={gCb[3]:.1f})")

    # =========================================================================
    # EXPERIMENT 1B: Strong Anharmonicity — Asymmetric Double Well (Breakdown!)
    # =========================================================================
    print("\n" + "=" * 92)
    print("EXPERIMENT 1B: Breakdown Regime 1 — Asymmetric Double Well (Strong Anharmonicity)")
    print("  V_DW(q) = 0.4*(q-2)^4 - 1.6*(q-2)^2 + 0.25*(q-2),  beta=4.0, P=16")
    print("=" * 92)
    V_dw = lambda q: 0.4 * (q - q_star) ** 4 - 1.6 * (q - q_star) ** 2 + 0.25 * (q - q_star)
    dV_dw = lambda q: 1.6 * (q - q_star) ** 3 - 3.2 * (q - q_star) + 0.25

    exact_1b = exact_1d_diag(V_dw, beta, q_center=q_star, L=12.0, N=96, r_grid=r_grid)
    print(f"Exact Diag Ground Truth: <q> = {exact_1b['mean_q']:.5f}, <p^2> = {exact_1b['p2']:.5f}")
    print("  g_exact(r): " + ", ".join(f"g({r:.2f})={exact_1b['g'][r]:.5f}" for r in r_grid))

    res_1b_A = run_1d_pimc_mcmc(V_dw, dV_dw, beta, P, n_samples, n_burn, r_grid,
                                seed=501, coord_shift=0.0, step_centroid=1.40)
    res_1b_B = run_1d_pimc_mcmc(V_dw, dV_dw, beta, P, n_samples, n_burn, r_grid,
                                seed=602, coord_shift=q_star, step_centroid=1.40)
    res_1b_Cwell = run_1d_reweighted_harmonic(V_dw, dV_dw, beta, P, n_samples, r_grid,
                                              seed=703, q_ref=0.586, omega_ref=2.50)
    res_1b_Cmid = run_1d_reweighted_harmonic(V_dw, dV_dw, beta, P, n_samples, r_grid,
                                             seed=804, q_ref=exact_1b["mean_q"], omega_ref=1.10)

    print(f"\n{'Method':<26} | {'p2_CV +/- SE':<18} | {'ESS_type':>8} | {'ESS (%)':>14} | {'T_tot(s)':>8} | {'T*SE^2(p2)':>10}")
    print("-" * 100)
    for label, res, etype in [
        ("(A) Baseline Open-PIMC", res_1b_A, "MCMC"),
        ("(B) Trivial Shift (q*=2)", res_1b_B, "MCMC"),
        ("(C1-well) Left-Well Ref", res_1b_Cwell, "Kish"),
        ("(C1-broad) Broad Mean Ref", res_1b_Cmid, "Kish"),
    ]:
        m, se, tau_i, ess = res["p2"]
        t_eff = res.get("time_p2", res["time"])
        print(f"{label:<26} | {m:.5f} +/- {se:.5f} | {etype:>8} | {ess:6.1f} ({100*ess/n_samples:5.1f}%) | {res['time']:8.2f} | {t_eff*se*se:10.2e}")

    print("\n  g(r) Double-Well Breakdown:")
    for r in [0.50, 1.00, 1.50, 2.00]:
        gex = exact_1b["g"][r]
        gA = res_1b_A["g"][r]
        gB = res_1b_B["g"][r]
        gCw = res_1b_Cwell["g"][r]
        gCm = res_1b_Cmid["g"][r]
        print(f"  r={r:.2f} | Exact={gex:.5f} | (A)={gA[0]:.5f}+/-{gA[1]:.5f} | (B)={gB[0]:.5f}+/-{gB[1]:.5f} "
              f"| (C1-well)={gCw[0]:.5f}+/-{gCw[1]:.5f} (Kish_num={gCw[3]:.1f}) "
              f"| (C1-broad)={gCm[0]:.5f}+/-{gCm[1]:.5f} (Kish_num={gCm[3]:.1f})")

    # Multi-seed dispersion check for C1-well at r=1.50 (proving heavy-tailed instability vs Gaussian block SE)
    ms_vals = []
    ms_ses = []
    for sd in range(703, 715):
        r_ms = run_1d_reweighted_harmonic(V_dw, dV_dw, beta, P, n_samples, [1.50],
                                          seed=sd, q_ref=0.586, omega_ref=2.50)
        ms_vals.append(r_ms["g"][1.50][0])
        ms_ses.append(r_ms["g"][1.50][1])
    ms_mean = sum(ms_vals) / len(ms_vals)
    ms_sd = math.sqrt(sum((v - ms_mean) ** 2 for v in ms_vals) / (len(ms_vals) - 1))
    ms_ses_sorted = sorted(ms_ses)
    med_se = 0.5 * (ms_ses_sorted[5] + ms_ses_sorted[6])
    print(f"\n  [Heavy-tail diagnostic] C1-well g(1.50) across 12 seeds (703..714, N=20000):")
    print(f"    range = [{min(ms_vals):.4f}, {max(ms_vals):.4f}], empirical SD = {ms_sd:.4f} vs median block-SE = {med_se:.4f} "
          f"(ratio = {ms_sd / med_se:.1f}x -> Gaussian block-SE invalid under weight collapse)")

    # =========================================================================
    # EXPERIMENT 1C: Shift-Mismatch & Large-r ESS Collapse Sweep
    # =========================================================================
    print("\n" + "=" * 92)
    print("EXPERIMENT 1C: Shift-Mismatch & Large-r Weight Collapse Sweep (N=10000)")
    print("=" * 92)
    r_sweep = [0.0, 0.5, 1.0, 1.5, 2.0, 2.5]
    for dq_err in (0.0, 0.5, 1.0, 2.0):
        res_sw = run_1d_reweighted_harmonic(V_reg1, dV_reg1, beta, P, 10000, r_sweep,
                                            seed=900 + int(dq_err * 10),
                                            q_ref=q_ref_opt - dq_err, omega_ref=w_ref_opt)
        ess_str = ", ".join(f"r={r:.1f}:{res_sw['g'][r][3]:6.1f} ({100*res_sw['g'][r][3]/10000:5.1f}%)" for r in r_sweep)
        print(f"  RegI shift_err={dq_err:.1f} | p2_CV={res_sw['p2'][0]:.4f}+/-{res_sw['p2'][1]:.4f} (Kish0={res_sw['p2'][3]:6.1f}) | {ess_str}")

    V_stq = lambda q: 0.5 * (1.2 ** 2) * (q - q_star) ** 2 + 0.4 * (q - q_star) ** 3 + 1.0 * (q - q_star) ** 4
    dV_stq = lambda q: (1.2 ** 2) * (q - q_star) + 1.2 * (q - q_star) ** 2 + 4.0 * (q - q_star) ** 3
    ex_stq = exact_1d_diag(V_stq, beta, q_center=q_star, L=10.0, N=80)
    qr_stq = ex_stq["mean_q"]
    wr_stq = 2.0
    for _ in range(20):
        vq = (0.5 / wr_stq) / math.tanh(0.5 * beta * wr_stq)
        dq0 = qr_stq - q_star
        wr_stq = math.sqrt(1.2 ** 2 + 2.4 * dq0 + 12.0 * 1.0 * (dq0 * dq0 + vq))
    res_stq = run_1d_reweighted_harmonic(V_stq, dV_stq, beta, P, 10000, r_sweep,
                                         seed=999, q_ref=qr_stq, omega_ref=wr_stq)
    ess_stq = ", ".join(f"r={r:.1f}:{res_stq['g'][r][3]:6.1f} ({100*res_stq['g'][r][3]/10000:5.1f}%)" for r in r_sweep)
    print(f"  StrongQ(opt shift) | p2_CV={res_stq['p2'][0]:.4f}+/-{res_stq['p2'][1]:.4f} (Kish0={res_stq['p2'][3]:6.1f}) | {ess_stq}")

    # =========================================================================
    # EXPERIMENT 2A: Coupled 2D Polaron Model (Exact 2D Diagonalization Truth)
    # =========================================================================
    print("\n" + "=" * 92)
    print("EXPERIMENT 2A: 2D Coupled Anharmonic System + Polaron Bath (Exact 2D Diag Truth)")
    print("  V(q,Q) = V_reg1(q) + 0.5*omega_b^2*(Q - (c/omega_b^2)*q)^2,  omega_b=1.2, c=3.0")
    print("=" * 92)
    omega_b = 1.2
    c_coup = 3.0
    lam_pol = c_coup / (omega_b * omega_b)
    r_grid_2d = [0.25, 0.50, 1.00, 1.50]

    ex2d_12 = exact_2d_polaron_diag(V_reg1, omega_b, c_coup, beta, q_center=q_star, Lq=10.0,
                                    Nq_grid=80, n_sys_basis=12, n_bath_basis=12, r_grid=r_grid_2d)
    ex2d_14 = exact_2d_polaron_diag(V_reg1, omega_b, c_coup, beta, q_center=q_star, Lq=10.0,
                                    Nq_grid=80, n_sys_basis=14, n_bath_basis=14, r_grid=r_grid_2d)
    conv_p2 = abs(ex2d_14["p2"] - ex2d_12["p2"])
    conv_g = max(abs(ex2d_14["g"][r] - ex2d_12["g"][r]) for r in r_grid_2d)
    print(f"Exact 2D Diag Truth (14x14): <q>={ex2d_14['mean_q']:.5f}, <p^2>={ex2d_14['p2']:.5f} "
          f"(basis conv |14-12|: dp2={conv_p2:.2e}, dg={conv_g:.2e})")
    print("  g_exact(r): " + ", ".join(f"g({r:.2f})={ex2d_14['g'][r]:.5f}" for r in r_grid_2d))

    n_samp_2d = 20000
    n_burn_2d = 4000
    Q_static = lam_pol * ex2d_14["mean_q"]

    res_2d_A = run_2d_polaron_pimc(V_reg1, dV_reg1, omega_b, c_coup, beta, P, n_samp_2d, n_burn_2d,
                                   r_grid_2d, seed=1101, mode="bare", step_q=0.45, step_Q=0.55)
    res_2d_B = run_2d_polaron_pimc(V_reg1, dV_reg1, omega_b, c_coup, beta, P, n_samp_2d, n_burn_2d,
                                   r_grid_2d, seed=1202, mode="static", static_Q_shift=Q_static,
                                   step_q=0.45, step_Q=0.55)
    res_2d_C1 = run_2d_polaron_reweighted_harmonic(V_reg1, dV_reg1, w_ref_opt, ex2d_14["mean_q"],
                                                   omega_b, c_coup, beta, P, n_samp_2d, r_grid_2d,
                                                   seed=1303)
    res_2d_C1_P32 = run_2d_polaron_reweighted_harmonic(V_reg1, dV_reg1, w_ref_opt, ex2d_14["mean_q"],
                                                       omega_b, c_coup, beta, 32, 8000, [1.00],
                                                       seed=1304)
    res_2d_C2 = run_2d_polaron_pimc(V_reg1, dV_reg1, omega_b, c_coup, beta, P, n_samp_2d, n_burn_2d,
                                    r_grid_2d, seed=1404, mode="centroid", step_q=0.70, step_Q=0.55)

    print(f"\n{'Method (2D Polaron, step_q)':<33} | {'p2_CV +/- SE':<18} | {'tau(q)':>6} | {'ESS(q)':>7} | {'ESS(p2)':>7} | {'T(s)':>5} | {'T*SE^2(p2)':>10} | {'T*SE^2(g1)':>10}")
    print("-" * 116)
    for label, res in [
        ("(A) Bare PIMC (step_q=0.45)", res_2d_A),
        ("(B) Static Shift (step_q=0.45)", res_2d_B),
        ("(C1) 2D Harm Rew. (Kish ESS)", res_2d_C1),
        ("(C1, P=32 Trotter check)", res_2d_C1_P32),
        ("(C2) Centroid Bath (step_q=0.70)", res_2d_C2),
    ]:
        pm, pse, ptau, pess = res["p2"]
        qm, qse, qtau, qess = res["q"]
        t_p2 = res.get("time_p2", res["time"])
        cv_p2 = t_p2 * pse * pse
        g1_se = res["g"][1.00][1]
        cv_g1 = res["time"] * g1_se * g1_se
        print(f"{label:<33} | {pm:.5f} +/- {pse:.5f} | {qtau:6.1f} | {qess:7.1f} | {pess:7.1f} | {res['time']:5.2f} | {cv_p2:10.2e} | {cv_g1:10.2e}")

    print("\n  2D Polaron <q> and g(r) comparison:")
    for label, res in [
        ("(A) Bare", res_2d_A),
        ("(B) Static", res_2d_B),
        ("(C1) Rew.", res_2d_C1),
        ("(C2) Cent.", res_2d_C2),
    ]:
        qm, qse, _, _ = res["q"]
        g_s = ", ".join(f"g({r:.2f})={res['g'][r][0]:.4f}+/-{res['g'][r][1]:.4f}" for r in r_grid_2d)
        print(f"  {label:<10} | <q>={qm:.4f}+/-{qse:.4f} | {g_s}")

    # =========================================================================
    # EXPERIMENT 2B: Global Product-Reweighting Scaling (Uncoupled Modes Only)
    # =========================================================================
    print("\n" + "=" * 92)
    print("EXPERIMENT 2B: Global Product-Reweighting Scaling for N_b Uncoupled Anharmonic Modes")
    print("  V_bath = 0.5*1.5^2*Q^2 + 0.35*Q^3 + 0.50*Q^4, beta=4, P=16 (global product weights only)")
    print("=" * 92)
    nb_list = [1, 4, 8, 16, 32, 64, 128]
    scaling, rho_exact = run_condensed_phase_scaling(nb_list, beta=beta, P=P, omega_b=1.5, gam_b=0.35, lam_b=0.50,
                                                     n_samples=4000, seed=777)
    print(f"Exact transfer-matrix per-mode asymptotic factor: rho = Z_P(V)^2 / (Z_P(U)*Z_P(2V-U)) = {rho_exact:.6f}")
    print(f"  Exact large-N limit at N_b = 300: rho^300 = {rho_exact ** 300:.2e}\n")
    print(f"{'N_bath':>6} | {'q_ref':>8} | {'w_ref(FK)':>9} | {'Var(log w)':>10} | {'Kish ESS (N=4000)':>17} | {'Emp ESS/N':>9} | {'Exact rho^Nb':>12}")
    print("-" * 88)
    for nb, qr, wr, vlw, ess, pct, exact_pct in scaling:
        print(f"{nb:6d} | {qr:8.4f} | {wr:9.4f} | {vlw:10.4f} | {ess:17.2f} | {pct:8.2f}% | {exact_pct:11.2f}%")

    print(f"\nTotal runtime: {time.perf_counter() - t_global:.2f} s")


if __name__ == "__main__":
    main()
