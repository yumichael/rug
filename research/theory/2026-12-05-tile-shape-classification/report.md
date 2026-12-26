# Square and diamond tile classification

The tables classify raw patterns with exact least horizontal and vertical periods $(N,N)$, for dyadic $N\ge8$. A square has only the axis translations on the $N$ by $N$ Cartesian torus. A diamond also repeats under $(N/2,N/2)$ and has half the area. **Either** means both shapes are attainable in the stated scope. The two independent coordinate reflections imply that a translation $(a,b)$ also gives pure translations $(2a,0)$ and $(0,2b)$, leaving the diagonal half-shift as the only possible extra translation. The split center is $0$ vertically and $-1/2$ horizontally.

## Fixed at family minimum

Let $r=\log_2 N$, $h=N/2$, and $e$ be the extra pre bits. A fixed base $B$ gives final pre-modulus $K=B\,2^e$. Check the exact periods at $K$. The [symmetric polynomial report](../2026-12-02-symmetric-pre-polynomials/report.md#axis-periods-and-the-minimum-pre-modulus) derives the family minima.

| Polynomial family    | Center       | Base $B$ | AND, OR, ADD, MULT, CLMUL | XOR                                   | ABSDIFF                                   |
| -------------------- | ------------ | -------: | ------------------------- | ------------------------------------- | ----------------------------------------- |
| Integer coefficients | $0$ or split |     $2N$ | Square                    | Square                                | Square below $e=h-r-1$, Either from there |
| Integer coefficients | $-1/2$       |      $N$ | Square                    | Diamond at $e=0,1$, Either at $e\ge2$ | Square below $e=h-r$, Either from there   |
| Integer-valued       | $0$ or split |      $2$ | Square                    | Square                                | Square at $e=0$, Either at $e\ge1$        |
| Integer-valued       | $-1/2$       |      $2$ | Square                    | Either                                | Either                                    |

For the integer-coefficient family, an ABSDIFF diamond first appears at the same final modulus $K=2^{N/2}$ for all three centers. The extra-bit counts differ because the fixed bases differ.

| Side $N$ | First extra bits for an ABSDIFF diamond, center $0$ or split | First extra bits, center $-1/2$ |
| -------: | -----------------------------------------------------------: | ------------------------------: |
|        8 |                                                            0 |                               1 |
|       16 |                                                            3 |                               4 |
|       32 |                                                           10 |                              11 |
|       64 |                                                           25 |                              26 |

**Fixed at $N$** uses the row for the same final $K$. Half-centered integer coefficients use the same extra-bit count. Center $0$ and split integer coefficients are empty at zero extra bits and use the family-minimum row with one fewer extra bit thereafter. Integer-valued polynomials start at $K=N\ge8$, where all shapes for their center are attainable.

## Polynomial-dependent, unrestricted precision, and other samplings

In the three symmetric rows, these shapes occur across all dyadic pre-moduli. The same shapes occur under **Polynomial-dependent** at each extra-bit count for either polynomial family.

| Pattern family                                                       | AND, OR, ADD, MULT, CLMUL | XOR     | ABSDIFF |
| -------------------------------------------------------------------- | ------------------------- | ------- | ------- |
| Full, center $0$                                                     | Square                    | Square  | Either  |
| Full, center $-1/2$                                                  | Square                    | Either  | Either  |
| Mixed centers                                                        | Square                    | Square  | Either  |
| Odd-odd even pre-powers, existing pre-modulus                        | Square                    | Diamond | Square  |
| Checkerboard-opposite even pre-powers, existing balanced pre-modulus | Diamond                   | Diamond | Diamond |

The [odd-odd domain](../2026-11-21-odd-odd-samplers/report.md#domain-and-finite-raw-family) gives the highest-bit toggle on its complete operand code set. This yields XOR diamonds and ABSDIFF squares by the same argument used for the half-centered coefficient minimum. The [checkerboard-opposite half-shift proof](../2026-11-12-2-checkerboard-head-tail/theory.md#1-one-half-period-graph-controls-both-axes) applies at the existing balanced modulus $K=N2^{\nu_2(q)}$ for even pre-power $q$. With displayed coordinates $i,j$, the independent reflections $i\mapsto-1-i$ and $j\mapsto1-j$ act by exchanging or negating and exchanging the operands. They give the same translation-lattice conclusion as for the full grid. Of the combiners grouped in the first column, the checkerboard-opposite comparison sampler supports OR and ADD.

These are existence results. A gallery work limit can prevent a draw from a nonempty space. For example, half-centered integer-coefficient XOR squares exist at $N=128$ with two extra bits, where the current exact fixed-modulus catalogue exceeds its work budget. The [source-only scaling note](../2026-12-02-symmetric-pre-polynomials/source-scaling.md) and [gallery comparison](../2026-12-02-symmetric-pre-polynomials/precision-and-shape.md) document sampler coverage.

## Cartesian shape criteria

AND and OR act by intersections of axis subsets at each bit, up to complementation. A joint shift preserving such a rectangle preserves each axis subset separately. ADD would require each axis difference to be a constant opposite to the other. Applying the half-shift twice forces each constant to vanish. MULT and CLMUL form outer products over the rationals or the field of binary rational functions. A joint shift would scale each axis by reciprocal constants whose squares are one. Nonnegative operands for MULT and characteristic two for CLMUL force the constants to be one. Exact axis periods then leave only squares for all five combiners. Each attains the requested periods at its family minimum.

XOR gives a diamond exactly when the half-shift XORs the same nonzero mask into every code on both axes. An axis centered at $0$ has a fixed reflection orbit at $N/4$, which forces the mask to vanish. ABSDIFF gives a diamond exactly when both half-shifts act as a common reflection of the numerical operand codes. Equivalently, for one integer sum $s$, each pair of half-shifted operands on either axis sums to $s$. The [shape criterion proof](../2026-12-02-symmetric-pre-polynomials/precision-and-shape.md#square-and-diamond-translation-lattices) derives this from equality of cross distances.

### Half-centered coefficient XOR

Write $P(x)=G(t)$ for $t=x(x+1)$ and $G\in\mathbb Z[t]$. The shift by $h$ changes $t$ by $h$ times an odd integer. At $K=N$ or $K=2N$, the higher Taylor terms vanish because $h^2$ is divisible by $K$. For even $t$, the derivative $G'(t)$ is constant modulo $4$ because it agrees with $G'(0)$. At $K=N$, eligibility requires that derivative to be odd. At $K=2N$, the shift by $N$ first forces it to be even, and exact period $N$ requires it to be $2$ modulo $4$. Thus the half-shift toggles the highest bit everywhere at both precisions.

At $K=4N$ use $P(x)=[x(x+1)]^2$. The shift by $N$ changes $t$ by a multiple of $N$ and changes $t^2$ by a multiple of $4N$. Under the shift by $h$, write the change in $t$ as $d=h(2x+h+1)$. Then $d$ has valuation $r-1$ and is constant modulo $8$. The change in $t^2$ is $d(2t+d)$. As $x$ varies, $2t+d$ takes both values $0$ and $4$ modulo $8$. Thus the code half-shift is the identity at some positions and a highest-bit toggle at others, giving an exact-period XOR square. Common left shifts of the operands preserve every raw equality and period, so a shape attained at one fixed modulus persists at all higher precisions.

### Exact ABSDIFF cutoff for integer coefficients

Suppose an ABSDIFF diamond exists at $K=2^m$ with $m<h$. The common reflection makes $P(x+h)+P(x)$ constant modulo $K$ on each axis. Since $\nu_2(h!)=h-1$, the monic falling factorial of degree $h$ vanishes modulo $K$ at each integer. Divide by this monic polynomial to represent $P$ modulo $K$ by a polynomial of degree below $h$. With $S$ the unit shift and $\Delta=S-1$, it follows that $\Delta^hP=0$ modulo $K$.

Since $h$ is a power of two, the middle binomial coefficients of $(1+z)^h$ are even. Put $L(z)=((1+z)^h-1-z^h)/2$. On sequences killed by $\Delta^h$, the operator $1+L(\Delta)$ is invertible because $L$ has zero constant term. Taking one forward difference of the constant reflection sum gives $2(1+L(\Delta))\Delta P=0$ modulo $K$, so $2\Delta P=0$. Then $S^hP-P=2L(\Delta)P=0$ modulo $K$. The resulting axis period $h$ excludes the target, so a diamond requires $m\ge h$.

At $K=2^h$, write $A=K/4$ and $b=N/4$. For center $-1/2$, the integer-coefficient polynomial below has period $N$ and takes the values $A,3A$ modulo $K$, exchanged by the half-shift.

$$
P(x)=A+\prod_{j=0}^{b-1}\bigl(x(x+1)-j(j+1)\bigr)=A+h!\binom{x+b}{h}.
$$

The binomial parity equals the bit at position $\log_2 h$ in $x+b$. At nonnegative inputs this follows by reducing the binomial generating function modulo two. The binomial addition identity extends it to negative inputs because adding $N$ preserves the coefficient modulo two when $h<N$. Since $h!$ has valuation $h-1$, it contributes a toggle of $2A$.

For center $0$, take the $N$-periodic word $f$ equal to zero on even inputs. On odd inputs it is $1$ when the residue of $x+b$ lies below $h$, and $-1$ otherwise. Its boundaries lie at even inputs, so $f(-x)=f(x)$. Also $S^hf=-f$, and $f$ modulo two is the parity of $x$. The binomial expansion gives $\Delta^hf=-2(1+L(\Delta))f$, so $\Delta^{h+2}f=0$ modulo four because $\Delta^2f=0$ modulo two.

Interpolate $f$ modulo four at $x=0,\ldots,b+1$ in the [even Newton basis](../2026-12-02-symmetric-pre-polynomials/report.md#integer-coefficients). Use the constant term and basis elements $Q_j(x^2)/D_j$ with $D_j=(2j)!/2$ for $j\ge1$. Their diagonal value at $x=j$ is one, giving integer coefficients $c_j$. The resulting even polynomial $R$ agrees with $f$ modulo four on $h+3$ consecutive integers by reflection. The constant $\Delta^{h+2}R$ therefore vanishes modulo four, and the recurrence extends agreement to every integer. Its leading term gives $\Delta^{h+2}R=2c_{b+1}$, so $c_{b+1}$ is even. For $j\le b$ the denominator valuation is at most $h-2$, and $\nu_2(D_{b+1})=h-1$. Multiplying $R$ by $A$ therefore leaves only odd denominators. Clear them with an odd common multiple, then multiply by its inverse modulo four to preserve $A R$ modulo $K$. Adding $2A$ gives an integer-coefficient even polynomial with residue word $2A+A f$.

Both witnesses reflect about $2A$ under the half-shift, and both change at some inputs, so they work on shared axes or together on split axes. At the fixed family minimum, ABSDIFF squares are also attainable. At center $0$, $x^2$ modulo $2N$ has fixed half-shift codes at $0$ and $2$ with distinct values. Those two fixed codes forbid a common reflection. This works for split with the other operand $2x(x+1)$ modulo $2N$. At the shared half center the minimum lies below the diamond cutoff. Left shifts preserve the square and diamond witnesses at every higher modulus.

### Integer-valued and polynomial-dependent shapes

The [orbit interpolation](../2026-12-02-symmetric-pre-polynomials/report.md#integer-valued-polynomials) realizes any reflection-invariant residue word. At the shared half center, a binary word marking just one orbit yields an XOR or ABSDIFF square. A binary word that switches values on every pair of half-shifted orbits yields a diamond for either combiner. Both types first qualify at modulus two. For center $0$ or split, binary ABSDIFF coincides with XOR and yields only squares. For a diamond, assign $0$ and $2$ to exchanged pairs and $1$ to fixed orbits, using a moved pair on each axis. This is a reflection about one and first qualifies at modulus four because the endpoints agree modulo two.

The same witness words can be lifted at the final modulus with any number of extra bits while preserving the residues at every lower modulus through the base. For the five square-only combiners, binary words and a full-period raw table give witnesses of the same kind. Clearing a common denominator shifts all precisions of a witness by the same number of bits and gives an integer-coefficient realization, as proved in the [polynomial-dependent equivalence](../2026-12-02-symmetric-pre-polynomials/precision-and-shape.md#equivalence-of-the-polynomial-dependent-families).

## Reproduction

From the repository root, run the [verification script](verify.py). It checks the integer-coefficient diamond cutoff with bounded modular elimination below the threshold and constructive witnesses at the threshold. It also checks the half-centered XOR examples.

```sh
PYTHONPATH=research/interactive research/interactive/.venv/bin/python research/theory/2026-12-05-tile-shape-classification/verify.py
```
