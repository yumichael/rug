# Pre-modulus and tile-shape comparisons

The raw field is evaluated on the original integer coordinates. Its least horizontal and vertical periods must both equal the dyadic side $N$. A class is the equality partition of that field on one Cartesian $N$ by $N$ torus, with fixed coordinates. The gallery pools classes across the checked combiners. Each class has weight one for equality draws and weight $(g-1)!$ for circular order draws with $g$ raw groups.

## Base and evaluation moduli

The fixed strategies choose the [family minimum](report.md#axis-periods-and-the-minimum-pre-modulus) or $N$ as the base $B$. The polynomial-dependent strategy chooses the first dyadic $B$ where the given polynomial or split pair and combiner attain both target periods. Given $e$ extra bits, all strategies evaluate at $K=2^e B$ and test both periods at $K$. With a fixed base, a polynomial can first become eligible at the evaluation modulus. Fixed strategies with the same evaluation modulus have identical class support. An evaluation modulus below the family minimum gives an empty space.

For shared operands, the raw field recovers the operand equivalence through identical rows. For split ADD, XOR, ABSDIFF, MULT, and CLMUL an eligible raw field also forces each operand to have period $N$. For the products, one nonzero opposite operand suffices to distinguish operand codes. For ABSDIFF the vector of distances to two distinct opposite codes is injective. Both conditions follow from the least periods along both axes. Split AND and OR can hide a bit of an operand whenever the opposite operand's bit is constant and absorbing. Each visible bit plane is separately periodic. For integer-valued polynomials one may replace hidden operand planes by constants and lift the resulting periodic words. For integer coefficients at higher precision, the bounded catalogue tests the raw field over the complete natural period rectangle. A saved witness can retain an operand lookup longer than the raw tile.

At the split coefficient minimum $K=2N$, the vertical operand already has period dividing $N$. If the horizontal operand lacks period $N$, the shift by $N$ flips its top bit everywhere. Hiding that bit with AND or OR also hides vertical period $N$, since only the top bit can distinguish a vertical half-shift. Thus the catalogue with both operand periods equal to $N$ is complete at that minimum.

### Equivalence of the polynomial-dependent families

The integer-coefficient and integer-valued families have the same polynomial-dependent raw supports for each center, combiner, extra-bit count and shape. Take one shared integer-valued witness or a split pair and clear all denominators with a common multiple $2^d u$ for odd $u$. Multiply the resulting polynomials by an integer inverse of $u$ modulo the original evaluation modulus. At every precision up to the original final precision, adding $d$ bits produces exactly the old residues shifted left by $d$. Below that offset both operands are zero. Each of the seven combiners preserves the equality partition under a common left shift. The first qualifying dyadic precision and the final precision thus both shift by $d$. The integer-coefficient family is contained in the integer-valued family, proving the other inclusion. The gallery stores exact shifted residue witnesses for integer coefficients. The exhibited modulus can be large because the orbit interpolation supplies a degree and denominator bound.

## Square and diamond translation lattices

The two coordinate reflections conjugate a translation $(a,b)$ to $(a,-b)$ and $(-a,b)$. A translational symmetry therefore implies pure shifts $(2a,0)$ and $(0,2b)$. The least axis periods force $a$ and $b$ to be multiples of $N/2$. This leaves the diagonal half-shift $(N/2,N/2)$ as the sole possible extra translation on the Cartesian torus. A square has no extra translation. A diamond has that half-shift and half the area of the Cartesian tile.

For AND and OR each nonconstant bit plane is the indicator of a product of two axis subsets, up to taking its complement. A joint shift preserving that product preserves both subsets separately. A field of axis period $N$ from those combiners is square. For ADD, joint invariance would make each axis difference a constant opposite to the other. Applying the half-shift twice forces both constants to be zero. For MULT and CLMUL, view the table as an outer product over the rationals or over the field of binary rational functions. Joint invariance preserves the nonzero supports and forces the two factors to scale by reciprocal constants. The scales square to one, hence equal one for nonnegative ordinary operands and in characteristic two. Thus these combiners also give squares.

XOR gives a diamond exactly when both operand half-shifts XOR the same nonzero mask into every code. A center-zero axis with $N\ge4$ has a fixed reflection orbit at $N/4$, forbidding that mask. For ABSDIFF, choose a moved pair $a,a'$ and a moved pair $b,b'$ on opposite axes. Squaring the conditions $\lvert a-b\rvert=\lvert a'-b'\rvert$ and $\lvert a-b'\rvert=\lvert a'-b\rvert$ gives $a+a'=b+b'$. A fixed code on either axis must be the midpoint of that same sum. Both half-shifts therefore act by one common reflection on their operand codes. Conversely, a common reflection preserves all cross distances. At the half-centered coefficient minimum, the half-shift toggles the highest code bit. This is the XOR mask and is a reflection in the ordered set of codes only when there are two codes, at $N=4$. Every other combiner at that minimum gives a square except the binary ABSDIFF case.

### Counting fixed-modulus shapes

For fixed-modulus integer-valued draws, identical rows and columns recover the spatial operand classes and the reduced table. Every numbering of $r$ row classes and $c$ column classes gives one equivalent description. The split counting denominator is $r!c!$, and a shared table uses one denominator $r!$. A candidate diamond action on the reduced table comes from a common XOR mask or common distance reflection. For source half-shift with $f$ fixed points and $t$ pairs, and target involution with $u$ fixed labels and $v$ pairs, the count of equivariant surjections is

$$
\sum_{i=0}^{u}\sum_{j=0}^{v}(-1)^{i+j}\binom{u}{i}\binom{v}{j}(u-i)^f\bigl(u-i+2(v-j)\bigr)^t.
$$

This is inclusion-exclusion over omitted target cycles. For a nonidentity action, surjectivity guarantees the axis half-shift is visible. Distinct choices of action count disjoint words because a surjection determines its induced action. A split table multiplies the two axis counts for each common action. A square count subtracts the diamond count from the full exact-period count. The sampler selects with these exact counts and draws surjective words conditioned on the chosen shape. The work limit for square rejection is checked across the whole catalogue before selecting a class. For a fixed coefficient catalogue, the raw diagonal-shift test filters classes before counting.

## Polynomial-dependent samplers

### Bitwise planes and XOR kernels

For AND, OR and XOR the equality partition is the common refinement over raw bit planes. A plane which gives no strict refinement can be removed. Start with all admissible binary planes. Close the set of lower partitions under strict refinement while retaining at least one invisible axis half-shift. The next plane must distinguish both half-shifts for the first time. Add up to $e$ strict refinements above that plane and pad with constant planes to reach the selected evaluation precision. This gives a finite exact catalogue for checked subsets of the bitwise combiners. The number of intermediate partitions can exceed the work limit even for modest sides.

For XOR, anchor the first orbit code at zero, use formal independent binary coordinates for the rest, and represent a realization by the kernel $U$ of the map from formal to actual codes. In split, the two axes are independently anchored with disjoint formal coordinates. Let $E$ be the differences of formal pair sums. Two realizations yield the same raw XOR partition if and only if they have the same observable subspace $U_{\mathrm{obs}}=\mathrm{span}(U\cap E)$, which can be a proper subspace of $U$ when $U$ contains relations of weight $5$ or higher (see [source-only exact scaling](source-scaling.md#observable-xor-kernels-and-sidon-set-hidden-relations)). In the quotient modulo $U$, let $H_y$ and $H_x$ be the spans of the operand half-shift differences. For a shared polynomial these are the same span.

A quotient is realizable with $e$ extra bits if both spans are nonzero and the smaller dimension is at most $e+1$. For necessity, at the precision just below the first qualifying one, one axis is still invisible. Its span therefore maps into the triggering bit and the $e$ bits above it. For sufficiency, put a smaller span in the highest available directions. If the other span lies inside it, choose the first exposed direction to detect that other span too. Otherwise the low bits already detect the other axis. This produces an exact minimum for the witness.

For half-centered XOR diamonds, collapse each orbit doublet to one formal code and reserve a common toggle direction. There are $N/4-1$ independent directions besides the toggle. In this reduced space, all vectors of Hamming weight up to four arise as differences of two formal pair sums. A kernel whose projection is $U$ is the graph of a binary linear functional on $U$, since the toggle must survive. Each canonical projected kernel contributes $2^{\dim U}$ classes. The number of raw groups is twice the number of distinct projected pair sums modulo $U$. The gallery enumerates only the projected kernels, so the complete diamond scope reaches $N=32$. Its support is independent of the extra-bit count because one triggering direction suffices and every higher bit can be constant.

### Absolute-distance diamonds

At a witness's first qualifying modulus $2T$, the lower $T$ residues of the two codes in each reflected pair agree on the shared axis or on at least one of the two split axes. Call an axis which first qualifies at $2T$ the triggering axis.

For shared operands, write the reflected codes as $c\pm jT/2$ at the final precision $2^{e+1}T$. A pair must have separation divisible by $T$, so $j$ is an integer with $0\le j<2^{e+1}$. At least one $j$ is odd because the period becomes exact at $2T$. Conversely any such signed magnitude word in reflection pairs is realized at $T=2$ by placing the midpoint at $2^{e+1}-1$. The signs swap under the half-shift. The reflected distance table is unchanged up to scaling. A center-zero axis also uses the midpoint at its fixed orbit.

For split, normalize magnitudes in units of $T/2$. The triggering axis uses the integer grid just derived. The other axis can already distinguish its half-shift at a lower precision and can have dyadic fractions among its magnitudes. Two cross distances agree exactly when the signed codes on the other axis differ by an integer or sum to an integer, with that integer determined by the triggering-axis codes. Thus it suffices to preserve each signed code's integer part and its fractional class $\lbrace f,1-f\rbrace$. Keep the integral and half-integral fractions and replace each other class by a distinct dyadic representative in $(0,1/2)$ and its complement. With at most $s$ reflection pairs on the other axis, a grid denominator $D>2s$ suffices. Choose $T=2D$ and a common integer midpoint. This preserves all raw equalities and the first jointly qualifying modulus. The bounded catalogue enumerates both assignments of triggering axis, deduplicates the resulting reduced tables and uses the same equivariant-surjection counts as the fixed-modulus shapes.

For pooled XOR and ABSDIFF diamonds at the shared half center, an ABSDIFF table is also reachable by XOR exactly when the binary span of its equality constraints forces no extra equality between distinct raw groups. Removing those table classes from the ABSDIFF count makes the two contributions disjoint.

Shared distance tables are deduplicated up to simultaneous row and column permutation. The multiset of raw-group multiplicities incident to each vertex is invariant under relabeling. Canonicalization only permutes vertices with the same multiset, compares first-occurrence keys and counts the ties at the minimum key. The number of ties is the table automorphism count. Each automorphism commutes with the table's unique nontrivial reflection action. Dividing the count of equivariant spatial assignments by the automorphism count therefore counts each realized partition once. This avoids enumerating all labelings of the distance codes.

### Verified polynomial-dependent diamond counts

With all seven combiners checked, both polynomial families give these class counts. XOR contributes only at the shared half center. The split size-32 catalogue exceeds the work budget with the current rectangular enumeration. For split at side 8, zero extra bits gives 240 classes.

| Side | Center | Zero extra bits | One extra bit | Two extra bits |
| ---: | :----- | --------------: | ------------: | -------------: |
|   32 | $0$    |           3,280 |     2,734,276 |  1,165,618,180 |
|   32 | $-1/2$ |         387,329 |     3,085,813 |  1,060,538,293 |

### Remaining scopes and an ADD alternative

The complete polynomial-dependent square and unrestricted-shape unions involving ADD, ABSDIFF or either product are open in the workbench outside the two-orbit case. The unconstrained-precision support bounds in the [original analysis](report.md#a-finite-bound-for-the-unrestricted-union) do not preserve where the first qualifying modulus occurs. Fixed-modulus residue and coefficient catalogues also have finite work and memory budgets. The gallery distinguishes an exact empty-space result from these limits and from missing complete algorithms.

A separate, exactly sampled square family uses shared half-centered ADD with $t=N/4$ reflection half-shift pairs. Partition those pairs into $b\ge3$ low-code blocks. Give each block a distinct power of three as its low residue. In each reflection pair put both high flags 0 and 1 and choose their orientation. Choose a triggering bit $H$ larger than any sum of two low residues. The raw ADD table is indexed by an unordered pair of low blocks and the sum of the two flags, with $3b(b+1)/2$ groups. Its first qualifying modulus is $2H$, and the same word remains eligible with extra bits. The reflection invariant integer-valued lift and common denominator shift realize the same class in both polynomial families.

The raw ADD partition recovers equality of ordered operand differences from equalities of pair sums. After collapsing repeated rows, differences $H$ and $-H$ each occur $b$ times. Each other nonzero difference occurs at most twice because the signed differences of distinct powers of three are unique. The two most frequent nonzero difference classes identify the low-block pairs and their flag orientation up to one common reversal. Thus this family contains $S(t,b)2^{t-1}$ classes with $b$ blocks. Sample $b$ with those weights, choose a uniform set partition and anchor the orientation in one reflection pair. Multiplying by the usual factorial gives circular order draws. This provides a scalable exact alternative for square ADD patterns. It is a separate family with a reproducible sampler in the verification script.

## Reproduction

From the repository root, run the independent small-domain catalogue checks and the side-32 ADD example.

```sh
PYTHONPATH=research/interactive research/interactive/.venv/bin/python research/theory/2026-12-02-symmetric-pre-polynomials/verify_precision_and_shape.py
```
