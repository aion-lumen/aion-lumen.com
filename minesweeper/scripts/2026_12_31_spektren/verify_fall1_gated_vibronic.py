"""Revision des numerischen Tests für einen synthetischen Zweiweg-Interferometer.

Einheiten: hbar=J=omega_bare=1, dimensionslose Oszillatorkoordinaten, T=0.
Keine Molekülparameter, Messdaten oder externen Datenquellen.

Änderungen gegenüber V1:
- M4 und M6 des jeweiligen Gate-off-Spektrums kalibrieren das harmonische
  Vorwärtsmodell. M7(0) liefert den Offset. Keine Transferdaten im Fit.
- Kontinuierliche Korrelation ohne Klassenzuordnung, vollständige Nullkontrolle.
- Separate Bewertung von konstruktivem Transfer und Interferenzkontrast.
- Explizite Grenzen des Einzelmoments bei Fensterung, Rauschen, mehreren
  Frequenzen, Bindungsasymmetrie und Donorkopplung. Kein Vollspektrum-Fit.
- Die ursprüngliche unkalibrierte Prognose bleibt als Vergleich erhalten.
  Ihr Erfolg ist eine zu prüfende Hypothese und keine Rechenassertion.
- Für die Dynamik werden lokale Eigenzustände und eine Chebyshev-Entwicklung
  verwendet. Basis- und Zeitverfeinerung sowie ein unabhängiger Taylor-Test
  kontrollieren die numerische Rechnung.

Für |rho|<1 gilt Fu=q1, Fd=rho*q1+sqrt(1-rho**2)*q2 mit unabhängigen
identischen Oszillatoren. Beide lokalen Zweipunktspektren stimmen überein.
Bei lambda>0 können höhere lokale Momente von der Mischung abhängen.
Die exakt anharmonische unabhängige Kontrolle kopiert deshalb die komplette
lokale Kraft des zweiten Arms auf unabhängige Oszillatoren. Für rho=0 ist
sie bereits das Zielsystem. Für |rho|=1 genügt eine gemeinsame Mode.
"""
from math import sqrt, ceil, hypot, copysign, fsum, isfinite
from functools import lru_cache
from random import Random

SEED = 261241205
G = 1.0
V = 1.5
TIMES = (0.5, 1.0, 1.5, 2.0)
LABELS = (-1.0, 0.0, 1.0)
RHOS = (-1.0, -0.4, 0.0, 0.4, 1.0)
CASES = ((0.0, 12), (0.01, 12), (0.5, 24))
STATS = {'norm': 0.0, 'ground': 0.0, 'off': 0.0,
         'low': 0.0, 'inversion': 0.0, 'drift': 0.0,
         'model_drift': 0.0, 'null_drift': 0.0}


def close(a, b, tol=1e-9):
    if not abs(a-b) <= tol:
        raise AssertionError((a, b, tol))


def record(key, value):
    if not isfinite(value):
        raise AssertionError((key, value))
    STATS[key] = max(STATS[key], abs(value))


def dot(a, b):
    return fsum(x*y for x, y in zip(a, b))


def apply(rows, x):
    return [sum(c*x[j] for j, c in row) for row in rows]


def real_apply(rows, x):
    return [fsum(c*x[j] for j, c in row) for row in rows]


def error(a, b):
    if len(a) != len(b) or not a:
        raise ValueError('Unvereinbare Zeitreihen')
    return fsum(abs(x-y) for x, y in zip(a, b))/len(a)


def maximum_change(a, b):
    return max(abs(x-y) for x, y in zip(a, b))


def eigen(matrix):
    # Zyklisches Jacobi-Verfahren. Eigenvektoren stehen zeilenweise in vec.
    n = len(matrix)
    a = [list(row) for row in matrix]
    vec = [[float(i == j) for j in range(n)] for i in range(n)]
    for sweep in range(100):
        largest = 0.0
        for p in range(n-1):
            ap = a[p]
            for q in range(p+1, n):
                b = ap[q]
                largest = max(largest, abs(b))
                if abs(b) <= 2e-16:
                    continue
                aq = a[q]
                d = (aq[q]-ap[p])*0.5
                t = b/(d+copysign(hypot(d, b), d))
                c = 1.0/sqrt(1.0+t*t)
                s = t*c
                ap[p] -= t*b
                aq[q] += t*b
                ap[q] = aq[p] = 0.0
                for k in range(n):
                    if k != p and k != q:
                        x, y = ap[k], aq[k]
                        ap[k] = a[k][p] = c*x-s*y
                        aq[k] = a[k][q] = s*x+c*y
                vp, vq = vec[p], vec[q]
                for k in range(n):
                    x, y = vp[k], vq[k]
                    vp[k] = c*x-s*y
                    vq[k] = s*x+c*y
        if largest <= 3e-16:
            break
    else:
        raise ArithmeticError('Jacobi-Diagonalisierung nicht konvergiert')
    order = sorted(range(n), key=lambda i: a[i][i])
    values = tuple(a[i][i] for i in order)
    vectors = tuple(tuple(vec[i]) for i in order)
    for e, x in zip(values, vectors):
        close(dot(x, x), 1.0, 2e-12)
        residual = max(abs(dot(row, x)-e*y)
                       for row, y in zip(matrix, x))
        close(residual, 0.0, 2e-10*max(1.0, abs(e)))
    return values, vectors


@lru_cache(None)
def oscillator(n, lam):
    # q^4 wird vor der Projektion multipliziert, wie in V1.
    q = [[sqrt(max(i, j)/2.0) if abs(i-j) == 1 else 0.0
          for j in range(n+4)] for i in range(n+4)]
    qq = [[dot(x, y) for y in q] for x in q[:n]]
    h = [[lam*dot(x, y)+(i+0.5 if i == j else 0.0)
          for j, y in enumerate(qq)] for i, x in enumerate(qq)]
    if lam == 0.0:
        return (tuple(float(i) for i in range(n)),
                tuple(tuple(row[:n]) for row in q[:n]))
    # Getrennte Paritätsblöcke erhalten exakte Nullen der ungeraden Kraft.
    pairs = []
    for start in (0, 1):
        indices = list(range(start, n, 2))
        block = [[h[i][j] for j in indices] for i in indices]
        values, vectors = eigen(block)
        for e, v in zip(values, vectors):
            x = [0.0]*n
            for i, z in zip(indices, v):
                x[i] = z
            pairs.append((e, start, x))
    pairs.sort(key=lambda p: p[0])
    e0, parity, ground = pairs[0]
    close(parity, 0)
    close(dot(ground, ground), 1.0, 1e-12)
    for i, row in enumerate(h):
        residual = dot(row, ground)-e0*ground[i]
        record('ground', residual)
        close(residual, 0.0, 1e-12)
    energies = tuple(p[0]-e0 for p in pairs)
    qx = [[dot(row[:n], x) for row in q[:n]] for _, _, x in pairs]
    force = [[0.0]*n for _ in pairs]
    for i, (_, pi, x) in enumerate(pairs):
        for j in range(i):
            if pi != pairs[j][1]:
                force[i][j] = force[j][i] = dot(x, qx[j])
    close(dot(force[0], force[0]), dot(qx[0], qx[0]), 2e-12)
    return energies, tuple(tuple(row) for row in force)


def truncate(mode, k):
    e, q = mode
    return e[:k], tuple(row[:k] for row in q[:k])


def harmonic(n, omega):
    e, q = oscillator(n, 0.0)
    return tuple(omega*a for a in e), q


def local_diagnostics(mode):
    e, q = mode
    v = dot(q[0], q[0])
    q2 = [dot(row, q[0]) for row in q]
    fourth = dot(q2, q2)
    return v, e[1], q[0][1]**2/v, fourth/(v*v)-3.0


def basis_states(sizes, total=None):
    result = []

    def add(prefix, k, left):
        if k == len(sizes):
            result.append(prefix)
            return
        limit = sizes[k] if left is None else min(sizes[k], left+1)
        for i in range(limit):
            add(prefix+(i,), k+1, None if left is None else left-i)

    add((), 0, total)
    return result


def system(modes, fu, fd, gate=0.0, sign=-1, eps=0.0, donor=None,
           total=None):
    # Reihenfolge D,u,d,A. d-A trägt sign*(1+eps). D kann ebenfalls koppeln.
    d = len(modes)
    zeros = (0.0,)*d
    if donor is None:
        donor = zeros
    if not (len(fu) == len(fd) == len(donor) == d):
        raise ValueError('Kraftdimension')
    fields = (donor, fu, fd, zeros)
    states = basis_states(tuple(len(m[0]) for m in modes), total)
    index = {s: i for i, s in enumerate(states)}
    m = len(states)
    b = sign*(1.0+eps)
    bonds = (((1, 1.0), (2, 1.0)), ((0, 1.0), (3, 1.0)),
             ((0, 1.0), (3, b)), ((1, 1.0), (2, b)))
    energies = [fsum(mode[0][i] for mode, i in zip(modes, state))
                for state in states]
    transitions = []
    for k, mode in enumerate(modes):
        cols = []
        for state in states:
            row = []
            for j, a in enumerate(mode[1][state[k]]):
                if a:
                    target = index.get(state[:k]+(j,)+state[k+1:])
                    if target is not None:
                        row.append((target, a))
            cols.append(row)
        transitions.append(cols)
    rows = []
    for s, field in enumerate(fields):
        base = s*m
        active = [(k, f) for k, f in enumerate(field) if f]
        for i, energy in enumerate(energies):
            row = [(t*m+i, a) for t, a in bonds[s]]
            diagonal = energy+(gate if s == 3 else 0.0)
            if diagonal:
                row.append((base+i, diagonal))
            for k, f in active:
                row.extend((base+j, f*a) for j, a in transitions[k][i])
            rows.append(tuple(row))
    return rows


def initial(rows):
    return [1.0]+[0.0]*(len(rows)-1)


def moments(rows):
    # M_k=<D,0|H^k|D,0>, maximal fünf Anwendungen je Seite.
    x = initial(rows)
    out = []
    for _ in range(5):
        y = real_apply(rows, x)
        out.extend((dot(x, y), dot(y, y)))
        x = y
    return tuple(out)


def physical_rho(r):
    if not isfinite(r) or abs(r) > 1.0+1e-8:
        raise ValueError('Unphysikalische Korrelation')
    return min(1.0, max(-1.0, r))


def pair(mode, r, g=G, independent=False):
    r = physical_rho(r)
    if abs(r) == 1.0:
        if independent:
            return (mode, mode), (g, 0.0), (0.0, r*g)
        return (mode,), (g,), (r*g,)
    h = g*sqrt(max(0.0, 1.0-r*r))
    if independent and r != 0.0:
        return (mode,)*3, (g, 0.0, 0.0), (0.0, r*g, h)
    return (mode, mode), (g, 0.0), (r*g, h)


def pair_moments(mode, r, gate, g=G, eps=0.0, gd=0.0):
    modes, fu, fd = pair(mode, r, g)
    donor = (gd,)+(0.0,)*(len(modes)-1)
    return moments(system(modes, fu, fd, gate, -1, eps, donor))


def infer(m7, local_m7, variance, gate):
    # H^3|D,0> hat auf A die Amplitude (Fu-Fd)|0> im idealen Käfig.
    # Der Gate-Beitrag ist deshalb 2*V*Var(F)*(1-rho).
    if gate == 0.0 or variance <= 0.0:
        raise ValueError('Keine Empfindlichkeit auf normierte Kovarianz')
    return 1.0-(m7-local_m7)/(2.0*gate*variance)


def calibration(off):
    # M4=4+2*s. Im harmonischen Ersatzmodell gilt
    # M6=8+12*s+6*s^2+2*s*omega_eff^2, s=Var(F).
    # Bei Anharmonizität ist omega_eff ein Momentenparameter, keine
    # Behauptung über die exakte Energielücke oder Gauß-Eigenschaft.
    s = (off[3]-4.0)/2.0
    if s <= 0.0:
        raise ValueError('Nichtpositive lokale Varianz')
    w2 = (off[5]-8.0-12.0*s-6.0*s*s)/(2.0*s)
    if w2 <= 0.0:
        raise ValueError('Kein reelles harmonisches Ersatzmodell')
    return s, sqrt(w2), sqrt(2.0*s)


def bessel_coefficients(z):
    # Miller-Rückwärtsrekursion, normiert durch J0+2*Summe J_2k=1.
    # Sicherheitsreserve jenseits der Übergangszone j~z.
    if z == 0.0:
        return (1.0,)
    last = int(ceil(z+14.0*(z+1.0)**(1.0/3.0)+24.0))
    a = [0.0]*(last+2)
    a[last] = 1.0
    for j in range(last, 0, -1):
        a[j-1] = 2.0*j*a[j]/z-a[j+1]
        if abs(a[j-1]) > 1e150:
            for k in range(j-1, last+2):
                a[k] *= 1e-150
    norm = a[0]+2.0*fsum(a[2:last+1:2])
    out = [a[0]/norm]
    phases = (1.0, -1j, -1.0, 1j)
    out.extend(2.0*phases[j % 4]*a[j]/norm for j in range(1, last+1))
    while len(out) > 2 and abs(out[-1]) < 2e-18:
        out.pop()
    return tuple(out)


def scale_rows(rows):
    # Gershgorin-Intervall enthält das gesamte endliche Spektrum.
    lo, hi = float('inf'), -float('inf')
    for i, row in enumerate(rows):
        diag = fsum(a for j, a in row if j == i)
        rad = fsum(abs(a) for j, a in row if j != i)
        lo, hi = min(lo, diag-rad), max(hi, diag+rad)
    center = (lo+hi)*0.5
    radius = (hi-lo)*0.5*(1.0+1e-13)
    if radius <= 0.0:
        raise ValueError('Leeres Spektralintervall')
    scaled = []
    for i, row in enumerate(rows):
        diag = -center
        out = []
        for j, a in row:
            if i == j:
                diag += a
            else:
                out.append((j, a/radius))
        if diag:
            out.append((i, diag/radius))
        scaled.append(tuple(out))
    return scaled, radius


def chebyshev_block(rows, radius, x, times):
    # Die gemeinsame Phase exp(-i*center*t) fällt aus allen Populationen.
    coeff = [bessel_coefficients(radius*t) for t in times]
    result = [[c[0]*a for a in x] for c in coeff]
    previous = x
    current = apply(rows, x)
    degree = max(len(c) for c in coeff)-1
    for j in range(1, degree+1):
        for k, c in enumerate(coeff):
            if j < len(c):
                z = c[j]
                result[k] = [a+z*b for a, b in zip(result[k], current)]
        if j < degree:
            following = [2.0*a-b for a, b in zip(apply(rows, current), previous)]
            previous, current = current, following
    return result


def acceptor(x):
    norm = fsum(abs(a)**2 for a in x)
    record('norm', norm-1.0)
    close(norm, 1.0, 1e-9)
    value = fsum(abs(a)**2 for a in x[3*len(x)//4:])
    if not -1e-12 <= value <= 1.0+1e-9:
        raise AssertionError(('Population', value))
    return value


def populations(rows, refine=1):
    scaled, radius = scale_rows(rows)
    x = initial(rows)
    out = []
    if refine not in (1, 2):
        raise ValueError('Zeitverfeinerung')
    # Ein Block bis t=2 oder zwei unabhängige Entwicklungen über je 1.
    times = TIMES[:len(TIMES)//refine]
    for _ in range(refine):
        states = chebyshev_block(scaled, radius, x, times)
        out.extend(acceptor(y) for y in states)
        x = states[-1]
    return tuple(out)


def taylor_reference(rows, refine=1):
    # Unabhängige Propagation wie V1, Grad 22 und ||dt H||_inf <= 1.5.
    bound = max(fsum(abs(a) for _, a in row) for row in rows)
    steps = refine*ceil(0.5*bound/1.5)
    x = initial(rows)
    out = []
    for _ in TIMES:
        for _ in range(steps):
            term = x
            for j in range(1, 23):
                z = -0.5j/(steps*j)
                term = [z*a for a in apply(rows, term)]
                x = [a+b for a, b in zip(x, term)]
            close(fsum(abs(a)**2 for a in x), 1.0, 1e-9)
        out.append(acceptor(x))
    return tuple(out)


def dynamics(spec, refine=1, total=None, eps=0.0, gd=0.0):
    modes, fu, fd = spec
    donor = (gd,)+(0.0,)*(len(modes)-1)
    p, b = [populations(system(modes, fu, fd, 0.0, sign, eps, donor, total),
                        refine) for sign in (1, -1)]
    return p, b, tuple(a-c for a, c in zip(p, b))


def series_change(a, b):
    return max(maximum_change(x, y) for x, y in zip(a, b))


def scores(y, prediction):
    return error(y[2], prediction[2]), error(y[0], prediction[0])


def format_series(x):
    return ' '.join('%.9f' % a for a in x)


@lru_cache(None)
def truth(n, lam, r, refine=1, independent=False):
    mode = oscillator(n, lam)
    # Die starken Zweimodenfälle erhalten eine kontrollierte niedrige
    # Energiebasis. Die ursprünglichen gemeinsamen Einmodenfälle verwenden
    # alle N Eigenzustände. Drei Moden werden nach Gesamtanregung begrenzt.
    three = independent and 0.0 < abs(r) < 1.0
    if lam == 0.5 and (abs(r) < 1.0 or independent):
        mode = truncate(mode, 12 if refine == 1 else 16)
    total = (11 if refine == 1 else 15) if three else None
    return dynamics(pair(mode, r, independent=independent), refine, total)


@lru_cache(None)
def prediction(omega, g, rho, fine=False):
    # Die Korrelation wird kontinuierlich eingesetzt. Nur Rundungsüberläufe
    # knapp ausserhalb des physikalischen Intervalls werden begrenzt.
    rho = physical_rho(rho)
    n = 16 if fine else 12
    mode = harmonic(n, omega)
    return dynamics(pair(mode, rho, g), 2 if fine else 1)


def independent_reference(n, lam, r, fine=False):
    nn = n+4 if fine else n
    refine = 2 if fine else 1
    if lam == 0.0 or r == 0.0 or abs(r) == 1.0:
        return truth(nn, lam, 0.0, refine)
    return truth(nn, lam, r, refine, True)


def algebra_and_taylor_tests():
    bare = pair_moments(oscillator(6, 0.0), 1.0, V, 0.0)[6]
    close(bare, 0.0)
    for gate, var in ((0.0, 0.5), (V, 0.0)):
        try:
            infer(0.0, 0.0, var, gate)
        except ValueError:
            continue
        raise AssertionError('Entartete Inversion akzeptiert')
    print('KONTROLLE kraftfreies M7(V)=%.12g' % bare)
    maximum = 0.0
    for r in LABELS:
        spec = pair(oscillator(8, 0.0), r)
        for sign in (1, -1):
            rows = system(*spec, sign=sign)
            a = populations(rows)
            b = taylor_reference(rows, 2)
            delta = maximum_change(a, b)
            close(delta, 0.0, 2e-10)
            maximum = max(maximum, delta)
    print('TEST OK Entartung, kraftfreie Referenz, Taylor22 gegen Chebyshev',
          'max_delta=%.3g' % maximum)
    return bare


def off_reference(mode, r):
    # Bei V=0 trennen (D+A)/sqrt(2) und (D-A)/sqrt(2) die Arme.
    # Für gemischte anharmonische Kräfte müssen die beiden vollständigen
    # lokalen Marginalen einzeln berücksichtigt werden.
    left = pair_moments(mode, 1.0, 0.0)
    if r in LABELS:
        return left
    modes, fu, fd = pair(mode, r)
    right = moments(system(modes, fd, fd, 0.0, -1))
    return tuple(0.5*(a+b) for a, b in zip(left, right))


def check_moments(mode, lam, r, bare):
    off = pair_moments(mode, r, 0.0)
    ref = off_reference(mode, r)
    for i, (a, b) in enumerate(zip(off, ref), 1):
        record('off', a-b)
        # Die ursprünglichen drei Fälle behalten die absolute V1-Toleranz.
        # Sehr hohe Momente der zusätzlichen gemischten Kräfte erhalten
        # zusätzlich eine Schranke für Summationsrundung.
        tol = 1e-6 if r in LABELS else 1e-6+5e-14*abs(b)
        close(a, b, tol)
    obs = pair_moments(mode, r, V)
    rev = pair_moments(mode, r, -V)
    # Alle Gate-Beiträge unterhalb der siebten Ordnung verschwinden.
    for a, b, c in zip(off[:6], obs[:6], rev[:6]):
        record('low', max(abs(a-b), abs(a-c)))
        close(a, b)
        close(a, c)
    if r in LABELS:
        gated_ref = pair_moments(mode, 1.0, V)
        for a, b in zip(gated_ref[:6], obs[:6]):
            close(a, b)
    close((obs[6]+rev[6])*0.5, off[6], 1e-9)
    s, w, g = calibration(off)
    # Direkte Badgrössen werden ausschliesslich als Kontrollwerte verwendet.
    var_direct = dot(mode[1][0], mode[1][0])
    close(s, var_direct, 2e-10)
    rho = infer(obs[6], off[6], s, V)
    reverse = infer(rev[6], off[6], s, -V)
    close(rho, r)
    close(reverse, r)
    record('inversion', max(abs(rho-r), abs(reverse-r)))
    close(obs[6]-off[6], 2.0*V*s*(1.0-r), 2e-9)
    # Vorwärtskontrolle der beiden kalibrierten harmonischen Momente.
    proxy = pair_moments(harmonic(8, w), 1.0, 0.0, g)
    close(proxy[3], off[3], 2e-10)
    close(proxy[5], off[5], 2e-9)
    if lam == 0.0:
        close(off[6], 16.0)
        close(s, 0.5)
        close(w, 1.0)
        close(g, 1.0)
        if r == -1.0:
            close(obs[6], 19.0)
            legacy = infer(obs[6], bare, s, V)
            close(legacy, 1.0-19.0/1.5)
            print('LEGACY rho_mit_kraftfreiem_Offset=%.9f M7_lokal=%.9f' %
                  (legacy, off[6]))
    return off, obs, rho, s, w, g


def main_experiment(bare):
    print('ZIELMETRIK MAE über vier Zeiten für C=P_A(+)-P_A(-).')
    print('SEKUNDÄRMETRIK MAE für P_A(+) allein. Alle Fehler dimensionslos.')
    print('GATE-MODELL und NULL-MODELL teilen s, omega_eff und g_eff.')
    print('ANH_NULL verwendet die tatsächlichen lokalen anharmonischen Kräfte',
          'auf unabhängigen Bädern. Kein Transferwert kalibriert den Fit.')
    print('V1_GATE und V1_NULL verwenden omega=g=1 bei jeder Anharmonizität.')
    print('Die Nullhypothese rho=0 und die Vorzeichen werden ohne Snapping geprüft.')
    print('KONTROLLE harmonische V1-Kontraste')
    for r in LABELS:
        print('rho=%+.1f' % r, format_series(prediction(1.0, 1.0, r)[2]))
    weak_comparisons = []
    summary = []
    for lam, n in CASES:
        mode = oscillator(n, lam)
        direct, gap, fraction, excess = local_diagnostics(mode)
        print('BAD lambda=%.3f N=%d Var_direkt=%.10f Luecke=%.10f '
              'Gewicht_01=%.10f Exzess_q=%.10f' %
              (lam, n, direct, gap, fraction, excess))
        print('Spalten FIT lambda rho_wahr M4off M6off M7off M7on '
              'Var_fit omega_eff g_eff rho_fit rho_mit_Var0 rho_mit_Var0_Offset16')
        for r in RHOS:
            off, obs, rho, s, w, g = check_moments(mode, lam, r, bare)
            frozen_s = infer(obs[6], off[6], 0.5, V)
            frozen_all = infer(obs[6], 16.0, 0.5, V)
            print('FIT %.3f %+.2f %.9f %.9f %.9f %.9f %.9f %.9f %.9f '
                  '%+.9f %+.9f %+.9f' %
                  (lam, r, off[3], off[5], off[6], obs[6], s, w, g,
                   rho, frozen_s, frozen_all))
            # Die Predictions werden aus den Spektralgrössen erzeugt,
            # bevor die gehaltenen Transferwerte bewertet werden.
            gate_model = prediction(w, g, rho)
            zero_model = prediction(w, g, 0.0)
            old_gate = prediction(1.0, 1.0, rho)
            old_zero = prediction(1.0, 1.0, 0.0)
            fine_model = prediction(w, g, rho, True)
            fine_zero = prediction(w, g, 0.0, True)
            model_drift = max(series_change(gate_model, fine_model),
                              series_change(zero_model, fine_zero))
            record('model_drift', model_drift)
            close(model_drift, 0.0, 2e-5)
            y = truth(n, lam, r)
            check = truth(n+4, lam, r, 2)
            drift = series_change(y, check)
            record('drift', drift)
            close(drift, 0.0, 2e-5)
            anh_zero = independent_reference(n, lam, r)
            anh_fine = independent_reference(n, lam, r, True)
            null_drift = series_change(anh_zero, anh_fine)
            record('null_drift', null_drift)
            close(null_drift, 0.0, 2e-5)
            e, ep = scores(y, gate_model)
            z, zp = scores(y, zero_model)
            a, ap = scores(y, anh_zero)
            old, oldp = scores(y, old_gate)
            oldz, oldzp = scores(y, old_zero)
            if r == 0.0:
                close(e, z, 2e-10)
                close(ep, zp, 2e-10)
                close(old, oldz, 2e-10)
                close(oldp, oldzp, 2e-10)
                close(a, 0.0)
                close(ap, 0.0)
            if lam == 0.0:
                close(e, 0.0, 2e-9)
                close(ep, 0.0, 2e-9)
                close(old, 0.0, 2e-9)
                close(a, z, 2e-9)
            if lam == 0.01 and r != 0.0:
                # Die V1-Hypothese bleibt als ausgegebener Vergleich erhalten.
                # Ein fehlender Vorteil ist kein numerischer Fehler.
                weak_comparisons.append((r, old < oldz, e < z, e < a, ep < ap))
            summary.append((lam, r, e, z, a, ep, zp, ap, old, oldz))
            print('WAHR lambda=%.3f rho=%+.2f Pplus' % (lam, r),
                  format_series(y[0]))
            print('WAHR lambda=%.3f rho=%+.2f Pminus' % (lam, r),
                  format_series(y[1]))
            print('WAHR lambda=%.3f rho=%+.2f C' % (lam, r),
                  format_series(y[2]))
            print('PROGNOSE lambda=%.3f rho=%+.2f C' % (lam, r),
                  format_series(gate_model[2]))
            print('KONVERGENZ lambda=%.3f rho=%+.2f N=%d->%d '
                  'max_delta_Ziel=%.3g max_delta_Modell=%.3g '
                  'max_delta_anhNull=%.3g' %
                  (lam, r, n, n+4, drift, model_drift, null_drift))
    print('MAE lambda rho C_gate C_calNull C_anhNull Pplus_gate '
          'Pplus_calNull Pplus_anhNull C_V1gate C_V1null')
    for row in summary:
        print('MAE %.3f %+.2f' % row[:2],
              ' '.join('%.9f' % x for x in row[2:]))
    print('BEOBACHTUNG lambda=0.01 rho V1_gate_besser cal_gate_besser '
          'gate_besser_als_anhNull Pplus_besser_als_anhNull')
    for result in weak_comparisons:
        print('VERGLEICH %+.2f' % result[0], *result[1:])
    print('Ein Fehler des eingefrorenen Modells allein diagnostiziert keine '
          'Nicht-Gaussizität. Exzess und Übergangsgewicht sind getrennte Kontrollen.')
    return summary


def spectral_lines(rows):
    # Exakte diskrete Linien des endlichen Hamiltonoperators aus der
    # lokalen Spektralmasse |<E_j|D,0>|^2, ohne künstliche Verbreiterung.
    n = len(rows)
    matrix = [[0.0]*n for _ in range(n)]
    for i, row in enumerate(rows):
        for j, a in row:
            matrix[i][j] += a
    for i in range(n):
        for j in range(i):
            close(matrix[i][j], matrix[j][i], 1e-13)
    energies, vectors = eigen(matrix)
    lines = tuple((e, u[0]**2) for e, u in zip(energies, vectors))
    close(fsum(w for _, w in lines), 1.0, 2e-12)
    reference = moments(rows)
    for k in range(1, 8):
        value = fsum(w*e**k for e, w in lines)
        close(value, reference[k-1], 2e-8)
    return lines


def window(lines, width, k):
    return fsum(w*e**k for e, w in lines if abs(e) <= width)


def bandwidth_test():
    print('FENSTER harmonisch rho=-1. Diskrete Linien, keine Renormierung.')
    print('N W Masse_on Masse_off M7on_W M7off_W rho_beide_W '
          'rho_nur_on_W rho_inkl_M4off_W')
    finite_values = {}
    for n in (12, 16):
        spec = pair(oscillator(n, 0.0), -1.0)
        on = spectral_lines(system(*spec, gate=V))
        off = spectral_lines(system(*spec, gate=0.0))
        close(infer(window(on, float('inf'), 7),
                    window(off, float('inf'), 7), 0.5, V), -1.0, 5e-8)
        for width in (3.0, 3.5, 4.0, 5.0, 6.0, float('inf')):
            pon, poff = window(on, width, 0), window(off, width, 0)
            on7, off7 = window(on, width, 7), window(off, width, 7)
            rho_both = infer(on7, off7, 0.5, V)
            rho_on = infer(on7, 16.0, 0.5, V)
            s = (window(off, width, 4)-4.0)/2.0
            rho_local = infer(on7, off7, s, V) if s > 0.0 else None
            print('FENSTER %d %s %.10f %.10f %.9f %.9f %+.9f %+.9f %s' %
                  (n, str(width), pon, poff, on7, off7, rho_both, rho_on,
                   'ungueltig' if rho_local is None else '%+.9f' % rho_local))
            if n == 12:
                finite_values[width] = rho_both
            else:
                print('FENSTER_N_DRIFT W=%s delta_rho=%.4g' %
                      (str(width), abs(rho_both-finite_values[width])))
    print('TEST OK Spektralgewichte, Vollfenster und M1..M7 gegen H-Potenzen.')
    print('Grenze: Ein Lorentzprofil mit positiver Breite besitzt kein '
          'absolut integrierbares siebtes Moment. Ein symmetrischer '
          'Hauptwert ersetzt kein gewöhnliches Spektralmoment.')


def noise_test():
    # Unabhängige additive Fehler der spektralen Dichte je Mittelpunktbin.
    # Var(delta M7)=sigma_S^2 * dw^2 * Summe omega_i^14.
    # Zwei unabhängige Spektren verdoppeln diese Varianz bei festem s.
    # Für mitgeschätztes s wird nur die lineare Fehlerfortpflanzung angegeben.
    rng = Random(SEED)
    dw, s, true_r = 0.05, 0.5, -1.0
    print('RAUSCHEN unabhängige Dichtefehler je Bin, Mittelpunktregel, '
          'dw=%.3f, exaktes s bzw. linearisierte M4-Kalibrierung' % dw)
    print('W sigma_S std_rho_nur_on std_rho_beide std_rho_mit_M4_linear '
          'std_rho_beide_MC Anzahl_MC')
    for width in (5.0, 6.0):
        count = int(round(2.0*width/dw))
        grid = [-width+(j+0.5)*dw for j in range(count)]
        k7 = [dw*x**7/(2.0*V*s) for x in grid]
        # d rho/d M4off = (1-rho)/(2*s).
        k4 = [dw*x**4*(1.0-true_r)/(2.0*s) for x in grid]
        single = sqrt(dot(k7, k7))
        both = sqrt(2.0)*single
        full = sqrt(dot(k7, k7)+fsum((a+b)**2 for a, b in zip(k7, k4)))
        close(dot(k7, k4), 0.0, 1e-7*max(1.0, single))
        close(full*full, both*both+dot(k4, k4), 1e-12*full*full)
        # Die Differenz zweier unabhängiger N(0,1)-Fehler ist N(0,2).
        # Monte Carlo kontrolliert die exakte lineare Varianz, ohne
        # stochastische Akzeptanzschwelle für die Brückenhypothese.
        trials = 1500
        samples = [sqrt(2.0)*fsum(a*rng.gauss(0.0, 1.0) for a in k7)
                   for _ in range(trials)]
        mean = fsum(samples)/trials
        empirical = sqrt(fsum((x-mean)**2 for x in samples)/(trials-1))
        if not isfinite(empirical):
            raise ArithmeticError('Nichtendliche Rauschkontrolle')
        for sigma in (1e-4, 1e-3):
            print('RAUSCHEN %.1f %.1e %.8f %.8f %.8f %.8f %d' %
                  (width, sigma, sigma*single, sigma*both, sigma*full,
                   sigma*empirical, trials))
    print('TEST OK analytische Varianz und Kovarianz der symmetrischen Bins.')
    print('Die angegebenen Streuungen sind Modellrechnungen. Sie enthalten '
          'keine experimentell bestimmten Rauschparameter und kein Clipping.')


def two_frequency_spec(cut, correlated):
    low = harmonic(cut+1, 0.6)
    high = harmonic(cut+1, 2.5)
    g = sqrt(0.5)
    if correlated:
        return (low, high), (g, g), (g, -g)
    return (low, high, low, high), (g, g, 0.0, 0.0), (0.0, 0.0, g, g)


def two_frequency_test():
    print('ZWEIMODEN omega=(0.6,2.5), g=(sqrt(0.5),sqrt(0.5)), '
          'Varianz je Band=0.25, rho_Band=(+1,-1) oder (0,0).')
    # Mit Gesamtanregung >=5 sind sämtliche hier geprüften Momente exakt
    # innerhalb des harmonischen Modells. Die Dynamik wird separat verfeinert.
    m = {}
    for correlated in (True, False):
        spec = two_frequency_spec(6, correlated)
        off = moments(system(*spec, gate=0.0, total=6))
        on = moments(system(*spec, gate=V, total=6))
        rev = moments(system(*spec, gate=-V, total=6))
        s = (off[3]-4.0)/2.0
        close(s, 0.5)
        rho = infer(on[6], off[6], s, V)
        close(rho, 0.0, 1e-10)
        close(infer(rev[6], off[6], s, -V), 0.0, 1e-10)
        m[correlated] = off, on
        print('ZWEIMODEN %s M7off=%.10f M7on=%.10f M9on=%.10f rho_M7=%+.12f' %
              ('gegenlaeufig' if correlated else 'unabhaengig',
               off[6], on[6], on[8], rho))
    for a, b in zip(m[True][0], m[False][0]):
        close(a, b, 1e-6)
    for a, b in zip(m[True][1][:7], m[False][1][:7]):
        close(a, b, 1e-8)
    print('ZWEIMODEN delta_M7=%.12g delta_M9=%.12g' %
          (m[True][1][6]-m[False][1][6], m[True][1][8]-m[False][1][8]))
    results = {}
    for correlated in (True, False):
        coarse = dynamics(two_frequency_spec(8, correlated), 1, total=8)
        fine = dynamics(two_frequency_spec(12, correlated), 2, total=12)
        drift = series_change(coarse, fine)
        close(drift, 0.0, 2e-5)
        results[correlated] = fine
        print('ZWEIMODEN %s Gesamtcutoff=8->12 max_delta=%.4g C' %
              ('gegenlaeufig' if correlated else 'unabhaengig', drift),
              format_series(fine[2]))
    actual, null = results[True], results[False]
    e, ep = scores(actual, null)
    delta = [abs(a-b) for a, b in zip(actual[2], null[2])]
    argmax = max(range(len(delta)), key=lambda j: delta[j])
    print('ZWEIMODEN MAE_C=%.9f MAE_Pplus=%.9f max_delta_C=%.9f bei_t=%.2f' %
          (e, ep, delta[argmax], TIMES[argmax]))
    print('TEST OK identische lokale Momente und identisches M7 bei '
          'kompensierter Kovarianz. M9 und Transfer wurden getrennt ausgewertet.')
    print('Grenze: M7 bestimmt nur die Summe der gleichzeitigen Kovarianzen. '
          'Eine frequenzaufgelöste Rekonstruktion folgt daraus nicht.')


def perturbation_test():
    print('STOERUNGEN harmonisch, d-A=sign*(1+epsilon), F_D=g_D*q1.')
    print('Die Auswertung setzt absichtlich die ideale Käfigformel ein.')
    print('rho_eigen nutzt M4off des jeweiligen Systems, rho_refplus die '
          'Varianz aus M4off bei rho=+1. Beide nutzen den eigenen M7off.')
    print('epsilon g_D rho M4off Var_eigen Var_refplus M7off M7on '
          'rho_eigen rho_refplus Pplus_t2 Pminus_t2 C_t2')
    mode = oscillator(12, 0.0)
    cases = ((0.0, 0.0), (0.05, 0.0), (0.10, 0.0),
             (0.0, 0.20), (0.0, 1.0), (0.10, 0.20))
    for eps, gd in cases:
        reference = pair_moments(mode, 1.0, 0.0, eps=eps, gd=gd)
        sref = (reference[3]-4.0)/2.0
        off7 = {}
        pop = {}
        for r in LABELS:
            off = pair_moments(mode, r, 0.0, eps=eps, gd=gd)
            on = pair_moments(mode, r, V, eps=eps, gd=gd)
            s = (off[3]-4.0)/2.0
            measured = infer(on[6], off[6], s, V)
            transferred = infer(on[6], off[6], sref, V)
            # Analytische M4-Kontrolle bei H_D=H_B+g_D*q1.
            # H^2|D,0> enthält auf A die nackte Amplitude -epsilon.
            expected_m4 = (5.0+eps*eps+gd*(1.0+r)
                           +3.5*gd*gd+0.75*gd**4)
            close(off[3], expected_m4, 2e-10)
            if eps == 0.0:
                # Der Donorterm hebt sich in der Differenz der H^3-Arme auf.
                close(on[6]-off[6], V*(1.0-r), 2e-9)
            if eps == 0.0 and gd == 0.0:
                close(measured, r)
                close(transferred, r)
            off7[r] = off[6]
            y = dynamics(pair(mode, r), eps=eps, gd=gd)
            fine = dynamics(pair(oscillator(16, 0.0), r), 2, eps=eps, gd=gd)
            drift = series_change(y, fine)
            close(drift, 0.0, 2e-5)
            pop[r] = y
            print('STOERUNG %.2f %.2f %+.1f %.8f %.8f %.8f %.8f %.8f '
                  '%+.8f %+.8f %.8f %.8f %.8f drift=%.3g' %
                  (eps, gd, r, off[3], s, sref, off[6], on[6], measured,
                   transferred, y[0][-1], y[1][-1], y[2][-1], drift))
        spread = abs(off7[-1.0]-off7[1.0])
        if gd == 0.0:
            close(spread, 6.0*abs(eps), 2e-9)
        dp = pop[1.0][0][-1]-pop[-1.0][0][-1]
        leakage = pop[-1.0][1][-1]-pop[1.0][1][-1]
        dc = pop[1.0][2][-1]-pop[-1.0][2][-1]
        close(dc, dp+leakage, 2e-12)
        fraction = leakage/dc if abs(dc) > 1e-14 else None
        print('STRUKTUR epsilon=%.2f g_D=%.2f Betrag_delta_M7off=%.9f '
              'delta_Pplus_t2=%.9f Leckanteil_absolut=%.9f delta_C_t2=%.9f '
              'Leckanteil_relativ=%s' %
              (eps, gd, spread, dp, leakage, dc,
               'undefiniert' if fraction is None else '%.8f' % fraction))
    print('TEST OK analytisches M4 unter Störungen, M7-Gateverschiebung '
          'bei symmetrischen Kanten, Kontrastzerlegung und Verfeinerung.')
    print('Störungen sind Sensitivitätsanalysen eines synthetischen Modells. '
          'Es wird keine Realisierbarkeit der Vorzeichenumschaltung oder '
          'eines selektiven Gates im chemischen Zielsystem vorausgesetzt.')


def main():
    print('REVISION Einzelmoment-Protokoll für synthetische Interferometrie')
    print('Reine Simulation. Keine experimentellen Messwerte.')
    print('Einheiten hbar=J=omega_bare=1, t in hbar/J, E und V in J, '
          'M_k in J^k, Var in J^2, q dimensionslos, T=0.')
    print('V=%.3f Seed=%d Zeiten=' % (V, SEED), TIMES)
    print('lambda in J für h=(p^2+q^2)/2+lambda*q^4-E0. '
          'Gate nur bei der Spektroskopie, Transfer immer V=0.')
    print('Basen N=12->16 bzw. 24->28. Starke Mehrmodendynamik mit '
          '12->16 lokalen Eigenzuständen, unabhängige Dreimodenkontrolle '
          'mit Gesamtanregung 11->15. Momente in der vollen Zweimodenbasis.')
    bare = algebra_and_taylor_tests()
    rows = main_experiment(bare)
    close(len(rows), len(CASES)*len(RHOS), 0.0)
    print('TEST OK Grundzustand, Gate-off M1..10, Gate +/- M1..6, '
          'M7-Inversion, M4/M6-Kalibrierung, harmonische Selbstkontrolle, '
          'Norm, Basis- und Zeitverfeinerung, Nullkontrollen einschliesslich '
          'lambda=0.5, kontinuierliche rho-Werte.')
    bandwidth_test()
    noise_test()
    two_frequency_test()
    perturbation_test()
    print('MAXIMA numerischer Kontrollen')
    for name in sorted(STATS):
        print('MAX %s %.12g' % (name, STATS[name]))
    print('ALLE RECHENTESTS BESTANDEN.')
    print('Der Vergleich der MAE ist ein Ergebnis und keine Akzeptanzbedingung.')
    print('Geltungsbereich: idealisierte synthetische Käfiggeometrie und '
          'vorgegebene Badfamilien. Keine Validierung eines Molekülkomplexes, '
          'keine allgemeine Rekonstruktion des Kreuzspektrums aus M7.')


if __name__ == '__main__':
    main()
