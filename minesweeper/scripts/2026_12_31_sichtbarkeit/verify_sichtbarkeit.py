# -*- coding: utf-8 -*-
'''
verify_sichtbarkeit.py
Einzige Revision, Python 3.9, ausschliesslich numerische Standardbibliothek.

Quellenstand dieser Revision
Die bereitgestellten Abstracts von arXiv:2612.31457v1 und arXiv:2612.41205v1
belegen die uebergeordneten Mechanismen. Die Schaltschwelle, die konkrete
Pi-Rotation und die Detailgleichungen der Zielarbeit lassen sich anhand
der Abstracts im Wortlaut nicht unabhaengig verifizieren. Keine eigene
Volltextpruefung oder Prioritaetspruefung wird behauptet. Die Schaltregel
ist eine aus der eingereichten Modellrechnung uebernommene Annahme.

A. Vier elektronische Plaetze, reelles Hopping, zwei Vakuummoden.
   Lokale Spektralmomente und Rekonstruktion reiner Dephasierung.
B. Zwei Arme mit direktem Transfer K und derselben quantisierten Badstruktur.
   Die FSSH-Vergleiche gelten ausschliesslich fuer den unkorrigierten
   elektronischen Amplitudenschaetzer mit klassischer Wigner-Stichprobe.
   Keine Aussage ueber MASH, gemischte Schaetzer oder korrigiertes FSSH.

Aenderungen gegenueber V1
Die Dynamik, Anfangsbedingungen, Zufallsfolgen, Ereignisregeln, beiden
Integrationsraster und bisherigen Konsistenztests bleiben erhalten.
Die Messung erfolgt zusaetzlich auf 64 Punkten pro Periode. Primaer sind
der direkte Sichtbarkeitsfehler und die Wiederkehr aus lokalen Extrema.
Die sechs bisherigen Messzeiten und drei starren Kontraste bleiben als
Diagnosen erhalten. Eine Nullkurve und eine konstante Einheitskurve pruefen
die Entartung der alten Metrik. Das Extrema-Verfahren wird auch mit 32
Punkten pro Periode ausgewertet. Die aktive und elektronische Population,
Schrittwahrscheinlichkeiten und elektronische Teilenergie werden getrennt
protokolliert. Kein numerischer Test verlangt einen Hypothesenerfolg.

Einheiten hbar=m=omega_1=J=1. Energie E=hbar*omega_1, Zeit 1/omega_1.
Alle Sichtbarkeiten, Populationen und ihre Fehler sind dimensionslos.
Das Skript erzeugt eigene Modellrechnungen und liest keine Messdateien.
'''

from math import sqrt, sin, cos, pi, exp, log, copysign, isfinite, fsum


SEED = 261231457
W = (1.0, 2.0)
G = (0.16, 0.16)
J = 1.0
GATE = 1.0
PERIOD = 2.0 * pi
PERIODS = 3
SAMPLES = 640
COARSE = 192
FINE = 384
GRID = 64
BOOT = 400
RULES = ('Reflexion', 'Unveraendert', 'Pi-FSSH')
K_VALUES = (0.10, 0.32)
B1 = G[0] * sqrt(2.0 * W[0])
B2 = G[1] * sqrt(2.0 * W[1])
BN = sqrt(B1 * B1 + B2 * B2)
E1, E2 = B1 / BN, B2 / BN
TIMES = tuple(i * pi for i in range(2 * PERIODS + 1))
POINTS = GRID * PERIODS + 1
STRIDE = GRID // 2
METRICS = ('RMSE_V_dicht', 'RMSE_V_sechs', 'RMSE_Revival', 'RMSE_Kontrast_alt')
CONTROLS = ('roh', 'gleiche_Moduli', 'gleiche_Phasen')


class Generator:
    # Park-Miller mit festem Startwert und ohne Systementropie.
    def __init__(self, seed):
        self.state = seed % 2147483647
        if self.state == 0:
            self.state = 1

    def uniform(self):
        self.state = (48271 * self.state) % 2147483647
        return self.state / 2147483647.0

    def normals(self):
        radius = sqrt(-2.0 * log(self.uniform()))
        angle = 2.0 * pi * self.uniform()
        return radius * cos(angle), radius * sin(angle)


def close(a, b, tol=1.0e-10):
    assert isfinite(abs(a - b))
    assert abs(a - b) <= tol * max(1.0, abs(a), abs(b)), (a, b, tol)


def mean(values):
    return fsum(values) / len(values)


def rms(values):
    return sqrt(mean([x * x for x in values]))


def fmt(values):
    return ' '.join('%.8f' % x for x in values)


def number(x):
    return 'nicht_definiert' if x is None else '%.9f' % x


def quantile(sorted_values, p):
    x = (len(sorted_values) - 1) * p
    i = int(x)
    j = min(i + 1, len(sorted_values) - 1)
    return sorted_values[i] + (x - i) * (sorted_values[j] - sorted_values[i])


def test_rng():
    r = Generator(1)
    r.uniform()
    assert r.state == 48271
    r.uniform()
    assert r.state == 182605794
    a, b = Generator(SEED), Generator(SEED)
    assert [a.uniform() for _ in range(30)] == [b.uniform() for _ in range(30)]
    print('TEST BESTANDEN  Deterministischer Generator und bekannte Folgenglieder')


# A. Diamant in der Basis c0, c1, u, d.
# Die Produkte der beiden Wege zwischen u und d sind +J^2 und -J^2.
# Bei v=0 gilt T^2=2J^2 I, also (T^n)_ud=0 fuer alle n.


def hopping(v, source_gate=0.0):
    return ((source_gate, 0.0, -J, -J),
            (0.0, v, -J, J),
            (-J, -J, 0.0, 0.0),
            (-J, J, 0.0, 0.0))


def matmul(a, b):
    return tuple(tuple(fsum(a[i][k] * b[k][j] for k in range(4))
                       for j in range(4)) for i in range(4))


def bare_test():
    t = hopping(0.0)
    t2 = matmul(t, t)
    for i in range(4):
        for j in range(4):
            close(t[i][j], t[j][i])
            close(t2[i][j], 2.0 * J * J if i == j else 0.0)
    assert t[0][2] != 0.0 and t[0][3] != 0.0
    tv = hopping(GATE)
    tv2 = matmul(tv, tv)
    tv3 = matmul(tv2, tv)
    close(tv2[2][3], 0.0)
    close(tv3[2][3], -GATE * J * J)
    te = hopping(GATE, GATE)
    power = te
    for _ in range(12):
        close(power[2][3], 0.0)
        power = matmul(power, te)
    print('TEST BESTANDEN  Reelles Hopping, beide Arme erreichbar, T^2=2J^2 I')
    print('Gate aus  (T^n)_ud=0 fuer alle n durch Matrixidentitaet')
    print('Gate an   (T^2)_ud=%.9g E^2  (T^3)_ud=%.9g E^3' %
          (tv2[2][3], tv3[2][3]))
    print('TEST BESTANDEN  Gleiche Hub-Gates, Potenzen 1 bis 12 ohne Transfer')


def add(d, key, x):
    if x != 0.0:
        d[key] = d.get(key, 0.0) + x


def moments(v, gu, gd, order=10, source_gate=0.0):
    # M_n=<c0,00|H^n|c0,00>. Die Vakuumenergie ist auf null verschoben.
    # Alle durch n Anwendungen erreichbaren Fockzustaende werden einbezogen.
    t = hopping(v, source_gate)
    vec = {(0, 0, 0): 1.0}
    result = [1.0]
    for _ in range(order):
        out = {}
        for (site, n, m), amp in vec.items():
            add(out, (site, n, m), (n * W[0] + m * W[1]) * amp)
            for destination in range(4):
                add(out, (destination, n, m), t[destination][site] * amp)
            if site < 2:
                continue
            g = gu if site == 2 else gd
            add(out, (site, n + 1, m), g[0] * sqrt(n + 1) * amp)
            add(out, (site, n, m + 1), g[1] * sqrt(m + 1) * amp)
            if n:
                add(out, (site, n - 1, m), g[0] * sqrt(n) * amp)
            if m:
                add(out, (site, n, m - 1), g[1] * sqrt(m) * amp)
        vec = out
        result.append(vec.get((0, 0, 0), 0.0))
    return result


def visibility(t, gu, gd):
    exponent = fsum(((a - b) / w) ** 2 * (1.0 - cos(w * t))
                    for a, b, w in zip(gu, gd, W))
    return exp(-exponent)


def visibility_cross(t, local_u, local_d, cross):
    exponent = fsum((a + b - 2.0 * c) * (1.0 - cos(w * t)) / (w * w)
                    for a, b, c, w in zip(local_u, local_d, cross, W))
    return exp(-exponent)


def reconstruct(m, baseline, v):
    # Eigene Momentidentitaeten fuer den angegebenen Diamanten im Vakuum.
    # R7=-2*v*J^4*sum(c_i)
    # R8=-2*v*J^4*(v*sum(c_i)+4*sum(omega_i*c_i)).
    # Die vier Positionen des freien Badoperators liegen zwischen den
    # beiden Kraftoperatoren des kuerzesten gegateten Rueckwegs.
    if v == 0.0 or W[0] == W[1]:
        return None
    scale = -2.0 * v * J ** 4
    c0 = (m[7] - baseline[7]) / scale
    c1 = ((m[8] - baseline[8]) / scale - v * c0) / 4.0
    low = (W[1] * c0 - c1) / (W[1] - W[0])
    return low, c0 - low


def spectral_experiment():
    bare_test()
    zero = (0.0, 0.0)
    local = tuple(g * g for g in G)
    configs = ((1, 1), (1, -1), (-1, 1), (-1, -1))
    curves = {}
    off, equal, on = [], [], []
    base_u = moments(GATE, G, zero)
    base_d = moments(GATE, zero, G)
    base_empty = moments(GATE, zero, zero)
    baseline = [a + b - c for a, b, c in zip(base_u, base_d, base_empty)]
    print('\nVERSUCH A  Lokale Elektronenadditionsspektren, Vakuum, vier Plaetze')
    print('Lokale Modengewichte beider Arme [E^2]', fmt(local))
    print('Bekannte Frequenzen [omega_1]', fmt(W))
    for signs in configs:
        gd = tuple(s * g for s, g in zip(signs, G))
        cross = tuple(a * b for a, b in zip(G, gd))
        m0 = moments(0.0, G, gd)
        mv = moments(GATE, G, gd)
        me = moments(GATE, G, gd, source_gate=GATE)
        off.append(m0)
        equal.append(me)
        on.append(mv)
        close(mv[0], 1.0)
        close(mv[1], 0.0)
        close(mv[2], 2.0 * J * J)
        for n in range(7):
            close(mv[n], baseline[n])
        recovered = reconstruct(mv, baseline, GATE)
        assert recovered is not None
        for c, estimate, a, b in zip(cross, recovered, local, local):
            close(c, estimate, 2.0e-10)
            assert abs(estimate) <= sqrt(a * b) + 1.0e-10
        curve = []
        for i in range(POINTS):
            t = PERIOD * i / GRID
            exact = visibility(t, G, gd)
            inferred = visibility_cross(t, local, local, recovered)
            close(exact, inferred, 2.0e-10)
            assert 0.0 < exact <= 1.0 + 1.0e-13
            curve.append(inferred)
        curves[signs] = curve
        print('Vorzeichen', signs, 'Kreuzgewichte rekonstruiert [E^2]', fmt(recovered))
        print('  M7 [E^7] %.10f  M8 [E^8] %.10f  V(pi) %.9f  V(2pi) %.9f' %
              (mv[7], mv[8], curve[STRIDE], curve[GRID]))
    for family in (off, equal):
        for m in family[1:]:
            for x, y in zip(family[0], m):
                close(x, y, 2.0e-11)
    assert reconstruct(off[0], baseline, 0.0) is None
    close(G[0] ** 2 - G[1] ** 2, 0.0)
    close(on[1][7], on[2][7])
    predicted = -8.0 * GATE * J ** 4 * 2.0 * (W[0] * G[0] ** 2 - W[1] * G[1] ** 2)
    close(on[1][8] - on[2][8], predicted, 1.0e-10)
    off_residual = max(abs(m[n] - off[0][n]) for m in off for n in range(11))
    print('Gate aus  maximale Momentdifferenz n=0..10 in reduzierten Einheiten %.3g' % off_residual)
    print('Gleiche Kovarianz  Delta M7 %.9g E^7  Delta M8 %.9g E^8' %
          (on[1][7] - on[2][7], on[1][8] - on[2][8]))
    print('Gleiche Kovarianz  Delta V(pi) %.9g' %
          (curves[configs[1]][STRIDE] - curves[configs[2]][STRIDE]))
    print('TEST BESTANDEN  Gate-aus-Blindheit, gleiches Gate und achte Ordnung')
    print('TEST BESTANDEN  Rekonstruktion aus M7 und M8 gegen analytische Sichtbarkeit')
    print('Geltungsbereich  zwei bekannte verschiedene Frequenzen, bekannte lokale Spektren, T=0.')
    print('Die Inversion wird bei v=0 oder identischen Frequenzen singulaer.')
    print('Keine Aussage zur Stabilitaet bei Rauschen oder endlicher Bandbreite.')
    return curves[(-1, -1)]


# B. H=sum_i omega_i b_i^dagger b_i-K sigma_x+sigma_z sum_i g_i(b_i+b_i^dagger).
# Praeparation |+x> tensor |0,0>. Paritaet sigma_x*(-1)^(n+m)=+1.
# In diesem Sektor ist <sigma_x> gleich der Phononenparitaet und
# <sigma_y>=<sigma_z>=0. Die Sichtbarkeit ist |<sigma_x>|.


def quantum_reference(k, cutoff, steps, degree=18):
    assert steps % GRID == 0
    states = [(n, total - n) for total in range(cutoff + 1)
              for n in range(total + 1)]
    index = {s: i for i, s in enumerate(states)}
    parity = [1.0 if (n + m) % 2 == 0 else -1.0 for n, m in states]
    bath = [n * W[0] + m * W[1] for n, m in states]
    diagonal = [b - k * parity[i] for i, b in enumerate(bath)]
    rows = []
    for n, m in states:
        row = []
        for other, value in (((n + 1, m), G[0] * sqrt(n + 1)),
                             ((n - 1, m), G[0] * sqrt(n)),
                             ((n, m + 1), G[1] * sqrt(m + 1)),
                             ((n, m - 1), G[1] * sqrt(m))):
            if other in index:
                row.append((index[other], value))
        rows.append(row)
    for i, row in enumerate(rows):
        for j, value in row:
            close(dict(rows[j])[i], value)
    size = len(states)

    def apply(vector):
        out = [0j] * size
        for i in range(size):
            y = diagonal[i] * vector[i]
            for j, value in rows[i]:
                y += value * vector[j]
            out[i] = y
        return out

    psi = [0j] * size
    psi[0] = 1.0 + 0j
    h = PERIOD / steps
    factors = [(-1j * h / j) for j in range(1, degree + 1)]
    norm_error = energy_error = boundary = 0.0
    curve, electronic = [], []
    for step in range(PERIODS * steps + 1):
        if step % (steps // GRID) == 0:
            prob = [abs(a) ** 2 for a in psi]
            norm = fsum(prob)
            norm_error = max(norm_error, abs(norm - 1.0))
            hpsi = apply(psi)
            energy = sum(a.conjugate() * b for a, b in zip(psi, hpsi))
            energy_error = max(energy_error, abs(energy + k))
            boundary = max(boundary, fsum(p for p, (n, m) in zip(prob, states)
                                            if n + m == cutoff))
            curve.append(fsum(p * sign for p, sign in zip(prob, parity)))
            # Elektronischer Anteil einschliesslich der linearen Wechselwirkung.
            electronic.append(energy.real - fsum(p * b for p, b in zip(prob, bath)))
        if step == PERIODS * steps:
            break
        term = psi
        acc = psi[:]
        for factor in factors:
            term = apply(term)
            for i in range(size):
                term[i] *= factor
                acc[i] += term[i]
        psi = acc
    assert len(curve) == POINTS
    assert norm_error < 1.0e-8, norm_error
    assert energy_error < 1.0e-8, energy_error
    assert all(abs(x) <= 1.0 + 1.0e-8 for x in curve)
    close(electronic[0], -k)
    return curve, norm_error, energy_error, boundary, electronic


def reference_test(k):
    small, _, _, _, _ = quantum_reference(k, 8, COARSE)
    middle, _, _, _, _ = quantum_reference(k, 12, COARSE)
    large, normerr, enerr, edge, electronic = quantum_reference(k, 12, FINE)
    dc = max(abs(x - y) for x, y in zip(small, middle))
    dt = max(abs(x - y) for x, y in zip(middle, large))
    assert dc < 2.0e-5, dc
    assert dt < 2.0e-8, dt
    assert edge < 2.0e-7, edge
    print('Quantenreferenz K=%.5f E  Nmax=8/12  Schritte=192/384 pro Periode' % k)
    print('  max Delta durch Fockgrenze %.3g  max Delta durch dt %.3g' % (dc, dt))
    print('  Normfehler %.3g  Energiefehler %.3g E  oberste Schale %.3g' %
          (normerr, enerr, edge))
    print('  <H_el> einschliesslich Kopplung [E] bei t/pi=0..6', fmt(electronic[::STRIDE]))
    print('  max |<H_el>(t)-<H_el>(0)| %.9g E' % max(abs(e + k) for e in electronic))
    print('TEST BESTANDEN  Hermitizitaet, Norm, Energie, Fock- und Zeitkonvergenz')
    return large


def pure_dephasing_test(inferred):
    ref = reference_test(0.0)
    gd = tuple(-g for g in G)
    direct = [visibility(PERIOD * i / GRID, G, gd) for i in range(len(ref))]
    err = max(abs(a - b) for a, b in zip(ref, direct))
    inverse_err = max(abs(a - b) for a, b in zip(ref, inferred))
    assert err < 2.0e-7, err
    assert inverse_err < 2.0e-7, inverse_err
    print('K=0  max Fehler Fock gegen reine Dephasierung %.3g' % err)
    print('K=0  max Fehler Fock gegen gegatete Momentrekonstruktion %.3g' % inverse_err)
    print('K=0  V(t) bei t/pi=0..6', fmt(ref[::STRIDE]))
    print('TEST BESTANDEN  Unabhaengige Kontrolle der Sichtbarkeitsformel')
    print('BRUCHREGIME  Die feste Armbasis diagonalisiert H_el bei K=0 fuer alle q.')
    print('Die Ableitungskopplung verschwindet. Frustrierte Spruenge in dieser Basis 0.')
    print('Eine erzwungene Sprungrate oder ein Phasenkick wuerde das Modell aendern.')
    return ref


# FSSH in massengewichteten Koordinaten. Blochvektor (x,y,s) im Armsystem.
# h=(-K,0,z), z=B.q, r=|h|, n=h/r. P_a=(1+a*n.s)/2.
# Betrag der Ableitungskopplung d=K*|B|/(2*r^2), Richtung parallel zu B.
# Uebernommene Modellregel fuer frustrierte Versuche bei a=-1 und p_par^2<4r.
# Pi-Zweig bei p_par^2>=d^2, Reflexionszweig bei p_par^2<d^2.


def event(rule, a, p1, p2, x, y, zspin, nx, nz, r, nac):
    parallel = E1 * p1 + E2 * p2
    discriminant = parallel * parallel + 4.0 * a * r
    if discriminant >= 0.0:
        new_parallel = copysign(sqrt(discriminant), parallel)
        change = new_parallel - parallel
        return (-a, p1 + change * E1, p2 + change * E2,
                x, y, zspin, 'erlaubt')
    assert a == -1
    if rule == 0 or (rule == 2 and parallel * parallel < nac * nac):
        return (a, p1 - 2.0 * parallel * E1, p2 - 2.0 * parallel * E2,
                x, y, zspin, 'reflektiert')
    if rule == 1:
        return a, p1, p2, x, y, zspin, 'unveraendert'
    assert rule == 2
    projection = nx * x + nz * zspin
    return (a, p1, p2, 2.0 * projection * nx - x, -y,
            2.0 * projection * nz - zspin, 'rotiert')


def event_tests():
    k, z = 0.32, 0.24
    r = sqrt(k * k + z * z)
    nx, nz = -k / r, z / r
    nac = k * BN / (2.0 * r * r)
    x, y, s = 0.36, 0.48, 0.8
    close(x * x + y * y + s * s, 1.0)
    eps = 1.0e-6
    zp, zm = z + eps * BN, z - eps * BN
    rp, rm = sqrt(k * k + zp * zp), sqrt(k * k + zm * zm)
    derivative = sqrt((-k / rp + k / rm) ** 2 + (zp / rp - zm / rm) ** 2) / (2.0 * eps)
    close(0.5 * derivative, nac, 2.0e-8)
    for a, parallel in ((-1, 0.1), (-1, 0.8), (-1, -0.8),
                        (-1, 1.6), (1, -0.5)):
        p1, p2 = parallel * E1 - 0.3 * E2, parallel * E2 + 0.3 * E1
        initial = 0.5 * (p1 * p1 + p2 * p2) + a * r
        for rule in range(3):
            b, q1, q2, xx, yy, ss, kind = event(
                rule, a, p1, p2, x, y, s, nx, nz, r, nac)
            close(initial, 0.5 * (q1 * q1 + q2 * q2) + b * r)
            close(-E2 * p1 + E1 * p2, -E2 * q1 + E1 * q2)
            close(xx * xx + yy * yy + ss * ss, 1.0)
            close(nx * xx + nz * ss, nx * x + nz * s)
            if parallel * parallel + 4.0 * a * r >= 0.0:
                assert kind == 'erlaubt' and b == -a
                close(abs((b - a) * r), 2.0 * r)
            else:
                assert b == a
                if rule == 2:
                    assert kind == ('reflektiert' if parallel * parallel < nac * nac else 'rotiert')
                before = parallel * (nz * x - nx * s)
                after = (E1 * q1 + E2 * q2) * (nz * xx - nx * ss)
                close(after, before if rule == 1 else -before)
                if kind == 'rotiert':
                    close(yy, -y)
                    close(q1, p1)
                    close(q2, p2)
    print('TEST BESTANDEN  NAC-Ableitung, beide Schaltzweige, erlaubte und verbotene Spruenge')
    print('TEST BESTANDEN  Energie, Transversalimpuls, Blochnorm, adiabatische Population und Fluss')


def initialize(rng, k):
    a, b = rng.normals()
    c, d = rng.normals()
    q1, p1 = a / sqrt(2.0 * W[0]), b * sqrt(W[0] / 2.0)
    q2, p2 = c / sqrt(2.0 * W[1]), d * sqrt(W[1] / 2.0)
    z = B1 * q1 + B2 * q2
    r = sqrt(k * k + z * z)
    active = 1 if rng.uniform() < 0.5 * (1.0 - k / r) else -1
    return q1, q2, p1, p2, active


def classical_energy(q1, q2, p1, p2, a, r):
    return 0.5 * (p1 * p1 + p2 * p2 + W[0] ** 2 * q1 * q1
                  + W[1] ** 2 * q2 * q2) + a * r


def trajectory(k, rule, initial, uniforms, steps):
    assert k > 0.0 and steps % GRID == 0
    assert len(uniforms) == steps * PERIODS
    q1, q2, p1, p2, a = initial
    x, y, s = 1.0, 0.0, 0.0
    h = PERIOD / steps
    h2 = h * h
    w1sq, w2sq = W[0] ** 2, W[1] ** 2
    d1, d2 = 1.0 + h2 * w1sq / 4.0, 1.0 + h2 * w2sq / 4.0
    l1, l2 = (1.0 - h2 * w1sq / 4.0) / d1, (1.0 - h2 * w2sq / 4.0) / d2
    v1, v2 = h / d1, h / d2
    c1, c2 = 0.5 * h2 * B1 / d1, 0.5 * h2 * B2 / d2
    coupling = B1 * c1 + B2 * c2
    # Diskreter Gradient der aktiven Flaeche. Die Sekantensteigung von r
    # ist (z_neu+z_alt)/(r_neu+r_alt). Keine nachtraegliche Projektion.
    assert coupling / k < 0.01
    z = B1 * q1 + B2 * q2
    r = sqrt(k * k + z * z)
    e0 = classical_energy(q1, q2, p1, p2, a, r)
    max_energy_error = max_jump_error = max_norm_error = 0.0
    max_probability = worst_residual = 0.0
    max_el_change = max_surface_jump = 0.0
    attempts = allowed = frustrated = reflected = rotated = 0
    high_prob = high_attempts = 0
    first = -1
    every = steps // GRID
    obs = [(x, y, s, float(a == 1), 0.5 * (1.0 - k / r))]
    electronic = [-k]
    for step, u in enumerate(uniforms, 1):
        old_pop = 0.5 * (1.0 + a * (-k * x + z * s) / r)
        free1, free2 = l1 * q1 + v1 * p1, l2 * q2 + v2 * p2
        free_z = B1 * free1 + B2 * free2
        slope = z / r
        for _ in range(4):
            zn = free_z - a * coupling * slope
            rn = sqrt(k * k + zn * zn)
            slope = (z + zn) / (r + rn)
        nq1, nq2 = free1 - a * c1 * slope, free2 - a * c2 * slope
        zn = B1 * nq1 + B2 * nq2
        rn = sqrt(k * k + zn * zn)
        residual = abs(slope - (z + zn) / (r + rn))
        if residual > worst_residual:
            worst_residual = residual
        np1 = p1 - h * (0.5 * w1sq * (q1 + nq1) + a * B1 * slope)
        np2 = p2 - h * (0.5 * w2sq * (q2 + nq2) + a * B2 * slope)
        zm = 0.5 * (z + zn)
        rm = sqrt(k * k + zm * zm)
        ux, uz = -k / rm, zm / rm
        angle = 2.0 * h * rm
        ca, sa = cos(angle), sin(angle)
        dot = ux * x + uz * s
        newx = ca * x - sa * uz * y + (1.0 - ca) * ux * dot
        newy = ca * y + sa * (uz * x - ux * s)
        news = ca * s + sa * ux * y + (1.0 - ca) * uz * dot
        x, y, s = newx, newy, news
        q1, q2, p1, p2, z, r = nq1, nq2, np1, np2, zn, rn
        nx, nz = -k / r, z / r
        new_pop = 0.5 * (1.0 + a * (nx * x + nz * s))
        if old_pop > 1.0e-14 and new_pop < old_pop:
            probability = min(1.0, (old_pop - max(0.0, new_pop)) / old_pop)
        else:
            probability = 0.0
        if probability > max_probability:
            max_probability = probability
        if probability >= 0.1:
            high_prob += 1
        if u < probability:
            attempts += 1
            if probability >= 0.1:
                high_attempts += 1
            before = 0.5 * (p1 * p1 + p2 * p2) + a * r
            nac = k * BN / (2.0 * r * r)
            a, p1, p2, x, y, s, kind = event(
                rule, a, p1, p2, x, y, s, nx, nz, r, nac)
            after = 0.5 * (p1 * p1 + p2 * p2) + a * r
            max_jump_error = max(max_jump_error, abs(before - after))
            if kind == 'erlaubt':
                allowed += 1
                max_surface_jump = max(max_surface_jump, 2.0 * r)
            else:
                frustrated += 1
                if first == -1:
                    first = step
                if kind == 'reflektiert':
                    reflected += 1
                elif kind == 'rotiert':
                    rotated += 1
        energy = 0.5 * (p1 * p1 + p2 * p2 + w1sq * q1 * q1 + w2sq * q2 * q2) + a * r
        max_energy_error = max(max_energy_error, abs(energy - e0))
        max_norm_error = max(max_norm_error, abs(x * x + y * y + s * s - 1.0))
        el = -k * x + z * s
        max_el_change = max(max_el_change, abs(el + k))
        if step % every == 0:
            upp = 0.5 * (1.0 + nx * x + nz * s)
            obs.append((x, y, s, float(a == 1), upp))
            electronic.append(el)
    assert attempts == allowed + frustrated
    assert len(obs) == len(electronic) == POINTS
    assert len(obs[::STRIDE]) == len(TIMES)
    assert 0.0 <= max_probability <= 1.0
    assert 0 <= high_attempts <= min(high_prob, attempts)
    assert max_norm_error < 2.0e-9, max_norm_error
    assert max_jump_error < 2.0e-10, max_jump_error
    assert max_energy_error < 2.0e-7, max_energy_error
    assert worst_residual < 1.0e-8, worst_residual
    return {'obs': obs, 'electronic': electronic, 'attempts': attempts,
            'allowed': allowed, 'frustrated': frustrated, 'reflected': reflected,
            'rotated': rotated, 'first': first, 'energy': max_energy_error,
            'jump': max_jump_error, 'norm': max_norm_error,
            'probability': max_probability, 'residual': worst_residual,
            'initial_energy': e0, 'high_prob': high_prob,
            'high_attempts': high_attempts, 'el_change': max_el_change,
            'surface_jump': max_surface_jump}


def symmetry_test():
    rng = Generator(SEED + 17)
    k = K_VALUES[0]
    initial = initialize(rng, k)
    reverse = tuple(-v for v in initial[:4]) + (initial[4],)
    uniforms = [rng.uniform() for _ in range(COARSE * PERIODS)]
    for rule in range(3):
        left = trajectory(k, rule, initial, uniforms, COARSE)
        right = trajectory(k, rule, reverse, uniforms, COARSE)
        for a, b in zip(left['obs'], right['obs']):
            close(a[0], b[0])
            close(a[1], -b[1])
            close(a[2], -b[2])
            close(a[3], b[3])
            close(a[4], b[4])
        for a, b in zip(left['electronic'], right['electronic']):
            close(a, b)
        assert left['frustrated'] == right['frustrated']
    print('TEST BESTANDEN  Antithetischer Armtausch fuer alle drei FSSH-Regeln')


# Metriken. Die Mittelung der vorzeichenbehafteten Kohaerenz erfolgt vor
# der Betragsbildung. Der gemeinsame Anfangspunkt wird aus RMSE_V entfernt.


def contrast_curve(xs):
    assert len(xs) == len(TIMES)
    return [abs(xs[2 * j]) - abs(xs[2 * j - 1]) for j in range(1, PERIODS + 1)]


def metric(xs, exact_contrasts):
    return rms([a - b for a, b in zip(contrast_curve(xs), exact_contrasts)])


def curve_error(xs, exact):
    assert len(xs) == len(exact) and len(xs) > 1
    return sqrt(fsum((abs(x) - abs(y)) ** 2 for x, y in zip(xs[1:], exact[1:]))
                / (len(xs) - 1))


def extrema(v):
    # Diskrete innere Extrema. Bei einem Plateau wird der linke der beiden
    # mittleren Indizes verwendet. Randpunkte sind keine bestaetigten Peaks.
    # -1 bezeichnet ein Tal und +1 einen Gipfel.
    out = []
    i = 1
    while i < len(v) - 1:
        j = i
        while j + 1 < len(v) and v[j + 1] == v[i]:
            j += 1
        if j + 1 < len(v):
            if v[i] < v[i - 1] and v[j] < v[j + 1]:
                out.append(((i + j) // 2, -1))
            elif v[i] > v[i - 1] and v[j] > v[j + 1]:
                out.append(((i + j) // 2, 1))
        i = j + 1
    return out


def revival_template(reference):
    # Zeitfenster werden ausschliesslich aus der Quantenreferenz gebildet.
    # Die Mittelpunkte benachbarter Referenzextrema trennen ihre Fenster.
    # Ein Referenzereignis ist ein inneres Tal mit folgendem innerem Gipfel.
    # Am Ende des Beobachtungsintervalls unvollstaendige Paare entfallen.
    v = [abs(x) for x in reference]
    turns = extrema(v)
    windows = []
    for j, (center, kind) in enumerate(turns):
        lo = 1 if j == 0 else (turns[j - 1][0] + center) // 2 + 1
        hi = len(v) - 2 if j + 1 == len(turns) else (center + turns[j + 1][0]) // 2
        assert lo <= center <= hi
        windows.append((lo, hi, center, kind))
    pairs = []
    for a, b in zip(windows, windows[1:]):
        if a[3] == -1 and b[3] == 1:
            assert a[1] < b[0] and v[b[2]] > v[a[2]]
            pairs.append((a, b, v[b[2]] - v[a[2]]))
    return pairs


def revival_measure(xs, pairs):
    # In jedem Referenzfenster wird das staerkste tatsaechliche lokale
    # Extremum des richtigen Typs gewaehlt. Kein nachtraegliches Verschieben
    # der Fenster. Ohne geordneten positiven Wiederanstieg ist A=0.
    # Fehlende und zusaetzliche Extrema werden gesondert ausgewiesen.
    v = [abs(x) for x in xs]
    turns = extrema(v)
    amplitudes, records = [], []
    used = set()
    for low, high, target in pairs:
        lows = [i for i, kind in turns if kind == -1 and low[0] <= i <= low[1]]
        highs = [i for i, kind in turns if kind == 1 and high[0] <= i <= high[1]]
        a = min(lows, key=v.__getitem__) if lows else None
        b = max(highs, key=v.__getitem__) if highs else None
        if a is not None and b is not None and a < b and v[b] > v[a]:
            height = v[b] - v[a]
            used.update((a, b))
            records.append((a, b, v[a], v[b], height))
        else:
            height = 0.0
            records.append(None)
        amplitudes.append(height)
    err = rms([a - pair[2] for a, pair in zip(amplitudes, pairs)]) if pairs else None
    return err, amplitudes, records, len(turns) - len(used)


def make_target(reference, grid=GRID):
    assert grid % 2 == 0 and len(reference) == grid * PERIODS + 1
    sparse = reference[::grid // 2]
    return {'reference': reference, 'grid': grid, 'sparse': sparse,
            'contrasts': contrast_curve(sparse), 'pairs': revival_template(reference)}


def scores(xs, target):
    sparse = xs[::target['grid'] // 2]
    return (curve_error(xs, target['reference']),
            curve_error(sparse, target['sparse']),
            revival_measure(xs, target['pairs'])[0],
            metric(sparse, target['contrasts']))


def differences(a, b):
    return tuple(None if x is None or y is None else x - y for x, y in zip(a, b))


def print_scores(label, values):
    print(label, '  '.join(name + '=' + number(x) for name, x in zip(METRICS, values)))


def print_revivals(label, xs, target):
    err, amplitudes, records, extra = revival_measure(xs, target['pairs'])
    grid = target['grid']
    print('  %s  Wiederkehrereignisse %d/%d  unzugeordnete innere Extrema %d  RMSE %s' %
          (label, sum(r is not None for r in records), len(records), extra, number(err)))
    for j, (pair, record) in enumerate(zip(target['pairs'], records), 1):
        low, high, amplitude = pair
        if record is None:
            print('    %d  kein positives Tal-Gipfel-Paar  A=0  A_ref=%.8f' % (j, amplitude))
        else:
            a, b, va, vb, height = record
            print('    %d  t_Tal/pi=%.5f  t_Gipfel/pi=%.5f  V_Tal=%.8f  V_Gipfel=%.8f  A=%.8f  A_ref=%.8f' %
                  (j, 2.0 * a / grid, 2.0 * b / grid, va, vb, height, amplitude))
            print('       Zeitfehler Tal/Gipfel [1/omega_1] %.8f %.8f' %
                  ((a - low[2]) * PERIOD / grid, (b - high[2]) * PERIOD / grid))
    if not records:
        print('    Kein vollstaendiges inneres Referenzpaar im Beobachtungsintervall.')


def averages(rows):
    assert rows and all(len(r) == len(rows[0]) for r in rows)
    return [fsum(column) / len(rows) for column in zip(*rows)]


def paired_intervals(rows_a, rows_b, target, seed):
    # Ganze Startbedingungen werden gemeinsam gezogen. Ein Spiegelpaar ist
    # eine Stichprobeneinheit. Fuer alle Metriken wird dieselbe Ziehung benutzt.
    # Die Extrema der Bootstrap-Kurve werden bei jeder Ziehung neu bestimmt.
    rng = Generator(seed)
    n = len(rows_a)
    assert n == len(rows_b) and n > 0
    estimates = [[] for _ in METRICS]
    for _ in range(BOOT):
        indices = [int(n * rng.uniform()) for _ in range(n)]
        aa = [sum(col) / n for col in zip(*(rows_a[i] for i in indices))]
        bb = [sum(col) / n for col in zip(*(rows_b[i] for i in indices))]
        diff = differences(scores(aa, target), scores(bb, target))
        for values, x in zip(estimates, diff):
            if x is not None:
                values.append(x)
    intervals = []
    for values in estimates:
        if not values:
            intervals.append(None)
        else:
            assert len(values) == BOOT
            values.sort()
            intervals.append((quantile(values, 0.025), quantile(values, 0.975)))
    return intervals


def population_controls(results):
    # |s_xy|=2 sqrt(Pu Pd). Das Minimum der drei Moduli setzt fuer jeden
    # gepaarten Start und Zeitpunkt ein gemeinsames Kohärenzgewicht.
    # Umgekehrt setzt die zweite Kontrolle die Phase auf die Reflexionsphase.
    # Beide sind kontrafaktische Diagnosen und keine eigene Quantendynamik.
    raw = [[], [], []]
    phase = [[], [], []]
    pop = [[], [], []]
    amplitudes = [[], [], []]
    unknown = 0
    for trio in zip(*results):
        rrows = [[], [], []]
        prows = [[], [], []]
        arows = [[], [], []]
        mrows = [[], [], []]
        for simultaneous in zip(*(item['obs'] for item in trio)):
            mod = [sqrt(x * x + y * y) for x, y, _, _, _ in simultaneous]
            common = min(mod)
            if common < 1.0e-12:
                unknown += 1
            cosphase = [state[0] / m if m > 1.0e-12 else 0.0
                        for state, m in zip(simultaneous, mod)]
            for rule in range(3):
                x, y, s, _, _ = simultaneous[rule]
                close(mod[rule] ** 2, 1.0 - s * s, 2.0e-8)
                rrows[rule].append(x)
                prows[rule].append(common * cosphase[rule])
                arows[rule].append(mod[rule] * cosphase[0])
                mrows[rule].append(mod[rule])
        for rule in range(3):
            raw[rule].append(rrows[rule])
            phase[rule].append(prows[rule])
            pop[rule].append(arows[rule])
            amplitudes[rule].append(mrows[rule])
    return raw, phase, pop, amplitudes, unknown


def metric_tests():
    # Saemtliche bisherigen synthetischen Metrik- und Kontrolltests.
    target = [1.0, 0.4, 0.9, 0.3, 0.8, 0.2, 0.7]
    contrasts = contrast_curve(target)
    for c in contrasts:
        close(c, 0.5)
    close(metric(target, contrasts), 0.0)
    close(metric([-x for x in target], contrasts), 0.0)
    close(metric([1.0] * 7, contrasts), 0.5)
    synthetic = []
    for modulus in (0.2, 0.5, 0.9):
        state = (0.6 * modulus, 0.8 * modulus, sqrt(1.0 - modulus ** 2), 0.0, 0.5)
        synthetic.append([{'obs': [state] * len(TIMES)}])
    raw, phase, pop, _, _ = population_controls(synthetic)
    for rule in range(3):
        for x, y, z in zip(raw[rule][0], phase[rule][0], pop[rule][0]):
            close(y, 0.12)
            close(x, z)
    synthetic = []
    for angle in (0.0, pi / 3.0, pi):
        state = (cos(angle), sin(angle), 0.0, 0.0, 0.5)
        synthetic.append([{'obs': [state] * len(TIMES)}])
    raw, phase, pop, _, _ = population_controls(synthetic)
    for rule in range(3):
        close(raw[rule][0][0], phase[rule][0][0])
        close(pop[rule][0][0], 1.0)
    print('TEST BESTANDEN  Kontrastmetrik und getrennte synthetische Phasen-/Populationskontrollen')
    # Neue Tests fuer die absolute Sichtbarkeit und die Entartung der alten Metrik.
    close(curve_error(target, target), 0.0)
    close(curve_error([-x for x in target], target), 0.0)
    close(curve_error([0.0, 0.0, 0.0], [1.0, 0.3, 0.4]), sqrt(0.125))
    null = [1.0] + [0.0] * 6
    close(metric(null, contrasts), metric([1.0] * 7, contrasts))
    close(metric(null, contrasts), rms(contrasts))
    shifted = [target[0]] + [x - 0.1 for x in target[1:]]
    close(metric(shifted, contrasts), 0.0)
    close(curve_error(shifted, target), 0.1)
    # Nur vollstaendige innere Tal-Gipfel-Paare werden gezaehlt.
    toy = [1.0, 0.7, 0.3, 0.4, 0.8, 0.6, 0.2, 0.5, 0.9, 0.7]
    pairs = revival_template(toy)
    assert len(pairs) == 2
    err, heights, records, extra = revival_measure(toy, pairs)
    close(err, 0.0)
    close(heights[0], 0.5)
    close(heights[1], 0.7)
    assert extra == 0 and records[0][:2] == (2, 4) and records[1][:2] == (6, 8)
    err, heights, records, extra = revival_measure([0.0] * len(toy), pairs)
    close(err, rms([0.5, 0.7]))
    assert heights == [0.0, 0.0] and records == [None, None] and extra == 0
    assert extrema([1.0, 0.2, 0.2, 0.8, 0.8, 0.4]) == [(1, -1), (3, 1)]
    assert extrema([1.0, 0.8, 0.6, 0.4]) == []
    assert revival_template([1.0, 0.2, 0.4, 0.6]) == []
    assert revival_measure([1.0, 0.5], [])[0] is None
    # Eine verschobene Wiederkehr innerhalb der vorgegebenen Fenster wird erkannt.
    moved = [1.0, 0.3, 0.4, 0.6, 0.8, 0.6, 0.2, 0.5, 0.9, 0.7]
    err, _, records, _ = revival_measure(moved, pairs)
    close(err, 0.0)
    assert records[0][:2] == (1, 4)
    assert curve_error(moved, toy) > 0.0
    print('TEST BESTANDEN  Direkter Kurvenfehler, Nullkurve und konstante Niveauverschiebung')
    print('TEST BESTANDEN  Tal-Gipfel-Zuordnung, Plateaus, fehlende und verschobene Wiederkehr')


def reference_controls(target):
    ref = target['reference']
    null = [1.0] + [0.0] * (len(ref) - 1)
    one = [1.0] * len(ref)
    null_score = scores(null, target)
    one_score = scores(one, target)
    close(null_score[3], rms(target['contrasts']))
    close(null_score[3], one_score[3])
    close(null_score[0], rms(ref[1:]))
    close(null_score[1], rms(target['sparse'][1:]))
    if target['pairs']:
        close(null_score[2], one_score[2])
        close(null_score[2], rms([p[2] for p in target['pairs']]))
    for error in scores(ref, target):
        if error is not None:
            close(error, 0.0)
    print('Quantenreferenz V bei t/pi=0..6', fmt([abs(x) for x in target['sparse']]))
    print('Quantenreferenz <sigma_x>', fmt(target['sparse']))
    print('Quantenreferenz alte Kontraste', fmt(target['contrasts']))
    print_revivals('Quantenreferenz', ref, target)
    print_scores('NULLKURVE V(0)=1, V(t>0)=0', null_score)
    print_scores('EINHEITSKURVE V(t)=1', one_score)
    print('Beide konstanten Verlaeufe fuer t>0 haben dieselben starren Kontraste.')
    print('Auch die Wiederkehrhoehe allein ignoriert eine konstante Niveauverschiebung.')
    print('TEST BESTANDEN  Referenz-Selbstvergleich und analytische Nullkurvenfehler')
    return null_score


def simulate(k, steps, seed, target, detailed):
    rng = Generator(seed)
    # Die kompakten Reihen werden je Start gesammelt. Vollstaendige
    # Trajektorien werden nach der Auswertung des jeweiligen Trios verworfen.
    data = [[[ ] for _ in RULES] for _ in CONTROLS]
    activity = [[0.0] * POINTS for _ in RULES]
    upper = [[0.0] * POINTS for _ in RULES]
    modulus = [[0.0] * POINTS for _ in RULES]
    elmean = [[0.0] * POINTS for _ in RULES]
    counts = ('attempts', 'allowed', 'frustrated', 'reflected', 'rotated',
              'high_prob', 'high_attempts')
    maxima = ('energy', 'jump', 'norm', 'probability', 'residual', 'el_change', 'surface_jump')
    totals = [{key: 0 for key in counts} for _ in RULES]
    worst = [{key: 0.0 for key in maxima} for _ in RULES]
    starts = []
    untouched = unknown = 0
    for _ in range(SAMPLES):
        initial = initialize(rng, k)
        fine = [rng.uniform() for _ in range(FINE * PERIODS)]
        if steps == FINE:
            uniforms = fine
        else:
            assert FINE == 2 * steps
            uniforms = []
            for i in range(0, len(fine), 2):
                minimum = min(fine[i], fine[i + 1])
                uniforms.append(minimum * (2.0 - minimum))
        trio = [trajectory(k, rule, initial, uniforms, steps) for rule in range(3)]
        assert trio[0]['first'] == trio[1]['first'] == trio[2]['first']
        close(trio[0]['initial_energy'], trio[1]['initial_energy'])
        close(trio[0]['initial_energy'], trio[2]['initial_energy'])
        starts.append(trio[0]['initial_energy'])
        if trio[0]['first'] == -1:
            untouched += 1
            assert trio[0]['obs'] == trio[1]['obs'] == trio[2]['obs']
        raw, phase, pop, amplitudes, missing = population_controls([[r] for r in trio])
        unknown += missing
        for dest, source in zip(data, (raw, phase, pop)):
            for rule in range(3):
                dest[rule].append(source[rule][0])
        for rule, result in enumerate(trio):
            for key in counts:
                totals[rule][key] += result[key]
            for key in maxima:
                worst[rule][key] = max(worst[rule][key], result[key])
            for i, state in enumerate(result['obs']):
                activity[rule][i] += state[3]
                upper[rule][i] += state[4]
                modulus[rule][i] += amplitudes[rule][0][i]
                elmean[rule][i] += result['electronic'][i]
    for family in (activity, upper, modulus, elmean):
        for row in family:
            for i in range(POINTS):
                row[i] /= SAMPLES
    curves = [[averages(rows) for rows in group] for group in data]
    errors = [[scores(xs, target) for xs in family] for family in curves]
    deltas = [differences(group[0], group[2]) for group in errors]
    half_target = make_target(target['reference'][::2], GRID // 2)
    half_errors = [scores(xs[::2], half_target) for xs in curves[0]]
    half_delta = differences(half_errors[0], half_errors[2])
    print('\nFSSH  K=%.4f E  dt=%.9g /omega_1  N=%d unabhaengige Spiegelpaare' %
          (k, PERIOD / steps, SAMPLES))
    ebar = mean(starts)
    var = fsum((x - ebar) ** 2 for x in starts) / (SAMPLES - 1)
    # E[a*r|q]=-K und Var(a*r|q)=z^2. Daher verschwindet die
    # Kovarianz mit der harmonischen Energie und E[z^2]=sum(g_i^2).
    theory_mean = 0.5 * sum(W) - k
    theory_var = fsum(w * w / 4.0 for w in W) + fsum(g * g for g in G)
    print('Anfangsenergie aktiv mit klassischer Nullpunktsenergie  Mittel %.8f E  Theorie %.8f E' %
          (ebar, theory_mean))
    print('Anfangsvarianz %.8f E^2  Theorie %.8f E^2' % (var, theory_var))
    print('Anfangserwartungswert H_el fuer |+x> exakt %.8f E' % (-k))
    print('Ohne frustrierten Versuch %d/%d  mit mindestens einem %d/%d' %
          (untouched, SAMPLES, SAMPLES - untouched, SAMPLES))
    print('TEST BESTANDEN  Gleiche Anfangsenergie, Zufallszahlen und erster frustrierter Versuch')
    print('TEST BESTANDEN  Identische Verlaeufe ohne frustrierten Versuch, sofern vorhanden')
    print('Kontrollwert  Pu=Pd=0.5 im symmetrisierten Ensemble zu jedem Messzeitpunkt')
    print('Kontrollwert  verschwindender Armmodulus in %d von %d gepaarten Zeitpunkten' %
          (unknown, SAMPLES * POINTS))
    for rule in range(3):
        total, maximum = totals[rule], worst[rule]
        assert total['attempts'] == total['allowed'] + total['frustrated']
        if rule == 0:
            assert total['reflected'] == total['frustrated']
        if rule == 1:
            assert total['rotated'] == total['reflected'] == 0
        if rule == 2:
            assert total['rotated'] + total['reflected'] == total['frustrated']
        xs = curves[0][rule]
        assert len(xs) == POINTS
        assert all(abs(x) <= 1.0 + 2.0e-8 for x in xs)
        close(xs[0], 1.0)
        close(elmean[rule][0], -k)
        print(RULES[rule])
        print('  Versuche %d  erlaubt %d  frustriert %d  reflektiert %d  rotiert %d' %
              tuple(total[key] for key in counts[:5]))
        print('  Versuchsrate %.8f omega_1  maximale Schrittwahrscheinlichkeit %.8f' %
              (total['attempts'] / (SAMPLES * PERIODS * PERIOD), maximum['probability']))
        print('  Schritte mit p_hop>=0.1  %d/%d  davon realisierte Versuche %d' %
              (total['high_prob'], SAMPLES * steps * PERIODS, total['high_attempts']))
        print('  max Energiedrift %.3g E  max Sprungfehler %.3g E  max Normfehler %.3g' %
              (maximum['energy'], maximum['jump'], maximum['norm']))
        print('  max Residuum diskreter Gradient %.3g' % maximum['residual'])
        print('  max Aenderung aktiver Flaechenenergie bei erlaubtem Sprung %.9f E' %
              maximum['surface_jump'])
        print('  max |H_el(t)-H_el(0)| pro Amplitudentrajektorie %.9f E' % maximum['el_change'])
        print('  max |Mittel H_el(t)-Mittel H_el(0)| %.9f E' %
              max(abs(x + k) for x in elmean[rule]))
        print('  Mittel H_el einschliesslich Kopplung [E] bei t/pi=0..6', fmt(elmean[rule][::STRIDE]))
        print('  V bei t/pi=0..6', fmt([abs(x) for x in xs[::STRIDE]]))
        print('  Vorzeichenbehaftetes <sigma_x>', fmt(xs[::STRIDE]))
        print('  Drei alte Kontraste', fmt(contrast_curve(xs[::STRIDE])))
        for control, family in zip(CONTROLS, errors):
            print_scores('  ' + control, family[rule])
        print_revivals(RULES[rule], xs, target)
        print_scores('  Messraster 32/Periode', half_errors[rule])
        print('  Anteil obere aktive Flaeche', fmt(activity[rule][::STRIDE]))
        print('  Elektronische obere adiabatische Population', fmt(upper[rule][::STRIDE]))
        gap = [a - b for a, b in zip(activity[rule], upper[rule])]
        print('  Aktiv minus elektronisch bei 6pi %.9f  max Betrag %.9f  RMS ab t>0 %.9f' %
              (gap[-1], max(abs(x) for x in gap), rms(gap[1:])))
        if detailed:
            print('  Mittlerer Armmodulus 2 sqrt(Pu Pd)', fmt(modulus[rule][::STRIDE]))
            print('  Sichtbarkeit mit gemeinsamen Moduli',
                  fmt([abs(x) for x in curves[1][rule][::STRIDE]]))
            print('  Sichtbarkeit mit gemeinsamen Phasen',
                  fmt([abs(x) for x in curves[2][rule][::STRIDE]]))
    print('TEST BESTANDEN  Ereignisbilanzen, Impulsenergie, Gesamtenergie und Blochnorm')
    print('Delta jeweils Fehler Reflexion minus Fehler Pi-FSSH')
    for control, delta in zip(CONTROLS, deltas):
        print_scores('  ' + control, delta)
    print_scores('  Delta bei 32 Messpunkten pro Periode', half_delta)
    print('Referenzpaare bei 32 und 64 Messpunkten pro Periode %d %d' %
          (len(half_target['pairs']), len(target['pairs'])))
    for control, family in zip(CONTROLS, curves):
        ref = target['reference']
        for other in (0, 1):
            worse = sum(abs(abs(p) - abs(q)) > abs(abs(r) - abs(q))
                        for p, r, q in zip(family[2][1:], family[other][1:], ref[1:]))
            lower = sum(abs(p) < abs(r) for p, r in zip(family[2][1:], family[other][1:]))
            sparse_worse = sum(abs(abs(p) - abs(q)) > abs(abs(r) - abs(q))
                               for p, r, q in zip(family[2][STRIDE::STRIDE],
                                                  family[other][STRIDE::STRIDE],
                                                  ref[STRIDE::STRIDE]))
            print('  %s gegen %s  Pi groesserer Absolutfehler %d/%d, starr %d/6, kleinere V %d/%d' %
                  (control, RULES[other], worse, POINTS - 1, sparse_worse, lower, POINTS - 1))
    null_score = scores([1.0] + [0.0] * (POINTS - 1), target)
    for rule in range(3):
        print('  %s  alter Kontrastfehler minus Nullkurvenfehler %+.9f' %
              (RULES[rule], errors[0][rule][3] - null_score[3]))
    if errors[0][0][1] > 0.0:
        print('  Relative Aenderung RMSE_V_sechs Pi gegen Reflexion %+.5f Prozent' %
              (100.0 * (errors[0][2][1] / errors[0][0][1] - 1.0)))
    report = {'deltas': deltas, 'errors': errors, 'curves': curves[0],
              'half_delta': half_delta, 'exposed': SAMPLES - untouched,
              'rotations': totals[2]['rotated'], 'reflections': totals[2]['reflected'],
              'max_probability': max(w['probability'] for w in worst),
              'max_el_change': max(w['el_change'] for w in worst),
              'max_surface_jump': max(w['surface_jump'] for w in worst)}
    if detailed:
        print('Gepaarte 95-Prozent-Perzentilintervalle aus %d Bootstrap-Stichproben' % BOOT)
        intervals = []
        for control, group in zip(CONTROLS, data):
            ci = paired_intervals(group[0], group[2], target, seed + 1001)
            intervals.append(ci)
            for name, interval in zip(METRICS, ci):
                if interval is None:
                    print('  %s  Delta %s  nicht definiert' % (control, name))
                else:
                    print('  %s  Delta %s  [%.9f, %.9f]' %
                          (control, name, interval[0], interval[1]))
        report['ci'] = intervals
        print('Intervalle erfassen Stichprobenstreuung. Modellfehler und Schrittfehler bleiben separat.')
        print('Die Extrema-Zuordnung ist nicht glatt. Ihre Bootstrap-Intervalle sind explorativ.')
    return report


def direction(coarse, fine, control, index):
    # Sensitivitaetspruefung mit dem Betrag der Schrittverschiebung.
    # Diese Verschiebung ist keine rigorose Schranke des Integrationsfehlers.
    a = coarse['deltas'][control][index]
    b = fine['deltas'][control][index]
    ci = fine['ci'][control][index]
    if a is None or b is None or ci is None:
        return 'nicht_definiert'
    shift = abs(b - a)
    if a > 0.0 and ci[0] > shift:
        return 'kleinerer_Pi_Fehler'
    if a < 0.0 and ci[1] < -shift:
        return 'groesserer_Pi_Fehler'
    return 'unklar'


def assess(k, coarse, fine):
    print('\nZEITSCHRITTKONTROLLE  K=%.4f E' % k)
    max_shift = max(abs(x - y) for a, b in zip(coarse['curves'], fine['curves'])
                    for x, y in zip(a, b))
    print('max Delta <sigma_x> %.9f' % max_shift)
    for c, control in enumerate(CONTROLS):
        for j, name in enumerate(METRICS):
            a = coarse['deltas'][c][j]
            b = fine['deltas'][c][j]
            shift = None if a is None or b is None else abs(a - b)
            print('  %s  %s  Schrittverschiebung %s  %s' %
                  (control, name, number(shift), direction(coarse, fine, c, j)))
    print('Differenzen enthalten auch stochastische Abweichungen der Sprungzeiten.')
    print('Maximales p_hop grob %.8f  fein %.8f' %
          (coarse['max_probability'], fine['max_probability']))
    if fine['max_probability'] >= 0.1:
        print('EINSCHRAENKUNG  Das feine Raster erfuellt p_hop deutlich unter 0.1 nicht.')
        print('Mehrfachereignisse und Sprungzeiten koennen verzerrt sein. Keine FSSH-Konvergenzbehauptung.')
    if fine['exposed'] == 0 or fine['rotations'] == 0:
        print('NICHT IDENTIFIZIERBAR  Keine wirksame Abweichung von der Reflexionsregel.')
        return 'nicht_identifizierbar'
    if fine['reflections'] == 0:
        print('EINSCHRAENKUNG  Die Pi-Regel benutzte nur den Rotationszweig.')
    dense = direction(coarse, fine, 0, 0)
    sparse = direction(coarse, fine, 0, 1)
    revival = direction(coarse, fine, 0, 2)
    phase_dense = direction(coarse, fine, 1, 0)
    phase_revival = direction(coarse, fine, 1, 2)
    old = direction(coarse, fine, 0, 3)
    if old == 'kleinerer_Pi_Fehler' and dense == 'groesserer_Pi_Fehler':
        print('METRIKARTEFAKT  Kleinerer starrer Kontrastfehler bei groesserem direktem Kurvenfehler.')
    if fine['max_el_change'] > 1.0e-8 or fine['max_surface_jump'] > 1.0e-8:
        print('ENERGIEBEDINGUNG  Eine zeitlich feste elektronische Teilenergie ist hier nicht realisiert.')
    print('Direkte Sichtbarkeit dicht', dense, 'sechs Zeitpunkte', sparse)
    print('Tatsaechliche Tal-Gipfel-Hoehen', revival)
    print('Gleiche Moduli  direkte Sichtbarkeit', phase_dense, 'Wiederkehr', phase_revival)
    # Eine bessere reine Kontrastzahl reicht fuer keinen positiven Befund.
    # Ein stabil groesserer direkter Fehler widerlegt die gemeinsame Forderung
    # genauerer zeitabhaengiger Sichtbarkeit und genauerer Wiederkehr im Test.
    # Eine eventuell bessere einzelne Wiederkehrmetrik bleibt separat sichtbar.
    if dense == 'groesserer_Pi_Fehler' and sparse == 'groesserer_Pi_Fehler':
        if revival == 'kleinerer_Pi_Fehler':
            print('TEILBEFUND  Kleinere Hoehenfehler gehen mit schlechterer absoluter Sichtbarkeit einher.')
        print('GEGENBEISPIEL  Die gemeinsame Genauigkeitsforderung scheitert im getesteten Amplituden-FSSH.')
        return 'Gegenbeispiel_Amplituden_FSSH'
    if (dense == 'kleinerer_Pi_Fehler' and revival == 'kleinerer_Pi_Fehler'
            and phase_dense == 'kleinerer_Pi_Fehler' and phase_revival == 'kleinerer_Pi_Fehler'):
        print('TEILBEFUND  Beide Fehler sinken auch mit gleichen Moduli. Energie und Regime separat pruefen.')
        return 'beide_Metriken_kleiner_im_Zusatzmodell'
    print('KEIN EINDEUTIGER GEMEINSAMER BEFUND  Die Einzelmetriken und ihre Unsicherheit bleiben getrennt.')
    return 'uneindeutig'


def main():
    assert COARSE % GRID == FINE % GRID == 0
    assert GRID % 4 == 0 and FINE == 2 * COARSE
    assert POINTS == 193 and len(TIMES) == 7
    print('SCIENCE MINESWEEPER  Sichtbarkeit  einzige numerische Revision')
    print('Quellabstract arXiv:2612.31457v1  kopplungsabhaengige Kohaerenzrotation oder Reflexion.')
    print('Zielabstract arXiv:2612.41205v1  Interferenzausloeschung und statisches Gate.')
    print('QUELLENGRENZE  Die Detailgleichungen und die konkrete Schaltschwelle lassen sich anhand')
    print('der Abstracts im Wortlaut nicht unabhaengig verifizieren. Keine eigene Volltextpruefung.')
    print('Die verwendete Schaltschwelle und Pi-Drehung sind uebernommene Modellannahmen.')
    print('Eigene Parameter und Modellrechnungen. Keine experimentellen Daten oder Neuheitsbehauptung.')
    print('Seed %d  hbar=m=J=omega_1=1  T=0  omega=%s  g=%s' %
          (SEED, str(W), str(G)))
    print('Energieeinheit E=hbar*omega_1  Zeiteinheit 1/omega_1  Impuls in sqrt(m*E)')
    print('Sichtbarkeit, Population, Kontrast und deren RMSE sind dimensionslos.')
    print('Schwache dimensionslose Einzelkopplungen g_i/omega_i', fmt([g / w for g, w in zip(G, W)]))
    print('REVISION  Dynamik und Seeds unveraendert. Zusaetzliche Auswertung auf dichtem Messraster.')
    print('Zielmetrik RMSE_V_dicht ueber alle %d positiven Messzeiten bis 6pi.' % (POINTS - 1))
    print('RMSE_V_sechs ueber t/pi=1..6 stellt den direkten Vergleich mit V1 her.')
    print('RMSE_Revival verwendet lokale Tal-Gipfel-Differenzen vollstaendiger innerer Referenzpaare.')
    print('Referenzextrema bestimmen disjunkte Zeitfenster. Fehlender positiver Wiederanstieg ergibt A=0.')
    print('Messraster 64 und 32 Punkte je Periode. Keine Glattung oder nachtraegliche Zeitoptimierung.')
    print('Alte Diagnose C_j=V(2j*pi)-V((2j-1)*pi) kann konstante Niveaufehler nicht erfassen.')
    print('V=2|rho_ud|=|Mittel sigma_x| bei Pu=Pd=1/2. Positives Delta bedeutet kleineren Pi-Fehler.')
    print('Hopping-Hamiltonoperator, Seed und Startbedingungen sind je Vergleich identisch.')
    print('Realisierte Sprungraten duerfen infolge der Ereignisregel voneinander abweichen.')
    print('REICHWEITE  Ausschliesslich unkorrigiertes Amplituden-FSSH mit Wigner-Stichprobe.')
    print('Kein MASH, kein gemischter Aktivflaechen-Schaetzer und keine Dekohärenzkorrektur.')
    test_rng()
    metric_tests()
    inferred = spectral_experiment()
    print('\nVERSUCH B  Zweiarmdynamik und Referenz bei reiner Dephasierung')
    pure = pure_dephasing_test(inferred)
    event_tests()
    symmetry_test()
    outcomes = []
    for index, k in enumerate(K_VALUES):
        print('\nZUSATZMODELL  Direkter Armtransfer K=%.4f E, kein Gate des Diamanten' % k)
        reference = reference_test(k)
        close(reference[0], 1.0)
        target = make_target(reference)
        reference_controls(target)
        print('Abstand zur reinen Dephasierung  max |V_K-V_0| %.9f' %
              max(abs(abs(a) - abs(b)) for a, b in zip(reference, pure)))
        seed = SEED + 10000 * (index + 1)
        coarse = simulate(k, COARSE, seed, target, False)
        fine = simulate(k, FINE, seed, target, True)
        outcomes.append(assess(k, coarse, fine))
    print('\nGESAMTAUSWERTUNG')
    for k, outcome in zip(K_VALUES, outcomes):
        print('K=%.4f E  %s' % (k, outcome))
    if 'Gegenbeispiel_Amplituden_FSSH' in outcomes:
        print('FALSIFIED  Gemeinsame Genauigkeitsforderung im getesteten unkorrigierten Amplituden-FSSH.')
        print('Die Widerlegung betrifft diese numerische Realisierung und die hier angegebenen Parameter.')
    else:
        print('Kein stabiles Gegenbeispiel nach dem direkten zweifachen Kurvenkriterium identifiziert.')
    print('Bei K=0 fehlen in der festen Armbasis die fuer die Schaltregel erforderlichen Spruenge.')
    print('Das statische Gate und die Transferstruktur bestimmen den lokalen Spektralzugang.')
    print('Eine elektronische Kohaerenzrotation hebt die Gate-aus-Blindheit nicht physikalisch auf.')
    print('Die Sichtbarkeit bei K>0 ist eine andere Observable als die rekonstruierte reine Dephasierung.')
    print('Die aktive klassische Gesamtenergie und die elektronische Teilenergie sind getrennte Groessen.')
    print('Identische Anfangspraeparation allein erfuellt keine zeitlich feste elektronische Anregungsenergie.')
    print('Die interne Populationsabweichung begrenzt die Interpretation des Amplitudenschaetzers.')
    print('Hohe Einzelschrittwahrscheinlichkeiten begrenzen die Aussage ueber die kontinuierliche Dynamik.')
    print('Die Vergleiche sind explorativ, ohne Mehrfachtestkorrektur und ohne Aussage ueber MASH.')
    print('Die Rechnungen widerlegen weder die Ausgangsarbeiten noch jede denkbare alternative Realisierung.')
    print('ALLE NUMERISCHEN KONSISTENZTESTS BESTANDEN')


if __name__ == '__main__':
    main()
