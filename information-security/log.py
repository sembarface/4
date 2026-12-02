from math import isqrt, gcd
from bisect import bisect_left


def baby_step_giant_step(g, a, p):
    n = p - 1
    m = isqrt(p) + 1
    b = pow(g, m, p)

    u = [pow(b, i, p) for i in range(1, m + 1)]
    table = sorted((value, i) for i, value in enumerate(u, 1))
    v = []

    print(f"m = {m}, b = {b}")
    print("u:", u)

    for j in range(1, m + 1):
        value = a * pow(g, j, p) % p
        v.append(value)

        pos = bisect_left(table, (value, 0))

        if pos < len(table) and table[pos][0] == value:
            i = table[pos][1]
            x = (m * i - j) % n

            print("v:", v)
            print(f"i = {i}, j = {j}")

            return x


def factorize(value, S):
    powers = []

    for q in S:
        power = 0

        while value % q == 0:
            value //= q
            power += 1

        powers.append(power)

    if value == 1:
        return powers

    return None


def solve_system(matrix, n):
    matrix = [row.copy() for row in matrix]
    t = len(matrix[0]) - 1

    for i in range(t):
        pivot = next(
            (j for j in range(i, len(matrix))
             if gcd(matrix[j][i], n) == 1),
            None
        )

        if pivot is None:
            return None

        matrix[i], matrix[pivot] = matrix[pivot], matrix[i]

        inv = pow(matrix[i][i], -1, n)
        matrix[i] = [value * inv % n for value in matrix[i]]

        for j in range(len(matrix)):
            if j != i:
                c = matrix[j][i]

                matrix[j] = [
                    (a - c * b) % n
                    for a, b in zip(matrix[j], matrix[i])
                ]

    return [matrix[i][-1] for i in range(t)]


def index_calculus(g, a, p):
    n = p - 1
    S = [2, 3, 5, 7]
    t = len(S)
    c = 10
    matrix = []

    print("Факторная база:", S)

    for k in range(1, n):
        value = pow(g, k, p)
        powers = factorize(value, S)

        if powers is not None:
            matrix.append(powers + [k])

            print(f"k = {k}, g^k mod p = {value}, "
                  f"степени = {powers}")

        if len(matrix) >= t + c:
            logs = solve_system(matrix, n)

            if logs is not None:
                break
    else:
        return None

    for q, log in zip(S, logs):
        print(f"log_{g}({q}) = {log}")

    for k in range(n):
        value = a * pow(g, k, p) % p
        powers = factorize(value, S)

        if powers is not None:
            print(f"k = {k}, a*g^k mod p = {value}, "
                  f"степени = {powers}")

            return (
                sum(b * log for b, log in zip(powers, logs)) - k
            ) % n


for g, a, p in [(11, 155, 251), (7, 97, 263)]:
    print(f"\n{g}^x = {a} (mod {p})")

    print("\nМетод шаг младенца — шаг великана")
    x = baby_step_giant_step(g, a, p)
    print(f"x = {x}")
    print(f"Проверка: {pow(g, x, p)}")

    print("\nАлгоритм исчисления порядка")
    x = index_calculus(g, a, p)
    print(f"x = {x}")
    print(f"Проверка: {pow(g, x, p)}")