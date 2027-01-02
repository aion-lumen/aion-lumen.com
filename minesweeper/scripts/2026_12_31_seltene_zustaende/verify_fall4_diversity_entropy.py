"""Static CPV on a binary ring. Run only via verify_macos.py."""
from collections import Counter
from itertools import combinations
from math import comb, log, sqrt, isclose
from random import Random
from statistics import mean, stdev

N, P, B, R = 12, 16, 256, 1000
M = comb(N, N // 2)
MASK = (1 << N) - 1
STATES = tuple(sum(1 << i for i in c) for c in combinations(range(N), N//2))
BITS = tuple(bin(i).count("1") for i in range(1 << N))
MODES = ("uniform", "energy", "novelty")


def cell(x):
    def walls(d):
        return BITS[x ^ (((x << d) & MASK) | (x >> (N-d)))]
    return walls(1), walls(2)


def children(x):
    return tuple(x ^ (1 << i) ^ (1 << j)
                 for i in range(N) if x >> i & 1
                 for j in range(N) if not x >> j & 1)


def proposal(pool, energies, novel):
    # Integer roulette tickets proportional to 2^(-rank), stable ties.
    lo, hi = min(energies), max(energies)
    def score(i):
        e = energies[i]
        d = 0
        if novel and e <= lo + 2:
            d = min(BITS[pool[i] ^ y] for j, y in enumerate(pool) if j != i)
        return (e-lo)/max(hi-lo, 1) - 0.2*d/N
    best = energies.index(lo)
    ranks = sorted(range(P), key=lambda i: (i != best, score(i)))
    paths = Counter()
    moves = []
    for r, i in enumerate(ranks):
        ys = children(pool[i])
        moves.append(ys)
        for y in ys:
            paths[y] += 1 << (P-1-r)
    return moves, paths


TICKETS = (1 << P)-1
DEN = TICKETS * (N//2)**2


def probability(x, paths):
    return 0.25/M + 0.75*paths[x]/DEN


def checks(truth):
    assert len(set(STATES)) == M == sum(truth.values())
    assert truth[12, 0] == 2 and truth[2, 4] == N
    assert all(len(set(children(x))) == 36 and
               all(BITS[y] == 6 and BITS[x ^ y] == 2 for y in children(x))
               for x in STATES)
    pool = STATES[:P]
    for novel in (False, True):
        moves, paths = proposal(pool, [cell(x)[0] for x in pool], novel)
        assert sum(paths.values()) == DEN
        assert isclose(sum(probability(x, paths) for x in STATES), 1)
        expected = Counter()
        for x in STATES:
            q = probability(x, paths)
            assert q > 0
            expected[cell(x)] += q * (1/q)
        assert all(isclose(expected[k], v) for k, v in truth.items())
    # No uniform component, repeated parent: 36 reachable, parent impossible.
    _, paths = proposal([STATES[0]]*P, [2]*P, True)
    assert len(paths) == 36 and not paths[STATES[0]]
    assert all(cell(x) != (12, 0) for x in paths)
    print("support control: reachable", len(paths), "alternating 0/2")


def trial(seed):
    rng = Random(seed)
    pool = rng.choices(STATES, k=P)
    labels = [cell(x) for x in pool]
    totals = [Counter({k: n*M for k, n in Counter(labels).items()}) for _ in MODES]
    kernels = [proposal(pool, [k[0] for k in labels], flag) for flag in (False, True)]
    for _ in range(B-P):
        u = rng.choice(STATES)
        totals[0][cell(u)] += M
        fresh = rng.randrange(4) == 0
        rank = P - rng.randrange(1, TICKETS+1).bit_length()
        swap = rng.randrange(36)
        for total, (moves, paths) in zip(totals[1:], kernels):
            x = u if fresh else moves[rank][swap]
            total[cell(x)] += 1/probability(x, paths)
    return totals


def main():
    truth = Counter(map(cell, STATES))
    checks(truth)
    print("exact", sorted(truth.items()))
    groups = {"all": list(truth), "rare": [k for k in truth if truth[k] <= 12],
              "low": [k for k in truth if k[0] <= 4], "alternating": [(12, 0)]}
    samples = {g: [] for g in groups}
    for seed in range(310000, 310000+R):
        totals = trial(seed)
        for g, keys in groups.items():
            row = []
            for t in totals:
                est = [t[k]/B for k in keys]
                loss = sum(abs(log(max(1, v)/truth[k])) for k, v in zip(keys, est))
                sq = sum((v/truth[k]-1)**2 for k, v in zip(keys, est))
                row.append((loss/len(keys), est.count(0)/len(keys), sq/len(keys)))
            samples[g].append(row)
    print("mean abs log (floor 1), miss, relative RMSE; paired log delta +/- 1.96 SE")
    for g, rows in samples.items():
        print(g, len(groups[g]))
        for mode, col in zip(MODES, zip(*rows)):
            loss, miss, sq = map(mean, zip(*col))
            print(mode, "%.6f %.6f %.6f" % (loss, miss, sqrt(sq)))
        diff = [n[0]-e[0] for u, e, n in rows]
        print("novelty-energy %.7f +/- %.7f" % (mean(diff), 1.96*stdev(diff)/sqrt(R)))
    print("tests OK", R, B)


if __name__ == "__main__":
    main()
