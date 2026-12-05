"""Bounded checks for the raw square and diamond classification."""

from fractions import Fraction
from math import comb, factorial, lcm, prod
from operator import xor

from ruglab._orders.coordinates import diagonalize
from ruglab.symmetric_pre import coefficient_space

_SIDES = (8, 16, 32, 64)


def absdiff(a, b):
    return abs(a - b)


def orbit_half_shift(size, center):
    offset = int(center == "-1/2")
    half = size // 2
    shifted = ((i + half) % size for i in range(half + (center == "0")))
    return tuple(min(x, (-x - offset) % size) for x in shifted)


def modular_reflection_can_move(size, center, modulus):
    """Test whether any period-N coefficient word satisfies the modular reflection and moves."""
    _, generators = coefficient_space(size, center, modulus)
    partners = orbit_half_shift(size, center)
    columns = [
        tuple((word[i] + word[j] - word[0] - word[partners[0]]) % modulus for i, j in enumerate(partners))
        for word in generators
    ]
    restrictions, transform = diagonalize(columns, modulus)
    for j in range(len(generators)):
        scale = 1 << restrictions[j] if j < len(restrictions) else 1
        for i, partner in enumerate(partners):
            difference = sum(
                (word[i] - word[partner]) * row[j] for word, row in zip(generators, transform, strict=True)
            )
            if scale * difference % modulus:
                return True
    return False


def zero_wave(x, size):
    if x % 2 == 0:
        return 0
    return 1 if (x + size // 4) % size < size // 2 else -1


def even_binomial(x, j):
    if j == 0:
        return 1
    return comb(x + j, 2 * j) + comb(x + j - 1, 2 * j)


def zero_witness(size):
    quarter = size // 4
    scale = 1 << (size // 2 - 2)
    coefficients = []
    for x in range(quarter + 2):
        prior = sum(c * even_binomial(x, j) for j, c in enumerate(coefficients))
        coefficients.append((zero_wave(x, size) - prior) % 4)
    assert coefficients[-1] % 2 == 0

    # Clear odd denominators in the monic Newton products and restore their residues.
    scaled = [Fraction(scale * coefficients[0])]
    scaled.extend(Fraction(2 * scale * c, factorial(2 * j)) for j, c in enumerate(coefficients[1:], 1))
    odd_denominator = lcm(*(c.denominator for c in scaled))
    multiplier = odd_denominator * pow(odd_denominator, -1, 4)
    return tuple(c.numerator * (multiplier // c.denominator) for c in scaled)


def zero_residue(x, size, coefficients):
    modulus = 1 << (size // 2)
    value = modulus // 2
    product = 1
    for j, coefficient in enumerate(coefficients):
        value += coefficient * product
        product = (product * (x * x - j * j)) % modulus
    return value % modulus


def half_residue(x, size):
    modulus = 1 << (size // 2)
    t = x * (x + 1)
    product = prod(t - j * (j + 1) for j in range(size // 4))
    return (modulus // 4 + product) % modulus


def check_shape(vertical, horizontal, operation, *, diamond):
    size = len(vertical)
    half = size // 2
    raw = tuple(tuple(operation(a, b) for b in horizontal) for a in vertical)
    assert any(raw[y] != raw[y + half] for y in range(half))
    assert any(row[:half] != row[half:] for row in raw)
    has_half_diagonal = all(
        raw[y][x] == raw[(y + half) % size][(x + half) % size] for y in range(size) for x in range(size)
    )
    assert has_half_diagonal == diamond


def check_integer_coefficient_cutoff():
    for size in _SIDES:
        h = size // 2
        for center, base in (("0", 2 * size), ("-1/2", size)):
            for bits in range(base.bit_length() - 1, h):
                assert not modular_reflection_can_move(size, center, 1 << bits), (size, center, bits)

    for size in (*_SIDES, 128, 256):
        scale = 1 << (size // 2 - 2)
        coefficients = zero_witness(size)
        for x in range(-size, size):
            assert zero_residue(x, size, coefficients) == scale * (2 + zero_wave(x, size))
            half_bit = (x + size // 4) % size >= size // 2
            assert half_residue(x, size) == scale * (1 + 2 * half_bit)
        zero = tuple(zero_residue(x, size, coefficients) for x in range(size))
        half = tuple(half_residue(x, size) for x in range(size))
        for a, b in ((zero, zero), (half, half), (zero, half)):
            check_shape(a, b, absdiff, diamond=True)


def check_half_centered_xor():
    for size in _SIDES:
        linear = tuple(x * (x + 1) % size for x in range(size))
        doubled = tuple(2 * x * (x + 1) % (2 * size) for x in range(size))
        square = tuple((x * (x + 1)) ** 2 % (4 * size) for x in range(size))
        for word in (linear, doubled):
            check_shape(word, word, xor, diamond=True)
        check_shape(square, square, xor, diamond=False)


if __name__ == "__main__":
    check_integer_coefficient_cutoff()
    check_half_centered_xor()
    print("Verified the bounded ABSDIFF cutoffs, constructive witnesses through side 256, and XOR examples.")
