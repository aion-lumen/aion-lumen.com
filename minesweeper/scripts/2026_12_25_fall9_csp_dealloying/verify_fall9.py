#!/usr/bin/env python3
"""Synthetic controls, no experimental data. Python 3.8+, standard library."""
from itertools import combinations, permutations, product
import unittest

D = range(4)  # A,B,C,D in cyclic order
I, N, O = 1, 2, 4  # equal, neighbouring, opposite
ALL = 7
atoms = (I, N, O)
masks = range(8)
edges = ((0, 1), (1, 2), (0, 2))
# Independent physical toy rule: adjacency list, no algebraic operations.
near = ({1, 3}, {0, 2}, {1, 3}, {0, 2})


def direct(a, b):
    return I if a == b else N if b in near[a] else O


def colour(a, b):
    return (I, N, O, N)[(a-b) % 4]


relations = [frozenset((x, y) for x in D for y in D if colour(x, y) & m)
             for m in masks]


def compose(a, b):
    pairs = frozenset((x, z) for x, y in relations[a]
                      for w, z in relations[b] if y == w)
    return relations.index(pairs)  # failure means lack of closure


table = [[compose(a, b) for b in masks] for a in masks]


def pc(n, rules):
    """Fixed point for symmetric constraints. Nonempty need not mean SAT."""
    r = [[I if i == j else ALL for j in range(n)] for i in range(n)]
    for (i, j), m in rules.items():
        r[i][j] &= m
        r[j][i] &= m
    while True:
        changed = False
        for i, j, k in product(range(n), repeat=3):
            m = r[i][j] & table[r[i][k]][r[k][j]]
            if not m:
                return None
            if m != r[i][j]:
                r[i][j] = r[j][i] = m
                changed = True
        if not changed:
            return r


def solutions(n, rules, classify):
    return {p for p in product(D, repeat=n)
            if all(classify(p[i], p[j]) & m for (i, j), m in rules.items())}


def triples(values):
    """Exhaustive solver equivalence on 3 variables, no sampling experiment."""
    local = accepted = count = 0
    for labels in product(values, repeat=3):
        rules = dict(zip(edges, labels))
        expected = solutions(3, rules, direct)
        r = pc(3, rules)
        actual = set() if r is None else solutions(
            3, {(i, j): r[i][j] for i, j in edges}, colour)
        if (r is not None) != bool(expected) or actual != expected:
            raise AssertionError((labels, expected, actual))
        local += bool(expected)
        accepted += r is not None
        count += len(expected)
    return len(values)**3, local, accepted, count


def paths(arcs):
    return {a+b+c for a, b, c in product('ABC', repeat=3)
            if (a, b) in arcs and (b, c) in arcs}


class Check(unittest.TestCase):
    def test_algebra(self):
        self.assertEqual(len(set(relations)), 8)
        self.assertEqual(relations[ALL], set(product(D, repeat=2)))
        self.assertEqual(relations[I], {(x, x) for x in D})
        for a in masks:
            self.assertEqual(relations[a], {(y, x) for x, y in relations[a]})
            self.assertEqual(relations[a ^ ALL], relations[ALL] - relations[a])
            self.assertEqual((table[I][a], table[a][I]), (a, a))
        for a, b, c in product(masks, repeat=3):
            self.assertEqual(table[table[a][b]][c], table[a][table[b][c]])
            self.assertEqual(table[a][b | c], table[a][b] | table[a][c])
            self.assertEqual(table[a][b], table[b][a])
        self.assertEqual([[table[a][b] for b in atoms] for a in atoms],
                         [[I, N, O], [N, I | O, N], [O, N, I]])

    def test_homogeneous(self):
        def iso(u, v):
            return all(colour(u[i], u[j]) == colour(v[i], v[j])
                       for i, j in combinations(range(len(u)), 2))
        autos = [p for p in permutations(D) if iso(D, p)]
        self.assertEqual(len(autos), 8)
        for k in range(5):
            for u in combinations(D, k):
                for v in permutations(D, k):
                    if iso(u, v):
                        self.assertTrue(any(tuple(p[i] for i in u) == v for p in autos))

    def test_three_bounded(self):
        # Embeddings are injective. Partition, loops, union semantics and
        # symmetry are local on <=2 vertices. A minimal obstruction has <=5
        # vertices since the domain has size 4. Only N/O off-diagonal remain.
        for n in range(1, 6):
            pairs = list(combinations(range(n), 2))
            images = {tuple(direct(p[i], p[j]) for i, j in pairs)
                      for p in permutations(D, n)}
            for labels in product((N, O), repeat=len(pairs)):
                r = dict(zip(pairs, labels))
                ok = all(table[r[i, j]][r[j, k]] & r[i, k]
                         for i, j, k in combinations(range(n), 3))
                self.assertEqual(ok, labels in images)

    def test_chains(self):
        for k in (3, 4):
            v = range(k)
            adj = {(i, j) for i in v for j in v if abs(i-j) == 1}
            far = {(i, j) for i in v for j in v if abs(i-j) > 1}
            comp = {(i, j) for i, x in adj for y, j in far if x == y}
            self.assertIn((1, 0), comp)
            self.assertNotIn((0, 1), comp)
            orbit = {p[0] for p in permutations(v)
                     if {(p[i], p[j]) for i, j in adj} == adj}
            self.assertEqual(orbit, {0, k-1})

    def test_inequality(self):
        self.assertEqual(relations[N | O], {(i, j) for i in D for j in D if i != j})
        # Direct checks of the hypotheses of Corollary A.11 on C4.
        for a in (N, O):
            self.assertFalse(table[a][a] & a)
        self.assertTrue(solutions(3, {e: N | O for e in edges}, direct))

    def test_four_vertices(self):
        pairs = tuple(combinations(D, 2))
        # Each assignment satisfies exactly the networks containing its
        # atom on every edge. Union over all assignments is the exact oracle.
        feasible = set()
        supersets = {a: [m for m in masks if m & a] for a in atoms}
        for p in product(D, repeat=4):
            feasible.update(product(*(supersets[direct(p[i], p[j])] for i, j in pairs)))
        for labels in product(range(1, 8), repeat=6):
            self.assertEqual(pc(4, dict(zip(pairs, labels))) is not None,
                             labels in feasible, labels)

    def test_disjunction(self):
        rules = {e: N | O for e in combinations(range(5), 2)}
        self.assertIsNotNone(pc(5, rules))
        self.assertFalse(solutions(5, rules, direct))

    def test_kinetics(self):
        f = {('A', 'B'), ('B', 'C')}
        rev = {(b, a) for a, b in f}
        self.assertEqual(paths(f), {'ABC'})
        self.assertEqual(paths(f | rev), {'ABC', 'ABA', 'BAB', 'BCB', 'CBA', 'CBC'})
        self.assertEqual(paths(f & rev), set())

    def test_triples(self):
        self.assertEqual(triples(atoms), (27, 10, 10, 64))
        self.assertEqual(triples(range(1, 8)), (343, 299, 299, 4096))


if __name__ == '__main__':
    suite = unittest.defaultTestLoader.loadTestsFromTestCase(Check)
    if not unittest.TextTestRunner(verbosity=2).run(suite).wasSuccessful():
        raise SystemExit(1)
    print('Composition I,N,O (bit masks 1,2,4)')
    for a in atoms:
        print(*(table[a][b] for b in atoms))
    print('n=3: networks, exact SAT, PC accepted, (network, assignment) pairs')
    for v in (atoms, range(1, 8)):
        print(triples(v))
    print('n=4: 7^6 networks agree. K5: PC accepts, no 4-colouring. Directed ABC: 1 path; symmetric closure: 6.')
