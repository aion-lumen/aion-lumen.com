# -*- coding: utf-8 -*-
# verify_detektor.py
# SM_PLAN {"metric":"abs_delta_M7","better":"higher","ids":["p00","p01","p02","p03","p04","p05","p06","p07","p08","p09","p10","p11","p12","p13","p14","p15"],"exclude":{}}
"""
Numerische Wahrheitsprobe zur geometrischen und dynamischen Blindheit.
Python 3.9, ausschliesslich Standardbibliothek. Keine externen Daten.

Geprüfte fachliche Grundlagen, jeweils Version 1 vom 24.12.2026

Kukavica und Xu, Sharp nodal length for bounded real potentials on surfaces
https://arxiv.org/abs/2612.41436v1
https://arxiv.org/html/2612.41436v1
Theorem 1.1(i) betrifft die eindimensionale Hausdorff-Masse der Nullmenge
nichttrivialer reeller schwacher Lösungen auf einer festen glatten,
geschlossenen, zusammenhängenden Fläche. Für hinreichend grosses A ist
die Obergrenze C_g sqrt(A log A). C_g und die Einsatzschwelle werden
hier nicht numerisch vorausgesetzt.

Wang, Zhang und Yin, Hiding and Revealing Spatial Bath Correlations in
Local Spectra via Quantum Interference
https://arxiv.org/abs/2612.41205v1
https://arxiv.org/html/2612.41205v1
Supplement S1, S1.1, insbesondere (S3) bis (S6). Für endliche reelle
symmetrische elektronische Matrizen und zwei erreichbare Arme gilt das
Kriterium des identisch verschwindenden freien Interarmtransfers für die
Invarianz des gesamten Additionsspektrums unter allen separat abgeglichenen
Badpaaren. Die einzelnen lokalen Probleme müssen jeweils unitär äquivalent
sein. Eine blosse Übereinstimmung weniger Momente genügt dafür nicht.

Vorarbeit zum elektronischen Nulltransfer
Sett et al., Zero Transfer in Continuous Time Quantum Walks
https://arxiv.org/abs/1902.11115

Eigenständige Modellannahme dieser Probe

Die kontinuierliche Detektorposition auf einem flachen Torus bestimmt einen
normierten elektronischen Quellzustand in einem festen vierdimensionalen
Netzwerk. Diese Projektion ist eine zusätzliche Modellannahme. Sie wird
weder aus dem Flächensatz noch aus dem Graphenkriterium hergeleitet.
Insbesondere wird kein vollständiger kontinuierlicher Elektron-Hamiltonian
mit lokalem Delta-Detektor simuliert.

Längeneinheit L0, Energieeinheit E0, hbar=1. Der Torus hat die Seitenlängen
2 pi L0. In dimensionslosen Koordinaten sind f=cos(kx), g=cos(ky).
Beide lösen Delta u+k^2 u=0, jeweils mit 2k geschlossenen Knotenlinien
von Länge 2 pi L0. Ihre Vereinigung hat Länge 8 pi k L0, da die endlich
vielen Schnittpunkte keine Länge beitragen. Die Fläche der Vereinigung ist
null. Die eingeschränkte Aussage B Teilmenge Z(f) vereinigt Z(g) würde
H^1(B) <= H^1(Z(f))+H^1(Z(g)) liefern. Genau diese zusätzliche Inklusion
wird untersucht. Eine Flächenschranke folgt nicht durch Gleichsetzen der
Einheiten von Länge und Fläche.

Elektronische Basis c,h,u,d. Die beiden ersten Orbitale sind unmarkiert.
Die beiden letzten Orbitale tragen die Kräfte. Die reellen Kanten von c zu
u,d haben Gewicht a,a, diejenigen von h zu u,d Gewicht b,-b. Die beiden
Versuchsbedingungen (a,b)=(5,5) und (7,1) halten a^2+b^2 konstant.
Die Vorzeichenstruktur und die kontinuierlichen Moden bleiben erhalten.
Der lokale Quellzustand ist proportional zu (f+g,f-g,0,0). Er ist für
f=g=0 undefiniert. Diese Punkte werden räumlich separat gezählt. Die
vorab festgelegten Paare sind deterministisch geschichtete Orte ausserhalb
dieser Schnittpunkte. Sie sind keine unabhängigen experimentellen Replikate.

Eine orthogonale Basisdrehung im c,h-Unterraum macht jeden normierten
Quellzustand zu einem einzelnen Quellorbital und lässt die Kraftprojektoren
unverändert. Daher ist das Graphenkriterium punktweise anwendbar. Für
T der Dimension vier reichen die Potenzen 0 bis 3 nach Cayley-Hamilton.
Die Zugänglichkeit wird unabhängig von der Interarm-Auslöschung geprüft.
Im symmetrischen Fall sind die direkten Armamplituden proportional zu f,g.
Der freie Interarmtransfer wird durch die Summe signierter Pfade bestimmt.

Badmodell bei Temperatur null

Zwei unabhängige harmonische Moden mit Energien 2 und 6 E0. Im Vakuum
wirken Fu=X0+X1 und Fd=s*(-X0+X1), s=+1 oder -1, Xj=bj+bj^dagger.
Die lokalen Kraftgewichte sind gleich. Die Kreuzgewichte wechseln das
Vorzeichen und summieren sich für beide Bäder zu null. Die lokale
Äquivalenz folgt für u durch die Identität und für d durch gemeinsame
Oszillatorparität. Die Badvakuumenergie ist auf null gesetzt.

Gemessen wird die absolute Differenz des siebten Rohmoments des normierten
lokalen Additionsspektrums. Ein Unterschied belegt spektrale Sensitivität.
Ein verschwindender Unterschied allein beweist keine vollständige Blindheit.
Das unabhängige Transferkriterium prüft die universelle Blindheit.

Die Momentrechnung verwendet ganzzahlige Koeffizienten in der unnormierten
Fockbasis (b0^dagger)^n0 (b1^dagger)^n1 |0>. Erzeugung hat Koeffizient 1,
Vernichtung Koeffizient nj. Die Vakuumprojektion ist dadurch exakt.
Für ein zurückkehrendes Wort der Länge sieben reichen insgesamt drei
Quanten, da jedes erzeugte Quant wieder vernichtet werden muss. Eine zweite
Rechnung mit grösserem Fockraum und eine unabhängige Rechnung in normierter
Basis kontrollieren diese Implementierung.

Unabhängige analytische Plausibilitätsrechnung für die Momentdifferenz

Schreibe A_u=<u|T|w>, A_d=<d|T|w>, D=<u|T^2|d> und
Q_s=<0|Fu H_b Fd|0>. Der kürzeste gemischte Rückweg enthält vier
Hüpfoperationen und zwei Kräfte. Sein Beitrag in Ordnung sechs enthält
die verschwindende gleiche-Zeit-Kovarianz. In Ordnung sieben kann H_b
an drei Stellen zwischen den Kräften stehen. Zusammen mit den zwei
Besuchsreihenfolgen ergibt dies
Delta M7 = 6 A_u A_d D (Q_+ - Q_-).
Die Formel wird als diagnostischer Vergleich ausgegeben. Die primäre
Messung entsteht direkt aus Potenzen des vollständigen Hamiltonoperators.
Die Brückenhypothese und die Richtung des Effekts sind keine Assertions.
"""

import json
import math
import random


SEED = 914627
K = 3
GRID = 96
ORDER = 7
OMEGA = (2, 6)
CONTROL = (5, 5)
VARIANT = (7, 1)
U = 2
D = 3
TAU = 2.0 * math.pi
ACCESS_TOL = 1.0e-11
SIGNAL_TOL = 1.0e-9


def report(label, data):
    print(label, json.dumps(data, ensure_ascii=False, allow_nan=False,
                            sort_keys=True, separators=(',', ':')))


def close(x, y, rel=2.0e-12, absolute=2.0e-10):
    return math.isclose(x, y, rel_tol=rel, abs_tol=absolute)


def electronic(a, b):
    return ((0, 0, a, a),
            (0, 0, b, -b),
            (a, b, 0, 0),
            (a, -b, 0, 0))


def identity(n):
    return tuple(tuple(int(i == j) for j in range(n)) for i in range(n))


def product(left, right):
    columns = tuple(zip(*right))
    return tuple(tuple(sum(x * y for x, y in zip(row, col))
                       for col in columns) for row in left)


def powers(t, highest):
    out = [identity(len(t))]
    for unused in range(highest):
        out.append(product(out[-1], t))
    return out


def symmetric(matrix):
    return all(matrix[i][j] == matrix[j][i]
               for i in range(len(matrix)) for j in range(len(matrix)))


def add(target, key, value):
    if value:
        target[key] = target.get(key, 0) + value


def forces(sign, global_sign=1):
    return ((0, 0), (0, 0),
            (global_sign, global_sign),
            (-global_sign * sign, global_sign * sign))


def integer_step(state, t, coupling, cutoff):
    result = {}
    for (site, n0, n1), amplitude in state.items():
        if not amplitude:
            continue
        for dest in range(4):
            add(result, (dest, n0, n1), t[dest][site] * amplitude)
        energy = OMEGA[0] * n0 + OMEGA[1] * n1
        add(result, (site, n0, n1), energy * amplitude)
        q0, q1 = coupling[site]
        if n0 + n1 < cutoff:
            add(result, (site, n0 + 1, n1), q0 * amplitude)
            add(result, (site, n0, n1 + 1), q1 * amplitude)
        if n0:
            add(result, (site, n0 - 1, n1), q0 * n0 * amplitude)
        if n1:
            add(result, (site, n0, n1 - 1), q1 * n1 * amplitude)
    return {key: value for key, value in result.items() if value}


def moment_blocks(t, coupling, cutoff):
    states = [{(j, 0, 0): 1} for j in range(2)]
    blocks = []
    for order in range(ORDER + 1):
        blocks.append(tuple(tuple(states[j].get((i, 0, 0), 0)
                                  for j in range(2)) for i in range(2)))
        if order < ORDER:
            states = [integer_step(state, t, coupling, cutoff)
                      for state in states]
    return tuple(blocks)


def normalized_reference(t, coupling, cutoff):
    # Andere Basis und andere Konstruktion. Jede ungerichtete Kante wird
    # nur einmal erzeugt und danach in beiden Richtungen eingetragen.
    basis = [(site, i, j) for site in range(4)
             for i in range(cutoff + 1)
             for j in range(cutoff + 1 - i)]
    index = {key: n for n, key in enumerate(basis)}
    size = len(basis)
    matrix = [[0.0] * size for unused in range(size)]
    for row, (site, i, j) in enumerate(basis):
        matrix[row][row] = float(i * OMEGA[0] + j * OMEGA[1])
        for other in range(site + 1, 4):
            col = index[(other, i, j)]
            matrix[row][col] = matrix[col][row] = float(t[site][other])
        if i + j < cutoff:
            for mode, occ in enumerate((i, j)):
                col = index[(site, i + int(mode == 0), j + int(mode == 1))]
                weight = coupling[site][mode] * math.sqrt(occ + 1.0)
                matrix[row][col] = matrix[col][row] = weight
    assert symmetric(matrix), 'Referenzmatrix ist nicht symmetrisch'
    vacuum = [index[(site, 0, 0)] for site in (0, 1)]
    columns = [[float(r == start) for r in range(size)] for start in vacuum]
    result = []
    for order in range(ORDER + 1):
        result.append(tuple(tuple(columns[j][vacuum[i]] for j in range(2))
                            for i in range(2)))
        if order < ORDER:
            columns = [[math.fsum(x * y for x, y in zip(row, vector))
                        for row in matrix] for vector in columns]
    return tuple(result)


def quadratic(block, w):
    x, y = w
    return math.fsum((x * x * block[0][0], x * y * block[0][1],
                      y * x * block[1][0], y * y * block[1][1]))


def difference(plus, minus):
    return tuple(tuple(plus[i][j] - minus[i][j] for j in range(2))
                 for i in range(2))


def source(f, g):
    x, y = f + g, f - g
    norm = math.hypot(x, y)
    if norm == 0.0:
        return None
    return x / norm, y / norm


def amplitudes(matrix, w):
    return tuple(math.fsum((matrix[arm][0] * w[0],
                            matrix[arm][1] * w[1])) for arm in (U, D))


def transfer_certificate(tp):
    # Exakte Ganzzahlen. Keine endliche Zeitabtastung als Ersatz für alle t.
    return tuple(tp[j][U][D] for j in range(4))


def accessible(tp, w):
    values = [amplitudes(matrix, w) for matrix in tp[:4]]
    return tuple(any(abs(pair[i]) > ACCESS_TOL for pair in values)
                 for i in range(2))


def cross_moment(coupling, order):
    return sum(coupling[U][j] * coupling[D][j] * OMEGA[j] ** order
               for j in range(2))


def local_weights(coupling, arm):
    return tuple(value * value for value in coupling[arm])


def reference_error(exact, reference):
    error = 0.0
    for order in range(ORDER + 1):
        for i in range(2):
            for j in range(2):
                x = exact[order][i][j]
                y = reference[order][i][j]
                error = max(error, abs(x - y) / max(1.0, abs(x)))
                assert close(x, y, rel=3.0e-12, absolute=2.0e-8), (
                    'Fockbasis-Vergleich', order, i, j, x, y)
    return error


def build_condition(parameters):
    a, b = parameters
    t = electronic(a, b)
    tp = powers(t, ORDER)
    assert symmetric(t)
    assert tp[0] == identity(4)
    assert tp[2][0][0] == 2 * a * a
    assert tp[2][1][1] == 2 * b * b
    assert tp[2][0][1] == 0
    # Charakteristisches Polynom (z^2-2a^2)(z^2-2b^2).
    for i in range(4):
        for j in range(4):
            assert (tp[4][i][j] - 2 * (a*a + b*b) * tp[2][i][j]
                    + 4 * a*a * b*b * tp[0][i][j]) == 0
    bare = moment_blocks(t, ((0, 0),) * 4, 3)
    for order in range(ORDER + 1):
        for i in range(2):
            for j in range(2):
                assert bare[order][i][j] == tp[order][i][j]
    records = {}
    max_reference_error = 0.0
    parity_error = 0
    for sign in (1, -1):
        coupling = forces(sign)
        exact = moment_blocks(t, coupling, 3)
        larger = moment_blocks(t, coupling, 7)
        reference = normalized_reference(t, coupling, 4)
        assert exact == larger, 'Fockraumabschneidung beeinflusst Momente'
        assert all(symmetric(block) for block in exact)
        assert exact[0] == identity(2)
        for order in (0, 1, 2, 3):
            assert exact[order] == bare[order]
        err = reference_error(exact, reference)
        max_reference_error = max(max_reference_error, err)
        # Negativkontrolle durch gemeinsame Parität beider Oszillatoren.
        equivalent = moment_blocks(t, forces(sign, -1), 3)
        for order in range(ORDER + 1):
            for i in range(2):
                for j in range(2):
                    parity_error = max(parity_error, abs(
                        exact[order][i][j] - equivalent[order][i][j]))
        assert exact == equivalent, 'Globale Parität verletzt'
        records[sign] = exact
    delta = tuple(difference(records[1][j], records[-1][j])
                  for j in range(ORDER + 1))
    cert = transfer_certificate(tp)
    return {'parameters': parameters, 'powers': tp, 'blocks': records,
            'delta': delta, 'certificate': cert,
            'zero_transfer': all(v == 0 for v in cert),
            'reference_error': max_reference_error,
            'parity_error': parity_error}


def measured(condition, w):
    return abs(quadratic(condition['delta'][ORDER], w))


def predicted_signed(condition, w):
    au, ad = amplitudes(condition['powers'][1], w)
    d = condition['powers'][2][U][D]
    dq = cross_moment(forces(1), 1) - cross_moment(forces(-1), 1)
    return 6.0 * au * ad * d * dq


def lattice_mode(index, size):
    # Exakte Behandlung der bekannten analytischen Knoten im Gitter.
    phase = (K * index) % size
    if 4 * phase == size or 4 * phase == 3 * size:
        return 0.0
    return math.cos(TAU * phase / size)


def geometry_tests():
    assert GRID % (4 * K) == 0
    values = [lattice_mode(i, GRID) for i in range(GRID)]
    zeros = [i for i, value in enumerate(values) if value == 0.0]
    assert len(zeros) == 2 * K
    assert close(math.fsum(x*x for x in values) / GRID, 0.5)
    assert close(math.fsum(values), 0.0, absolute=1.0e-12)
    errors = []
    for size in (GRID, 2 * GRID, 4 * GRID):
        h = TAU / size
        values_n = [lattice_mode(i, size) for i in range(size)]
        residual = max(abs((values_n[(i-1) % size] - 2.0 * values_n[i]
                            + values_n[(i+1) % size]) / (h*h)
                           + K*K * values_n[i]) for i in range(size))
        # Exakter Eigenwert der periodischen zentralen Differenz.
        expected = abs(K*K - 4.0 * math.sin(K*h/2.0)**2 / (h*h))
        assert close(residual, expected, rel=1.0e-7, absolute=1.0e-9)
        errors.append(residual)
    return values, zeros, errors


def planned_locations():
    # Ein Punkt pro Zelle einer festen 4x4-Schichtung, ohne Nachselektion.
    rng = random.Random(SEED)
    points = []
    for i in range(4):
        for j in range(4):
            x = TAU * (i + 0.1 + 0.8 * rng.random()) / 4.0
            y = TAU * (j + 0.1 + 0.8 * rng.random()) / 4.0
            points.append(('p%02d' % (4*i + j), x, y))
    return points


def spatial_scan(condition, values):
    count = {'gesamt': 0, 'quelle_null': 0, 'beide_erreichbar': 0,
             'mindestens_ein_arm_unerreichbar': 0,
             'universell_blind_beide_erreichbar': 0,
             'universell_blind_ausserhalb_knoten': 0,
             'ausserhalb_knoten': 0, 'auf_knotenvereinigung': 0,
             'M7_unterschied': 0, 'M7_unterschied_auf_knoten': 0,
             'M7_nahe_null_beide_erreichbar': 0}
    max_analytic_error = 0.0
    sum_square = 0.0
    max_signal = 0.0
    for f in values:
        for g in values:
            count['gesamt'] += 1
            node = f == 0.0 or g == 0.0
            count['auf_knotenvereinigung' if node else 'ausserhalb_knoten'] += 1
            w = source(f, g)
            if w is None:
                count['quelle_null'] += 1
                continue
            assert close(w[0]*w[0] + w[1]*w[1], 1.0)
            both = all(accessible(condition['powers'], w))
            if both:
                count['beide_erreichbar'] += 1
            else:
                count['mindestens_ein_arm_unerreichbar'] += 1
            if both and condition['zero_transfer']:
                count['universell_blind_beide_erreichbar'] += 1
                if not node:
                    count['universell_blind_ausserhalb_knoten'] += 1
            signed = quadratic(condition['delta'][ORDER], w)
            signal = abs(signed)
            expected = predicted_signed(condition, w)
            max_analytic_error = max(max_analytic_error, abs(signed - expected))
            sum_square += signal * signal
            max_signal = max(max_signal, signal)
            if signal > SIGNAL_TOL:
                count['M7_unterschied'] += 1
                if node:
                    count['M7_unterschied_auf_knoten'] += 1
            elif both:
                count['M7_nahe_null_beide_erreichbar'] += 1
    n_valid = count['gesamt'] - count['quelle_null']
    assert count['gesamt'] == GRID * GRID
    assert count['quelle_null'] == (2 * K)**2
    assert count['auf_knotenvereinigung'] == 4*K*GRID - (2*K)**2
    assert (count['beide_erreichbar']
            + count['mindestens_ein_arm_unerreichbar']) == n_valid
    assert (count['ausserhalb_knoten']
            + count['auf_knotenvereinigung']) == GRID * GRID
    outside = count['ausserhalb_knoten']
    return {'anzahlen': count,
            'anteil_blind_ausserhalb_knoten':
                count['universell_blind_ausserhalb_knoten'] / outside,
            'rms_abs_delta_M7_E0_7': math.sqrt(sum_square / n_valid),
            'max_abs_delta_M7_E0_7': max_signal,
            'max_abweichung_wegformel_E0_7': max_analytic_error}


def continuum_result(condition):
    # Die direkte Kopplung jedes Arms ist eine nichttriviale Linearkombination
    # von f und g, wenn ihre beiden Koeffizienten nicht gleichzeitig null sind.
    # Solche reell-analytischen Funktionen haben Nullmengen der Fläche null.
    # Die Menge direkter beidseitiger Erreichbarkeit ist damit offen und von
    # voller Fläche. Für den Nulltransferfall lässt sich die Blindheit dort
    # für alle separat abgeglichenen Bäder beweisen, unabhängig vom M7-Wert.
    t = condition['powers'][1]
    coefficients = tuple((t[arm][0] + t[arm][1],
                          t[arm][0] - t[arm][1]) for arm in (U, D))
    full_access = all(any(v != 0 for v in row) for row in coefficients)
    area = TAU * TAU
    if full_access:
        blind_area = area if condition['zero_transfer'] else 0.0
        blind_length = 'unendlich' if condition['zero_transfer'] else 0.0
    else:
        blind_area = None
        blind_length = None
    return {'direkte_koeffizienten_f_g_vor_normierung_E0': coefficients,
            'beide_arme_fast_ueberall_direkt_erreichbar': full_access,
            'flaeche_universell_blind_beide_erreichbar_L0_2': blind_area,
            'H1_universell_blind_beide_erreichbar_L0': blind_length,
            'herkunft': 'Analytische Folgerung aus Transfer und Erreichbarkeit'}


def open_patch(condition):
    # Offenes Quadrat um den Ursprung, periodisch verstanden.
    # |x|,|y| < pi/(3k) impliziert 1/2 < f,g <= 1.
    # Über Intervallarithmetik wird eine gleichmässig positive direkte
    # Erreichbarkeit geprüft. Die Norm des unnormierten Quellvektors ist <=2.
    t = condition['powers'][1]
    bounds = []
    for arm in (U, D):
        c1 = t[arm][0] + t[arm][1]
        c2 = t[arm][0] - t[arm][1]
        lo = min(0.5*c1, c1) + min(0.5*c2, c2)
        hi = max(0.5*c1, c1) + max(0.5*c2, c2)
        bounds.append(max(0.0, lo, -hi) / 2.0)
    certified = min(bounds) > 0.0
    return {'halbbreite_L0': math.pi / (3*K),
            'flaeche_L0_2': (TAU / (3*K))**2,
            'untergrenzen_abs_direkt_E0': bounds,
            'erreichbarkeit_zertifiziert': certified,
            'universelle_blindheit_zertifiziert':
                certified and condition['zero_transfer'],
            'knoten_im_offenen_quadrat': 0}


def main():
    assert __debug__, 'Assertions müssen aktiviert sein'
    assert sum(v*v for v in CONTROL) == sum(v*v for v in VARIANT)
    assert OMEGA[0] > 0 and OMEGA[1] > 0
    plus, minus = forces(1), forces(-1)
    for arm in (U, D):
        assert local_weights(plus, arm) == local_weights(minus, arm)
    assert plus[U] == minus[U]
    assert plus[D] == tuple(-x for x in minus[D])
    assert cross_moment(plus, 0) == cross_moment(minus, 0)
    values, zeros, fd_errors = geometry_tests()
    conditions = (build_condition(CONTROL), build_condition(VARIANT))
    locations = planned_locations()
    assert len(locations) == 16
    assert len(set(row[0] for row in locations)) == 16
    assert len(set((row[1], row[2]) for row in locations)) == 16

    report('VERSUCH', {
        'seed': SEED, 'python': '3.9', 'temperatur': '0 K',
        'einheiten': {'laenge': 'L0', 'flaeche': 'L0^2', 'energie': 'E0',
                      'M7': 'E0^7', 'zeit': 'hbar/E0'},
        'primaermetrik': 'abs_delta_M7', 'richtung': 'higher',
        'bedeutung': 'Grösserer Unterschied der Badpaare bedeutet höhere Sensitivität',
        'kontrolle_a_b_E0': CONTROL, 'variante_a_b_E0': VARIANT,
        'paarung': '16 feste geschichtete Torusorte, keine Ausschlüsse',
        'gitter': [GRID, GRID], 'zugang_toleranz_numerisch': ACCESS_TOL,
        'signal_toleranz_E0_7': SIGNAL_TOL,
        'modell': 'Kontinuierliche Modenprojektion auf reelles Vier-Orbital-Netz'})
    report('GEOMETRIE', {
        'k': K, 'A_in_L0_minus_2': K*K,
        'torusflaeche_L0_2': TAU*TAU,
        'knotenlinien_je_mode': 2*K,
        'knotenlaenge_je_mode_L0': 4*math.pi*K,
        'knotenlaenge_vereinigung_L0': 8*math.pi*K,
        'knotenflaeche_L0_2': 0.0,
        'gitterindizes_knoten_je_achse': zeros,
        'differenzenresiduum_max_L0_minus_2': fd_errors,
        'gitterweiten_L0': [TAU / (GRID*m) for m in (1, 2, 4)],
        'hinweis': 'Exakte Eigenfunktionen. Keine Schätzung der unbekannten Satzkonstante.'})
    report('BADKONTROLLE', {
        'modenenergien_E0': OMEGA,
        'lokale_gewichte_u_E0_2': local_weights(plus, U),
        'lokale_gewichte_d_E0_2': local_weights(plus, D),
        'kreuzgewichte_plus_E0_2': [plus[U][j]*plus[D][j] for j in range(2)],
        'kreuzgewichte_minus_E0_2': [minus[U][j]*minus[D][j] for j in range(2)],
        'gleiche_zeit_kovarianzen_E0_2': [cross_moment(c, 0) for c in (plus, minus)],
        'erste_kreuzmomente_E0_3': [cross_moment(c, 1) for c in (plus, minus)],
        'lokaler_abgleich': 'Identität am oberen Arm, Oszillatorparität am unteren Arm'})

    for name, condition in zip(('Kontrolle', 'Variante'), conditions):
        report('TRANSFER', {
            'bedingung': name,
            'T_potenzen_ud_0_bis_3_in_E0_hoch_j': condition['certificate'],
            'nulltransfer_alle_zeiten': condition['zero_transfer'],
            'delta_momentbloecke_0_bis_7_in_E0_hoch_j': condition['delta'],
            'negativkontrolle_paritaet_max_abweichung': condition['parity_error'],
            'max_fockbasis_fehler_skaliert': condition['reference_error']})
        report('KONTINUUM', dict(bedingung=name, **continuum_result(condition)))
        report('OFFENE_REGION', dict(bedingung=name, **open_patch(condition)))
        report('RAUMMESSUNG', dict(bedingung=name, **spatial_scan(condition, values)))

    pairs = []
    for identifier, x, y in locations:
        f, g = math.cos(K*x), math.cos(K*y)
        w = source(f, g)
        assert w is not None, 'Vorgeplanter Ort ohne normierbare Quelle'
        assert close(w[0]*w[0] + w[1]*w[1], 1.0)
        data = []
        for condition in conditions:
            mplus = quadratic(condition['blocks'][1][ORDER], w)
            mminus = quadratic(condition['blocks'][-1][ORDER], w)
            signed = quadratic(condition['delta'][ORDER], w)
            assert close(mplus - mminus, signed, rel=2.0e-11, absolute=2.0e-8)
            assert math.isfinite(signed)
            data.append({'M7_plus_E0_7': mplus, 'M7_minus_E0_7': mminus,
                         'erreichbar_u_d': accessible(condition['powers'], w),
                         'delta_M7_wegformel_E0_7': predicted_signed(condition, w)})
        c, v = (measured(condition, w) for condition in conditions)
        pairs.append((identifier, c, v))
        report('ORT', {'id': identifier, 'xy_L0': [x, y], 'f_g': [f, g],
                       'kontrolle': data[0], 'variante': data[1]})
        print('SM_PAIR ' + json.dumps([identifier, c, v], allow_nan=False,
                                      separators=(',', ':')))

    report('PAARZUSAMMENFASSUNG', {
        'anzahl': len(pairs), 'ausschluesse': 0,
        'mittel_kontrolle_E0_7': math.fsum(c for _, c, v in pairs) / len(pairs),
        'mittel_variante_E0_7': math.fsum(v for _, c, v in pairs) / len(pairs),
        'mittel_variante_minus_kontrolle_E0_7':
            math.fsum(v-c for _, c, v in pairs) / len(pairs),
        'variante_hoeher': sum(v > c for _, c, v in pairs),
        'gleich': sum(v == c for _, c, v in pairs),
        'variante_niedriger': sum(v < c for _, c, v in pairs),
        'statistik': 'Deskriptiv. Gemeinsamer Hamiltonoperator an allen Orten.'})

    report('TESTS_BESTANDEN', [
        'Periodische Eigenfunktion und diskreter Laplace-Eigenwert auf drei Gittern',
        'Knotenanzahl, Schnittpunkte und vollständige Gitterbuchhaltung',
        'Gleiche quadratische Bindungsstärke und reelle Symmetrie',
        'Charakteristische Matrixgleichung und freie Vakuummomente',
        'Lokale Kraftgewichte, Paritätsabbildung und gleiche Zeitkovarianz',
        'Symmetrie, Normierung und niedrige Ordnungen der Momentmatrizen',
        'Exakte Fockraumkontrolle mit drei und sieben Quanten',
        'Unabhängige normierte Fockbasis mit vier Quanten',
        'Negativkontrolle durch gemeinsame Kraftumkehr',
        'Paarvollständigkeit, Quellnormen und Differenzbildung'])
    report('GELTUNGSGRENZEN', [
        'Eine offene blinde Region mit erreichbaren Armen ausserhalb der Knoten widerlegt die zusätzliche geometrische Inklusion in diesem Modell.',
        'Die Flächenaussage beruht auf exakten Transferpotenzen und analytischer Erreichbarkeit. Das Gitter liefert eine gesonderte numerische Kontrolle.',
        'Nur ein von null verschiedenes Differenzmoment belegt für das konkrete Badpaar verschiedene Spektren.',
        'Das Graphenkriterium betrifft alle separat abgeglichenen Badpaare und erfordert reelles symmetrisches Hopping.',
        'Eine Änderung der Bindungsgewichte kann die Auslöschung bei unveränderten Moden aufheben.',
        'Weder eine universelle Übertragung auf kontinuierliche Hamiltonoperatoren noch eine endliche experimentelle Nachweisgrenze wird vorausgesetzt.',
        'Der asymptotische Knotensatz selbst wird weder bewiesen noch durch diese Rechnung numerisch kalibriert.'])


if __name__ == '__main__':
    main()
