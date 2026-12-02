
from sympy import Poly, symbols, factorint


x = symbols('x')


def calculate_s(a, b, c, p, n):
    s = [0, 0, 1]

    for i in range(3, n + 1):
        s.append((a * s[i - 1] - b * s[i - 2] - c * s[i - 3]) % p)

    return s[n]


def poly_power(base, n, f):
    result = Poly(1, x, modulus=f.get_modulus())

    while n > 0:
        if n % 2 == 1:
            result = (result * base).rem(f)

        base = (base * base).rem(f)
        n //= 2

    return result


def coefficients(f, p):
    return [int(f.nth(i)) % p for i in range(3)]


def butler(f, p):
    gcd = f.gcd(f.diff())

    print('НОД(f, f\') =', gcd.as_expr())

    if gcd.degree() != 0:
        return False

    X = Poly(x, x, modulus=p)

    alpha1 = poly_power(X, p, f) - X
    alpha2 = poly_power(X, 2 * p, f) - X ** 2

    u = coefficients(alpha1, p)
    v = coefficients(alpha2, p)

    B = [
        [0, u[0], v[0]],
        [0, u[1], v[1]],
        [0, u[2], v[2]]
    ]

    print('Матрица Батлера:')

    for row in B:
        print(row)

    rank = 0

    if any(u) or any(v):
        rank = 1

    for i in range(3):
        for j in range(i + 1, 3):
            if (u[i] * v[j] - u[j] * v[i]) % p != 0:
                rank = 2

    print('Ранг матрицы:', rank)

    return rank == 2


def find_roots(f, p):
    X = Poly(x, x, modulus=p)

    roots = [
        X,
        poly_power(X, p, f),
        poly_power(X, p ** 2, f)
    ]

    return [coefficients(root, p) for root in roots]


def find_period(f, p):
    X = Poly(x, x, modulus=p)
    one = Poly(1, x, modulus=p)

    T = p ** 3 - 1

    factors = set(factorint(p - 1))
    factors.update(factorint(p ** 2 + p + 1))

    for q in sorted(factors):
        while T % q == 0:
            if poly_power(X, T // q, f) != one:
                break

            T //= q

    return T


a = 412 # Номер группы и подгруппы
b = 26 # Последние две цифры года
c = 10 # Номер в журнале

p_values = [
    43,
    101,
    2027,
    12097171,
    10461401807,
    53233938250151360833
]

for p in p_values:
    print('\n\n')
    print('p =', p)

    s = calculate_s(a, b, c, p, 2027)
    print('S_2027 =', s)

    f = Poly(x ** 3 - a * x ** 2 + b * x + c, x, modulus=p)
    print('Характеристический многочлен:', f.as_expr())

    if not butler(f, p):
        print('Многочлен приводим')

        roots = f.ground_roots()

        print('Корни в GF(p):', [int(r) % p for r in roots])

        continue

    print('Многочлен неприводим')

    roots = find_roots(f, p)

    print(f'Корни в GF({p}^3):')

    for i, (d0, d1, d2) in enumerate(roots, 1):
        print(f'Корень {i}: {d0} + {d1}α + {d2}α²')

    print('Период p^3 - 1:', p ** 3 - 1)
    print('Главный период:', find_period(f, p))
