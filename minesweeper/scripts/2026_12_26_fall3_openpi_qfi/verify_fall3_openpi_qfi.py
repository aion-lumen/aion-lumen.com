#!/usr/bin/env python3
"""
Deterministic verification probe for Science Minesweeper Case 3:
`frontier-chem-phys-openpi-qfi`

Compares path-integral normal-mode frequency schemes at equal bead count P
(P = 4, 8, 16, 32) against exact quantum diagonalization (Ground Truth) for:
  - Exact thermal Quantum Fisher Information F_Q(beta, q)
  - Frerot-Roscilde Quantum Variance lower bound: 4 * Var_Q(q) = 4 * R_g^2 <= F_Q
  - Wigner-Yanase skew-information lower bound:   4 * I_WY(q) = 4 * (C(0) - C(beta/2)) <= F_Q
  - Full imaginary-time correlator C(tau) L2 error and first Matsubara mode C_tilde_1

Four normal-mode frequency schemes tested at equal bead count P:
  1. Trotter        : standard closed-ring Trotter frequencies (baseline)
  2. V1_OpenEco     : literal open-path Eco frequencies (arXiv:2612.37703) in closed ring (neg. control)
  3. V2a_ClosedEco  : closed-ring Eco frequencies fitting R_g^2 (arXiv:2607.06414)
  4. V2b_JointEco   : parity-split closed-ring Eco frequencies jointly fitting I_WY (odd) & R_g^2 (even)

Models tested:
  - Model 0 (Unit test): 1D Harmonic Oscillator V(q) = 0.5*q^2, beta = 8.0 (exact analytical)
  - Model 1 (Target regime): 1D Anharmonic Quartic Oscillator V(q) = 0.5*q^2 + 0.5*q^4, beta = 8.0
  - Model 2 (Breakage regime 1): 1D Symmetric Double-Well Tunneling Potential V(q) = -2.0*q^2 + 0.5*q^4, beta = 6.0
  - Model 3 (Breakage regime 2): 2-Spin-1/2 Antiferromagnetic Heisenberg Dimer (arXiv:2612.37741 domain)

Pure Python 3.9+ stdlib, 100% deterministic, sandbox-safe.
"""
import math
import random
import time


# =============================================================================
# 1. LINEAR ALGEBRA & EXACT DIAGONALIZATION (PURE PYTHON STDLIB)
# =============================================================================

def solve_linear_system(A, b):
    """Gaussian elimination with partial pivoting for small dense systems."""
    n = len(b)
    M = [row[:] + [b[i]] for i, row in enumerate(A)]
    for col in range(n):
        piv = max(range(col, n), key=lambda r: abs(M[r][col]))
        if abs(M[piv][col]) < 1e-15:
            M[piv][col] = 1e-15
        M[col], M[piv] = M[piv], M[col]
        inv_diag = 1.0 / M[col][col]
        row_c = M[col]
        for j in range(col, n + 1):
            row_c[j] *= inv_diag
        for r in range(col + 1, n):
            factor = M[r][col]
            if factor != 0.0:
                row_r = M[r]
                for j in range(col, n + 1):
                    row_r[j] -= factor * row_c[j]
    x = [0.0] * n
    for i in range(n - 1, -1, -1):
        s = M[i][n]
        row_i = M[i]
        for j in range(i + 1, n):
            s -= row_i[j] * x[j]
        x[i] = s
    return x


def symmetric_eigh(A):
    """
    Exact eigendecomposition of a real symmetric matrix A via Householder
    tridiagonalization (tred2) and implicit QL with Wilkinson shift (tql2).
    """
    n = len(A)
    z = [row[:] for row in A]
    d = [0.0] * n
    e = [0.0] * n

    for i in range(n - 1, 0, -1):
        l = i - 1
        h = 0.0
        scale = 0.0
        if l > 0:
            for k in range(l + 1):
                scale += abs(z[i][k])
            if scale == 0.0:
                e[i] = z[i][l]
            else:
                for k in range(l + 1):
                    z[i][k] /= scale
                    h += z[i][k] * z[i][k]
                f = z[i][l]
                g = -math.sqrt(h) if f >= 0.0 else math.sqrt(h)
                e[i] = scale * g
                h -= f * g
                z[i][l] = f - g
                f = 0.0
                for j in range(l + 1):
                    z[j][i] = z[i][j] / h
                    g = 0.0
                    for k in range(j + 1):
                        g += z[j][k] * z[i][k]
                    for k in range(j + 1, l + 1):
                        g += z[k][j] * z[i][k]
                    e[j] = g / h
                    f += e[j] * z[i][j]
                hh = f / (h + h)
                for j in range(l + 1):
                    f = z[i][j]
                    e[j] = g = e[j] - hh * f
                    for k in range(j + 1):
                        z[j][k] -= f * e[k] + g * z[i][k]
        else:
            e[i] = z[i][l]
        d[i] = h

    d[0] = 0.0
    e[0] = 0.0
    for i in range(n):
        l = i
        if d[i] != 0.0:
            for j in range(l):
                g = 0.0
                for k in range(l):
                    g += z[i][k] * z[k][j]
                for k in range(l):
                    z[k][j] -= g * z[k][i]
        d[i] = z[i][i]
        z[i][i] = 1.0
        for j in range(l):
            z[j][i] = 0.0
            z[i][j] = 0.0

    for i in range(1, n):
        e[i - 1] = e[i]
    e[n - 1] = 0.0

    for l in range(n):
        it = 0
        while True:
            m = l
            while m < n - 1:
                dd = abs(d[m]) + abs(d[m + 1])
                if abs(e[m]) <= 1e-15 * dd:
                    break
                m += 1
            if m == l:
                break
            it += 1
            if it > 60:
                raise RuntimeError("tql2 did not converge")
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
                    f = z[k][i + 1]
                    z[k][i + 1] = s * z[k][i] + c * f
                    z[k][i] = c * z[k][i] - s * f
            else:
                d[l] -= p
                e[l] = g
                e[m] = 0.0

    order = sorted(range(n), key=lambda idx: d[idx])
    evals = [d[idx] for idx in order]
    evecs = [[z[row][idx] for idx in order] for row in range(n)]
    return evals, evecs


def exact_1d_quantum_observables(a2, a4, beta, n_basis=44, omega_b=2.0, p_tau_grid=32):
    """Exact diagonalization of H = p^2/2 + a2*q^2 + a4*q^4 (m = hbar = 1)."""
    n_ext = n_basis + 4
    Q = [[0.0] * n_ext for _ in range(n_ext)]
    inv_sqrt = 1.0 / math.sqrt(2.0 * omega_b)
    for n in range(n_ext - 1):
        val = math.sqrt(n + 1) * inv_sqrt
        Q[n][n + 1] = val
        Q[n + 1][n] = val

    Q2 = [[0.0] * n_ext for _ in range(n_ext)]
    for i in range(n_ext):
        for k in (i - 1, i + 1):
            if 0 <= k < n_ext:
                qik = Q[i][k]
                for j in (k - 1, k + 1):
                    if 0 <= j < n_ext:
                        Q2[i][j] += qik * Q[k][j]

    Q4 = [[0.0] * n_basis for _ in range(n_basis)]
    for i in range(n_basis):
        for k in range(max(0, i - 2), min(n_ext, i + 3)):
            q2ik = Q2[i][k]
            if q2ik != 0.0:
                for j in range(max(0, k - 2), min(n_basis, k + 3)):
                    Q4[i][j] += q2ik * Q2[k][j]

    H = [[0.0] * n_basis for _ in range(n_basis)]
    c2 = a2 - 0.5 * omega_b * omega_b
    for i in range(n_basis):
        H[i][i] = (i + 0.5) * omega_b
        for j in range(n_basis):
            H[i][j] += c2 * Q2[i][j] + a4 * Q4[i][j]

    evals, U = symmetric_eigh(H)

    QU = [[0.0] * n_basis for _ in range(n_basis)]
    for i in range(n_basis):
        if i > 0:
            q_im = Q[i][i - 1]
            row_m = U[i - 1]
            for c in range(n_basis):
                QU[i][c] += q_im * row_m[c]
        if i + 1 < n_basis:
            q_ip = Q[i][i + 1]
            row_p = U[i + 1]
            for c in range(n_basis):
                QU[i][c] += q_ip * row_p[c]

    Q_eig = [[0.0] * n_basis for _ in range(n_basis)]
    for a in range(n_basis):
        for b in range(a, n_basis):
            s = 0.0
            for i in range(n_basis):
                s += U[i][a] * QU[i][b]
            Q_eig[a][b] = s
            Q_eig[b][a] = s

    e0 = evals[0]
    weights = [math.exp(-beta * (e - e0)) for e in evals]
    Z = sum(weights)
    probs = [w / Z for w in weights]

    q2_avg = 0.0
    qbar2_avg = 0.0
    fq = 0.0
    c_half = 0.0
    c_mats1 = 0.0
    c_tau = [0.0] * p_tau_grid

    for n in range(n_basis):
        pn = probs[n]
        for m in range(n_basis):
            pm = probs[m]
            if pn + pm < 1e-18:
                continue
            qnm2 = Q_eig[n][m] * Q_eig[n][m]
            if qnm2 < 1e-24:
                continue
            q2_avg += pn * qnm2
            dE = evals[m] - evals[n]
            if abs(dE) < 1e-11:
                qbar2_avg += pn * qnm2
            else:
                qbar2_avg += ((pn - pm) / (beta * dE)) * qnm2
            fq += 2.0 * ((pn - pm) * (pn - pm) / (pn + pm)) * qnm2
            c_half += math.sqrt(pn * pm) * qnm2

            x = 0.5 * beta * dE
            if abs(x) < 1e-8:
                k1 = (x * x) / (math.pi * math.pi)
            else:
                k1 = (x * math.tanh(x)) / (x * x + math.pi * math.pi)
            c_mats1 += 0.5 * (pn + pm) * k1 * qnm2

            for j in range(p_tau_grid):
                tau = (j / p_tau_grid) * beta
                exponent = -beta * (evals[n] - e0) - tau * dE
                if exponent > -700.0:
                    c_tau[j] += (math.exp(exponent) / Z) * qnm2

    var_q = q2_avg - qbar2_avg
    i_wy = q2_avg - c_half
    return {
        "evals": evals[:8],
        "q2": q2_avg,
        "qbar2": qbar2_avg,
        "Rg2": var_q,
        "VarQ_4": 4.0 * var_q,
        "I_WY": i_wy,
        "WY_4": 4.0 * i_wy,
        "F_Q": fq,
        "C_half": c_half,
        "C_mats1": c_mats1,
        "C_tau": c_tau,
    }


# =============================================================================
# 2. EXACT HARMONIC FORMULAS & ECO FREQUENCY OPTIMIZATION (LEVENBERG-MARQUARDT)
# =============================================================================

def ho_exact_rg2_dimless(u):
    if u < 1e-4:
        u2 = u * u
        return 1.0 / 12.0 - u2 / 720.0 + (u2 * u2) / 30240.0
    return 0.5 / (u * math.tanh(0.5 * u)) - 1.0 / (u * u)


def ho_exact_wy_dimless(u):
    if u < 1e-4:
        u2 = u * u
        return 0.125 - u2 / 384.0 + (u2 * u2) / 15360.0
    return 0.5 * math.tanh(0.25 * u) / u


def ho_exact_even_rg2_dimless(u):
    if u < 1e-4:
        u2 = u * u
        return 1.0 / 48.0 - u2 / 11520.0
    return 0.25 / (u * math.tanh(0.25 * u)) - 1.0 / (u * u)


def ho_exact_open_ee_dimless(u):
    if u < 1e-4:
        u2 = u * u
        return 1.0 - u2 / 12.0 + (u2 * u2) / 120.0
    return 2.0 * math.tanh(0.5 * u) / u


def ho_exact_open_even_dimless(u):
    if u < 1e-4:
        u2 = u * u
        return 1.0 / 24.0 - u2 / 1440.0
    return 0.25 / (u * math.tanh(0.5 * u)) - 0.5 / (u * u)


def fit_lorentzian_sum_lm(u_grid, target_vals, mults, init_nus, factor=1.0, max_iter=150):
    """Levenberg-Marquardt fit of factor * sum_k mults[k]/(u^2 + nu_k^2) to target_vals."""
    m_pts = len(u_grid)
    n_par = len(init_nus)
    theta = [math.log(max(nu, 1e-6)) for nu in init_nus]

    def eval_res_and_jac(th):
        nus = [math.exp(t) for t in th]
        nu2s = [v * v for v in nus]
        res = [0.0] * m_pts
        jac = [[0.0] * n_par for _ in range(m_pts)]
        for i, u in enumerate(u_grid):
            u2 = u * u
            t_val = target_vals[i]
            val = 0.0
            for k in range(n_par):
                denom = u2 + nu2s[k]
                term = factor * mults[k] / denom
                val += term
                jac[i][k] = (-2.0 * nu2s[k] * term / denom) / t_val
            res[i] = (val - t_val) / t_val
        return res, jac

    res, jac = eval_res_and_jac(theta)
    cost = sum(r * r for r in res)
    lam = 1e-3

    for _ in range(max_iter):
        JTJ = [[0.0] * n_par for _ in range(n_par)]
        JTr = [0.0] * n_par
        for i in range(m_pts):
            ji = jac[i]
            ri = res[i]
            for a in range(n_par):
                ja = ji[a]
                JTr[a] += ja * ri
                for b in range(a, n_par):
                    JTJ[a][b] += ja * ji[b]
        for a in range(n_par):
            for b in range(a):
                JTJ[a][b] = JTJ[b][a]

        accepted = False
        for _try in range(14):
            A = [row[:] for row in JTJ]
            for a in range(n_par):
                A[a][a] += lam * (JTJ[a][a] + 1e-6)
            step = solve_linear_system(A, [-v for v in JTr])
            cand = [max(-5.0, min(12.0, theta[a] + step[a])) for a in range(n_par)]
            res_c, jac_c = eval_res_and_jac(cand)
            cost_c = sum(r * r for r in res_c)
            if cost_c < cost:
                theta, res, jac, cost = cand, res_c, jac_c, cost_c
                lam = max(lam * 0.3, 1e-12)
                accepted = True
                break
            lam *= 5.0
        if not accepted or max(abs(v) for v in JTr) < 1e-12:
            break

    nus = [math.exp(t) for t in theta]
    rms_rel = math.sqrt(cost / m_pts)
    return nus, rms_rel


def build_u_grid(u_max=14.0, n_pts=60):
    return [u_max * ((i / (n_pts - 1)) ** 1.3) for i in range(n_pts)]


def get_mode_frequencies(P, beta, scheme, u_max=14.0):
    """
    Return full array Omega[0..P-1] (Omega_0 = 0) and harmonic fit RMS error.
    Note: fundamental Lorentzian upper bound requires u_max <= 2*P for closed rings.
    """
    assert P % 2 == 0 and P >= 4
    half = P // 2
    u_grid = build_u_grid(u_max=u_max, n_pts=60)

    if scheme == "Trotter":
        om = [2.0 * P / beta * math.sin(math.pi * k / P) for k in range(P)]
        return om, 0.0

    if scheme == "V2a_ClosedEco":
        mults = [2.0] * (half - 1) + [1.0]
        init_nus = [2.0 * P * math.sin(math.pi * k / P) for k in range(1, half + 1)]
        target = [ho_exact_rg2_dimless(u) for u in u_grid]
        nus, rms = fit_lorentzian_sum_lm(u_grid, target, mults, init_nus, factor=1.0)
        deg2 = sorted(nus[:-1])
        nyq = nus[-1]
        om = [0.0] * P
        for k in range(1, half):
            om[k] = deg2[k - 1] / beta
            om[P - k] = deg2[k - 1] / beta
        om[half] = nyq / beta
        return om, rms

    if scheme == "V2b_JointEco":
        odd_ks = [k for k in range(1, half + 1) if k % 2 == 1]
        even_ks = [k for k in range(1, half + 1) if k % 2 == 0]
        odd_mults = [1.0 if k == half else 2.0 for k in odd_ks]
        even_mults = [1.0 if k == half else 2.0 for k in even_ks]
        odd_init = [2.0 * P * math.sin(math.pi * k / P) for k in odd_ks]
        even_init = [2.0 * P * math.sin(math.pi * k / P) for k in even_ks]
        odd_target = [ho_exact_wy_dimless(u) for u in u_grid]
        even_target = [ho_exact_even_rg2_dimless(u) for u in u_grid]

        odd_nus, rms_odd = fit_lorentzian_sum_lm(u_grid, odd_target, odd_mults, odd_init, factor=2.0)
        even_nus, rms_even = fit_lorentzian_sum_lm(u_grid, even_target, even_mults, even_init, factor=1.0)

        def assign_sorted(ks, mults, nus, arr):
            m2_vals = sorted(v for v, m in zip(nus, mults) if m == 2.0)
            m1_vals = [v for v, m in zip(nus, mults) if m == 1.0]
            idx2 = 0
            for k, m in zip(ks, mults):
                if m == 2.0:
                    val = m2_vals[idx2] / beta
                    idx2 += 1
                    arr[k] = val
                    arr[P - k] = val
                else:
                    arr[k] = m1_vals[0] / beta

        om = [0.0] * P
        assign_sorted(odd_ks, odd_mults, odd_nus, om)
        assign_sorted(even_ks, even_mults, even_nus, om)
        return om, max(rms_odd, rms_even)

    if scheme == "V1_OpenEco":
        # Open-path Eco frequencies from arXiv:2612.37703 (Neumann BC, P-1 non-degenerate modes)
        odd_ks = [k for k in range(1, P) if k % 2 == 1]
        even_ks = [k for k in range(1, P) if k % 2 == 0]
        odd_init = [2.0 * P * math.sin(math.pi * k / (2.0 * P)) for k in odd_ks]
        even_init = [2.0 * P * math.sin(math.pi * k / (2.0 * P)) for k in even_ks]
        odd_target = [ho_exact_open_ee_dimless(u) for u in u_grid]
        even_target = [ho_exact_open_even_dimless(u) for u in u_grid]

        odd_nus, rms_o = fit_lorentzian_sum_lm(
            u_grid, odd_target, [1.0] * len(odd_ks), odd_init, factor=8.0
        )
        even_nus, rms_e = fit_lorentzian_sum_lm(
            u_grid, even_target, [1.0] * len(even_ks), even_init, factor=1.0
        )
        open_nus = [0.0] * P
        for k, v in zip(odd_ks, sorted(odd_nus)):
            open_nus[k] = v
        for k, v in zip(even_ks, sorted(even_nus)):
            open_nus[k] = v
        om = [0.0] + [open_nus[k] / beta for k in range(1, P)]
        return om, max(rms_o, rms_e)

    raise ValueError(f"Unknown scheme: {scheme}")


def spring_matrix_nonlocality(om_modes):
    """
    Compute first row of real-space circulant spring matrix
      K_{0,d} = (1/P) sum_k Omega_k^2 cos(2pi*k*d/P).
    For local Trotter springs, K_{0,d} = 0 for all 2 <= d <= P-2.
    Returns (max_nonlocal_ratio = max_{2<=d<=P-2} |K_{0,d}| / |K_{0,1}|, K_row[:5]).
    """
    P = len(om_modes)
    half = P // 2
    K_row = []
    for d in range(P):
        s = 0.0
        for k in range(1, half):
            s += (om_modes[k] ** 2 + om_modes[P - k] ** 2) * math.cos(2.0 * math.pi * k * d / P)
        s += ((-1.0) ** d) * (om_modes[half] ** 2)
        K_row.append(s / P)
    if P <= 3 or abs(K_row[1]) < 1e-15:
        return 0.0, K_row
    nonlocal_max = max(abs(K_row[d]) for d in range(2, P - 1))
    return nonlocal_max / abs(K_row[1]), K_row[:min(5, P)]


# =============================================================================
# 3. ANALYTICAL CLOSED-RING HARMONIC EVALUATOR
# =============================================================================

def eval_ho_ring_exact(omega, beta, om_modes):
    P = len(om_modes)
    half = P // 2
    w2 = omega * omega
    var_scaled = [1.0 / (beta * (w2 + ok * ok)) for ok in om_modes]
    q2 = sum(var_scaled)
    qbar2 = var_scaled[0]
    rg2 = q2 - qbar2

    c_tau = []
    for d in range(P):
        s = var_scaled[0]
        for k in range(1, half):
            c = math.cos(2.0 * math.pi * k * d / P)
            s += c * (var_scaled[k] + var_scaled[P - k])
        s += ((-1.0) ** d) * var_scaled[half]
        c_tau.append(s)

    i_wy = c_tau[0] - c_tau[half]
    c_mats1 = 0.5 * (var_scaled[1] + var_scaled[P - 1])
    return {
        "q2": q2,
        "qbar2": qbar2,
        "Rg2": rg2,
        "VarQ_4": 4.0 * rg2,
        "I_WY": i_wy,
        "WY_4": 4.0 * i_wy,
        "C_half": c_tau[half],
        "C_mats1": c_mats1,
        "C_tau": c_tau,
    }


# =============================================================================
# 4. NORMAL-MODE REAL DFT TRANSFORM & EXACT IMPORTANCE SAMPLING / HMC
# =============================================================================

def build_real_dft_matrix(P):
    half = P // 2
    s1 = 1.0 / math.sqrt(P)
    s2 = math.sqrt(2.0 / P)
    C = [[0.0] * P for _ in range(P)]
    for j in range(P):
        C[j][0] = s1
        for k in range(1, half):
            ang = 2.0 * math.pi * k * j / P
            C[j][k] = s2 * math.cos(ang)
            C[j][P - k] = s2 * math.sin(ang)
        C[j][half] = s1 if (j % 2 == 0) else -s1
    return C


def sample_anharmonic_is(a2, a4, beta, om_modes, n_samples=16000, seed=42):
    """Exact i.i.d. Gaussian Importance Sampling for V(q) = a2*q^2 + a4*q^4."""
    rng = random.Random(seed)
    P = len(om_modes)
    half = P // 2
    C = build_real_dft_matrix(P)

    w_ref2 = max(2.0 * a2, 1.0)
    for _ in range(25):
        q2_ref = sum(1.0 / (beta * (w_ref2 + ok * ok)) for ok in om_modes)
        w_ref2 = 2.0 * a2 + 12.0 * a4 * q2_ref
    sigmas = [math.sqrt(P / (beta * (w_ref2 + ok * ok))) for ok in om_modes]

    beta_p = beta / P
    delta_a2 = a2 - 0.5 * w_ref2
    inv_P = 1.0 / P

    cos_kd = [
        [math.cos(2.0 * math.pi * k * d / P) for d in range(P)]
        for k in range(half)
    ]

    log_ws = [0.0] * n_samples
    obs_q2 = [0.0] * n_samples
    obs_rg2 = [0.0] * n_samples
    obs_wy = [0.0] * n_samples
    obs_m1 = [0.0] * n_samples
    obs_ctau = [[0.0] * P for _ in range(n_samples)]

    gauss = rng.gauss
    for s in range(n_samples):
        u = [gauss(0.0, sig) for sig in sigmas]
        q = [0.0] * P
        for j in range(P):
            row = C[j]
            val = 0.0
            for k in range(P):
                val += row[k] * u[k]
            q[j] = val

        dS = 0.0
        for qj in q:
            q2j = qj * qj
            dS += delta_a2 * q2j + a4 * q2j * q2j
        log_ws[s] = -beta_p * dS

        u0_2 = u[0] * u[0]
        uh_2 = u[half] * u[half]
        pair_u2 = [u[k] * u[k] + u[P - k] * u[P - k] for k in range(1, half)]
        u2_sum = u0_2 + uh_2 + sum(pair_u2)

        obs_q2[s] = u2_sum * inv_P
        obs_rg2[s] = (u2_sum - u0_2) * inv_P

        wy_s = uh_2 if (half % 2 == 1) else 0.0
        for idx, p2 in enumerate(pair_u2):
            if (idx + 1) % 2 == 1:
                wy_s += p2
        obs_wy[s] = 2.0 * wy_s * inv_P
        obs_m1[s] = 0.5 * pair_u2[0] * inv_P

        ct_s = obs_ctau[s]
        for d in range(P):
            tot = u0_2 + ((-1.0) ** d) * uh_2
            for idx, p2 in enumerate(pair_u2):
                tot += p2 * cos_kd[idx + 1][d]
            ct_s[d] = tot * inv_P

    max_lw = max(log_ws)
    ws = [math.exp(lw - max_lw) for lw in log_ws]
    w_sum = sum(ws)
    w2_sum = sum(w * w for w in ws)
    ess = (w_sum * w_sum) / w2_sum
    inv_w = 1.0 / w_sum

    def weighted_mean_se(arr):
        mean = sum(ws[s] * arr[s] for s in range(n_samples)) * inv_w
        var_num = sum((ws[s] * (arr[s] - mean)) ** 2 for s in range(n_samples))
        se = math.sqrt(var_num) * inv_w
        return mean, se

    q2_m, q2_se = weighted_mean_se(obs_q2)
    rg2_m, rg2_se = weighted_mean_se(obs_rg2)
    wy_m, wy_se = weighted_mean_se(obs_wy)
    m1_m, m1_se = weighted_mean_se(obs_m1)
    ct_m = [sum(ws[s] * obs_ctau[s][d] for s in range(n_samples)) * inv_w for d in range(P)]

    return {
        "q2": q2_m, "q2_se": q2_se,
        "Rg2": rg2_m, "Rg2_se": rg2_se,
        "VarQ_4": 4.0 * rg2_m, "VarQ_4_se": 4.0 * rg2_se,
        "I_WY": wy_m, "I_WY_se": wy_se,
        "WY_4": 4.0 * wy_m, "WY_4_se": 4.0 * wy_se,
        "C_mats1": m1_m, "C_mats1_se": m1_se,
        "C_tau": ct_m,
        "ess_ratio": ess / n_samples,
    }


def sample_double_well_hmc(a2, a4, beta, om_modes, n_steps=16000, burn_in=2000, seed=137):
    """
    Preconditioned Normal-Mode HMC with exact Metropolis accept/reject +
    global parity flip (q -> -q) + centroid well-hop for double-well potential.
    """
    rng = random.Random(seed)
    P = len(om_modes)
    half = P // 2
    C = build_real_dft_matrix(P)
    CT = [[C[j][k] for j in range(P)] for k in range(P)]
    beta_p = beta / P
    inv_P = 1.0 / P

    w_well2 = max(-4.0 * a2, 4.0)
    masses = [beta_p * (w_well2 + ok * ok) for ok in om_modes]
    inv_m = [1.0 / m for m in masses]
    sqrt_m = [math.sqrt(m) for m in masses]

    cos_kd = [
        [math.cos(2.0 * math.pi * k * d / P) for d in range(P)]
        for k in range(half)
    ]

    def u_to_q(u):
        q = [0.0] * P
        for j in range(P):
            row = C[j]
            s = 0.0
            for k in range(P):
                s += row[k] * u[k]
            q[j] = s
        return q

    def action_and_grad(u):
        q = u_to_q(u)
        act = 0.0
        for k in range(1, P):
            act += 0.5 * beta_p * (om_modes[k] * om_modes[k]) * u[k] * u[k]
        dV_dq = [0.0] * P
        for j in range(P):
            qj = q[j]
            q2j = qj * qj
            act += beta_p * (a2 * q2j + a4 * q2j * q2j)
            dV_dq[j] = beta_p * (2.0 * a2 * qj + 4.0 * a4 * q2j * qj)
        grad = [0.0] * P
        for k in range(P):
            row = CT[k]
            s = beta_p * (om_modes[k] * om_modes[k]) * u[k]
            for j in range(P):
                s += row[j] * dV_dq[j]
            grad[k] = s
        return act, grad

    def action_only(u):
        q = u_to_q(u)
        act = 0.0
        for k in range(1, P):
            act += 0.5 * beta_p * (om_modes[k] * om_modes[k]) * u[k] * u[k]
        for qj in q:
            q2j = qj * qj
            act += beta_p * (a2 * q2j + a4 * q2j * q2j)
        return act

    q_min = math.sqrt(max(-a2 / (2.0 * a4), 0.1))
    u = [0.0] * P
    u[0] = q_min * math.sqrt(P)
    act, grad = action_and_grad(u)

    dt = 0.52
    n_leap = 6
    accepted = 0
    total_hmc = 0

    n_blocks = 20
    block_size = n_steps // n_blocks
    b_q2 = [0.0] * n_blocks
    b_rg2 = [0.0] * n_blocks
    b_wy = [0.0] * n_blocks
    b_m1 = [0.0] * n_blocks
    ct_sum = [0.0] * P

    gauss = rng.gauss
    rand = rng.random

    for step in range(-burn_in, n_steps):
        p = [gauss(0.0, sm) for sm in sqrt_m]
        kin0 = 0.5 * sum(p[k] * p[k] * inv_m[k] for k in range(P))

        u_new = u[:]
        p_new = [p[k] - 0.5 * dt * grad[k] for k in range(P)]
        for lf in range(n_leap):
            for k in range(P):
                u_new[k] += dt * p_new[k] * inv_m[k]
            act_new, grad_new = action_and_grad(u_new)
            if lf < n_leap - 1:
                for k in range(P):
                    p_new[k] -= dt * grad_new[k]
            else:
                for k in range(P):
                    p_new[k] -= 0.5 * dt * grad_new[k]
        kin1 = 0.5 * sum(p_new[k] * p_new[k] * inv_m[k] for k in range(P))
        dH = (act_new + kin1) - (act + kin0)
        total_hmc += 1
        if dH <= 0.0 or rand() < math.exp(-dH):
            u, act, grad = u_new, act_new, grad_new
            accepted += 1

        if step % 3 == 0:
            if rand() < 0.5:
                u = [-x for x in u]
                grad = [-g for g in grad]
            u_try = u[:]
            u_try[0] = -u[0]
            act_try = action_only(u_try)
            if act_try <= act or rand() < math.exp(act - act_try):
                u = u_try
                act, grad = action_and_grad(u)

        if step >= 0:
            blk = step // block_size
            if blk >= n_blocks:
                blk = n_blocks - 1
            u0_2 = u[0] * u[0]
            uh_2 = u[half] * u[half]
            pair_u2 = [u[k] * u[k] + u[P - k] * u[P - k] for k in range(1, half)]
            u2_sum = u0_2 + uh_2 + sum(pair_u2)

            b_q2[blk] += u2_sum * inv_P
            b_rg2[blk] += (u2_sum - u0_2) * inv_P

            wy_s = uh_2 if (half % 2 == 1) else 0.0
            for idx, p2 in enumerate(pair_u2):
                if (idx + 1) % 2 == 1:
                    wy_s += p2
            b_wy[blk] += 2.0 * wy_s * inv_P
            b_m1[blk] += 0.5 * pair_u2[0] * inv_P

            for d in range(P):
                tot = u0_2 + ((-1.0) ** d) * uh_2
                for idx, p2 in enumerate(pair_u2):
                    tot += p2 * cos_kd[idx + 1][d]
                ct_sum[d] += tot * inv_P

    def block_stats(arr):
        means = [x / block_size for x in arr]
        m = sum(means) / n_blocks
        v = sum((x - m) ** 2 for x in means) / (n_blocks * (n_blocks - 1))
        return m, math.sqrt(v)

    q2_m, q2_se = block_stats(b_q2)
    rg2_m, rg2_se = block_stats(b_rg2)
    wy_m, wy_se = block_stats(b_wy)
    m1_m, m1_se = block_stats(b_m1)
    ct_m = [x / n_steps for x in ct_sum]

    return {
        "q2": q2_m, "q2_se": q2_se,
        "Rg2": rg2_m, "Rg2_se": rg2_se,
        "VarQ_4": 4.0 * rg2_m, "VarQ_4_se": 4.0 * rg2_se,
        "I_WY": wy_m, "I_WY_se": wy_se,
        "WY_4": 4.0 * wy_m, "WY_4_se": 4.0 * wy_se,
        "C_mats1": m1_m, "C_mats1_se": m1_se,
        "C_tau": ct_m,
        "acc_rate": accepted / total_hmc,
    }


# =============================================================================
# 5. DISCRETE SPIN-1/2 DIMER CHECK (TARGET DOMAIN OF arXiv:2612.37741v1)
# =============================================================================

def spin_dimer_exact_qfi(J=1.0, beta=4.0):
    Z = 1.0 + 3.0 * math.exp(-beta * J)
    pS = 1.0 / Z
    pT = math.exp(-beta * J) / Z
    o2 = pS + pT
    c_half = 2.0 * math.sqrt(pS * pT)
    i_wy = o2 - c_half
    var_q = o2 - 2.0 * (pS - pT) / (beta * J)
    fq = 4.0 * ((pS - pT) ** 2) / (pS + pT)
    return {
        "F_Q": fq,
        "WY_4": 4.0 * i_wy,
        "VarQ_4": 4.0 * var_q,
        "entanglement_witness_standard": fq > 2.0,
    }


# =============================================================================
# 6. METRICS & MAIN VERIFICATION DRIVER
# =============================================================================

def rel_err_pct(val, ref):
    return 100.0 * (val - ref) / ref


def ctau_l2_rel_pct(c_est, c_ref_full):
    P = len(c_est)
    stride = len(c_ref_full) // P
    assert len(c_ref_full) % P == 0
    num = 0.0
    den = 0.0
    for j in range(P):
        ref_j = c_ref_full[j * stride]
        diff = c_est[j] - ref_j
        num += diff * diff
        den += ref_j * ref_j
    return 100.0 * math.sqrt(num / den)


def run_unit_tests():
    print("=== 1. UNIT TESTS (EXACT ANALYTICAL HO, BASIS CONVERGENCE, SAMPLER CHECKS) ===")
    omega = 1.0
    beta = 8.0
    u = beta * omega

    ho_q2 = 0.5 / (omega * math.tanh(0.5 * u))
    ho_qbar2 = 1.0 / (beta * omega * omega)
    ho_rg2 = ho_q2 - ho_qbar2
    ho_wy = 0.5 * math.tanh(0.25 * u) / omega
    ho_fq = 2.0 * math.tanh(0.5 * u) / omega
    ho_m1_exact = 1.0 / (beta * (omega * omega + (2.0 * math.pi / beta) ** 2))

    ed_ho = exact_1d_quantum_observables(a2=0.5, a4=0.0, beta=beta, n_basis=30, omega_b=1.0, p_tau_grid=32)
    assert abs(ed_ho["q2"] - ho_q2) < 1e-12
    assert abs(ed_ho["Rg2"] - ho_rg2) < 1e-12
    assert abs(ed_ho["I_WY"] - ho_wy) < 1e-12
    assert abs(ed_ho["F_Q"] - ho_fq) < 1e-12
    assert abs(ed_ho["C_mats1"] - ho_m1_exact) < 1e-12

    assert ed_ho["VarQ_4"] <= ed_ho["WY_4"] + 1e-12
    assert ed_ho["WY_4"] <= ed_ho["F_Q"] + 1e-12
    assert ed_ho["F_Q"] <= 2.0 * ed_ho["WY_4"] + 1e-12
    assert 2.0 * ed_ho["WY_4"] <= 3.0 * ed_ho["VarQ_4"] + 1e-12

    # Verify spring-matrix locality: Trotter is strictly tridiagonal (ratio = 0), Eco is non-local!
    om_t16, _ = get_mode_frequencies(16, beta, "Trotter", u_max=14.0)
    om_e16, _ = get_mode_frequencies(16, beta, "V2a_ClosedEco", u_max=14.0)
    om_j16, _ = get_mode_frequencies(16, beta, "V2b_JointEco", u_max=14.0)
    nl_t, _ = spring_matrix_nonlocality(om_t16)
    nl_e, _ = spring_matrix_nonlocality(om_e16)
    nl_j, _ = spring_matrix_nonlocality(om_j16)
    assert nl_t < 1e-12
    assert nl_e > 0.05
    assert nl_j > 0.05

    # Basis convergence checks
    ed_anh_36 = exact_1d_quantum_observables(a2=0.5, a4=0.5, beta=8.0, n_basis=36, omega_b=2.0)
    ed_anh_44 = exact_1d_quantum_observables(a2=0.5, a4=0.5, beta=8.0, n_basis=44, omega_b=2.0)
    assert abs(ed_anh_36["F_Q"] - ed_anh_44["F_Q"]) < 1e-10

    ed_dw_40 = exact_1d_quantum_observables(a2=-2.0, a4=0.5, beta=6.0, n_basis=40, omega_b=2.2)
    ed_dw_50 = exact_1d_quantum_observables(a2=-2.0, a4=0.5, beta=6.0, n_basis=50, omega_b=2.2)
    assert abs(ed_dw_40["F_Q"] - ed_dw_50["F_Q"]) < 1e-10

    # Sampler cross-checks
    om_t8, _ = get_mode_frequencies(8, beta, "Trotter", u_max=14.0)
    ho_ring8 = eval_ho_ring_exact(omega, beta, om_t8)
    is_ho8 = sample_anharmonic_is(a2=0.5, a4=0.0, beta=beta, om_modes=om_t8, n_samples=8000, seed=7)
    assert abs(is_ho8["VarQ_4"] - ho_ring8["VarQ_4"]) < 4.0 * is_ho8["VarQ_4_se"]
    assert abs(is_ho8["WY_4"] - ho_ring8["WY_4"]) < 4.0 * is_ho8["WY_4_se"]

    is_anh8 = sample_anharmonic_is(a2=0.5, a4=0.5, beta=8.0, om_modes=om_t8, n_samples=12000, seed=11)
    hmc_anh8 = sample_double_well_hmc(a2=0.5, a4=0.5, beta=8.0, om_modes=om_t8, n_steps=6000, burn_in=1000, seed=13)
    se_comb = math.hypot(is_anh8["VarQ_4_se"], hmc_anh8["VarQ_4_se"])
    assert abs(is_anh8["VarQ_4"] - hmc_anh8["VarQ_4"]) < 4.0 * se_comb

    print("  [PASS] Exact HO ED matches closed-form formulas (< 1e-12).")
    print("  [PASS] Universal hierarchy 4*Var_Q <= 4*I_WY <= F_Q <= 8*I_WY verified.")
    print(f"  [PASS] Spring non-locality max|K_0d|/|K_01| (d>=2, P=16): Trotter={nl_t:.1e}, V2a={nl_e:.3f}, V2b={nl_j:.3f}.")
    print("  [PASS] Anharmonic (N=36 vs 44) & Double-Well (N=40 vs 50) ED converged (< 1e-10).")
    print("  [PASS] IS matches exact HO ring; HMC matches IS on anharmonic P=8.")
    print()


def main():
    t0 = time.monotonic()
    run_unit_tests()

    schemes = ["Trotter", "V1_OpenEco", "V2a_ClosedEco", "V2b_JointEco"]
    beads_list = [4, 8, 16, 32]
    u_max_fit = 14.0  # Physical cutoff covering Model 0 (beta*w=8) & Model 1 (beta*dE=13.03)

    # -------------------------------------------------------------------------
    # MODEL 0: HARMONIC OSCILLATOR (EXACT ANALYTICAL, beta*omega = 8.0)
    # -------------------------------------------------------------------------
    beta_ho = 8.0
    omega_ho = 1.0
    ed_ho = exact_1d_quantum_observables(a2=0.5, a4=0.0, beta=beta_ho, n_basis=30, omega_b=1.0, p_tau_grid=32)
    print(f"=== 2. MODEL 0: HARMONIC OSCILLATOR (V = 0.5*q^2, beta = 8.0, u_max = {u_max_fit:.1f}, EXACT) ===")
    print(
        f"  Exact Ground Truth: F_Q = {ed_ho['F_Q']:.6f} | "
        f"4*I_WY = {ed_ho['WY_4']:.6f} ({rel_err_pct(ed_ho['WY_4'], ed_ho['F_Q']):+.2f}% vs F_Q) | "
        f"4*Var_Q = {ed_ho['VarQ_4']:.6f} ({rel_err_pct(ed_ho['VarQ_4'], ed_ho['F_Q']):+.2f}% vs F_Q) | "
        f"C_mats1 = {ed_ho['C_mats1']:.6f}"
    )
    print(f"  {'Scheme':<14} {'P':>3} | {'err(4VarQ)%':>11} {'err(4IWY)%':>11} {'err(C_tau)L2%':>13} {'err(Cmats1)%':>12} {'fit_RMS%':>9}")
    print("  " + "-" * 81)
    for P in beads_list:
        for sc in schemes:
            om, rms = get_mode_frequencies(P, beta_ho, sc, u_max=u_max_fit)
            res = eval_ho_ring_exact(omega_ho, beta_ho, om)
            e_vq = rel_err_pct(res["VarQ_4"], ed_ho["VarQ_4"])
            e_wy = rel_err_pct(res["WY_4"], ed_ho["WY_4"])
            e_ct = ctau_l2_rel_pct(res["C_tau"], ed_ho["C_tau"])
            e_m1 = rel_err_pct(res["C_mats1"], ed_ho["C_mats1"])
            print(f"  {sc:<14} {P:>3} | {e_vq:>+10.2f}% {e_wy:>+10.2f}% {e_ct:>12.2f}% {e_m1:>+11.2f}% {100*rms:>8.3f}%")
        print("  " + "-" * 81)
    print()

    # -------------------------------------------------------------------------
    # MODEL 1: ANHARMONIC QUARTIC OSCILLATOR (V = 0.5*q^2 + 0.5*q^4, beta = 8.0)
    # -------------------------------------------------------------------------
    beta_anh = 8.0
    ed_anh = exact_1d_quantum_observables(a2=0.5, a4=0.5, beta=beta_anh, n_basis=44, omega_b=2.0, p_tau_grid=32)
    dE_anh = ed_anh["evals"][1] - ed_anh["evals"][0]
    print(f"=== 3. MODEL 1: ANHARMONIC OSCILLATOR (V = 0.5*q^2 + 0.5*q^4, beta = 8.0, beta*dE = {beta_anh*dE_anh:.2f}, u_max = {u_max_fit:.1f}) ===")
    print(
        f"  Exact Ground Truth: F_Q = {ed_anh['F_Q']:.6f} | "
        f"4*I_WY = {ed_anh['WY_4']:.6f} ({rel_err_pct(ed_anh['WY_4'], ed_anh['F_Q']):+.2f}% vs F_Q) | "
        f"4*Var_Q = {ed_anh['VarQ_4']:.6f} ({rel_err_pct(ed_anh['VarQ_4'], ed_anh['F_Q']):+.2f}% vs F_Q) | "
        f"C_mats1 = {ed_anh['C_mats1']:.6f}"
    )
    print(f"  {'Scheme':<14} {'P':>3} | {'err(4VarQ)%':>11} {'err(4IWY)%':>14} {'err(4IWY vs FQ)%':>16} {'err(C_tau)L2%':>13} {'err(Cmats1)%':>12} {'ESS%':>6}")
    print("  " + "-" * 100)
    for P in beads_list:
        for idx, sc in enumerate(schemes):
            om, _ = get_mode_frequencies(P, beta_anh, sc, u_max=u_max_fit)
            res = sample_anharmonic_is(a2=0.5, a4=0.5, beta=beta_anh, om_modes=om, n_samples=16000, seed=1000 + 10 * P + idx)
            e_vq = rel_err_pct(res["VarQ_4"], ed_anh["VarQ_4"])
            e_wy = rel_err_pct(res["WY_4"], ed_anh["WY_4"])
            e_wy_fq = rel_err_pct(res["WY_4"], ed_anh["F_Q"])
            e_ct = ctau_l2_rel_pct(res["C_tau"], ed_anh["C_tau"])
            e_m1 = rel_err_pct(res["C_mats1"], ed_anh["C_mats1"])
            se_wy_pct = 100.0 * res["WY_4_se"] / ed_anh["WY_4"]
            print(
                f"  {sc:<14} {P:>3} | {e_vq:>+10.2f}% {e_wy:>+7.2f}±{se_wy_pct:.2f}% "
                f"{e_wy_fq:>+15.2f}% {e_ct:>12.2f}% {e_m1:>+11.2f}% {100*res['ess_ratio']:>5.1f}%"
            )
        print("  " + "-" * 100)
    print()

    # -------------------------------------------------------------------------
    # MODEL 2: BREAKAGE REGIME 1 — TUNNELING DOUBLE WELL (V = -2.0*q^2 + 0.5*q^4, beta = 6.0)
    # -------------------------------------------------------------------------
    beta_dw = 6.0
    ed_dw = exact_1d_quantum_observables(a2=-2.0, a4=0.5, beta=beta_dw, n_basis=50, omega_b=2.2, p_tau_grid=32)
    tunnel_split = ed_dw["evals"][1] - ed_dw["evals"][0]
    gap_20 = ed_dw["evals"][2] - ed_dw["evals"][0]
    print(
        f"=== 4. MODEL 2 (BREAKAGE REGIME): DOUBLE WELL (V = -2*q^2 + 0.5*q^4, beta = {beta_dw:.1f}, "
        f"tunnel split = {tunnel_split:.4f}, E2-E0 = {gap_20:.3f}, u_max = 16.0) ==="
    )
    print(
        f"  Exact Ground Truth: F_Q = {ed_dw['F_Q']:.6f} | "
        f"4*I_WY = {ed_dw['WY_4']:.6f} ({rel_err_pct(ed_dw['WY_4'], ed_dw['F_Q']):+.2f}% vs F_Q) | "
        f"4*Var_Q = {ed_dw['VarQ_4']:.6f} ({rel_err_pct(ed_dw['VarQ_4'], ed_dw['F_Q']):+.2f}% vs F_Q) | "
        f"C_mats1 = {ed_dw['C_mats1']:.6f}"
    )
    print(f"  {'Scheme':<14} {'P':>3} | {'err(4VarQ)%':>12} {'err(4IWY)%':>14} {'err(C_tau)L2%':>13} {'err(Cmats1)%':>12} {'acc%':>6}")
    print("  " + "-" * 84)
    for P in [8, 16, 32]:
        for idx, sc in enumerate(schemes):
            om, _ = get_mode_frequencies(P, beta_dw, sc, u_max=16.0)
            res = sample_double_well_hmc(a2=-2.0, a4=0.5, beta=beta_dw, om_modes=om, n_steps=14000, burn_in=2000, seed=2000 + 10 * P + idx)
            e_vq = rel_err_pct(res["VarQ_4"], ed_dw["VarQ_4"])
            e_wy = rel_err_pct(res["WY_4"], ed_dw["WY_4"])
            e_ct = ctau_l2_rel_pct(res["C_tau"], ed_dw["C_tau"])
            e_m1 = rel_err_pct(res["C_mats1"], ed_dw["C_mats1"])
            se_wy_pct = 100.0 * res["WY_4_se"] / ed_dw["WY_4"]
            print(
                f"  {sc:<14} {P:>3} | {e_vq:>+11.2f}% {e_wy:>+7.2f}±{se_wy_pct:.2f}% "
                f"{e_ct:>12.2f}% {e_m1:>+11.2f}% {100*res['acc_rate']:>5.1f}%"
            )
        print("  " + "-" * 84)
    print()

    # -------------------------------------------------------------------------
    # MODEL 3: BREAKAGE REGIME 2 — DISCRETE SPIN-1/2 DIMER (arXiv:2612.37741 TARGET)
    # -------------------------------------------------------------------------
    spin_res = spin_dimer_exact_qfi(J=1.0, beta=4.0)
    print("=== 5. MODEL 3 (DOMAIN MISMATCH): 2-SPIN-1/2 AF HEISENBERG DIMER (J = 1.0, beta = 4.0) ===")
    print(
        f"  Exact Spin QFI: F_Q = {spin_res['F_Q']:.6f} (entanglement witness F_Q > 2: {spin_res['entanglement_witness_standard']}) | "
        f"4*I_WY = {spin_res['WY_4']:.6f} ({rel_err_pct(spin_res['WY_4'], spin_res['F_Q']):+.2f}% vs F_Q) | "
        f"4*Var_Q = {spin_res['VarQ_4']:.6f} ({rel_err_pct(spin_res['VarQ_4'], spin_res['F_Q']):+.2f}% vs F_Q)"
    )
    print("  Note: Discrete spin-1/2 worldlines have no continuous Gaussian kinetic spring or harmonic R_g^2;")
    print("        modern spin-lattice QMC (SSE / continuous-time worldlines) already has ZERO Trotter bead error.")
    print()
    print(f"Total runtime: {time.monotonic() - t0:.2f} s")


if __name__ == "__main__":
    main()
