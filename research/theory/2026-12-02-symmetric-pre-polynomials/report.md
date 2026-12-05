# Raw equality sampling for symmetric pre-polynomials

Apply one shared polynomial $P$ to both original integer coordinates and take least nonnegative residues modulo a dyadic pre-modulus $K$. Combine the residues with AND, OR, XOR, ADD, ABSDIFF, MULT, or CLMUL using ordinary unreduced outputs. The domain is a full Cartesian tile with requested least axis periods $(N,N)$, where $N=2^r$ and $r\ge1$. The reflection is either $R(x)=-x$ or $R(x)=-1-x$. A raw equality partition groups positions with exactly equal combiner outputs. Coordinates stay fixed throughout, so a translated or rotated pattern can be a different class. The gallery's post-lookup assigns one distinct level per raw group.

The [pre-modulus and tile-shape comparison](precision-and-shape.md) extends these constructions to fixed or polynomial-dependent base moduli and shape-conditioned sampling, and [source-only exact scaling](source-scaling.md) documents the source-only group-orbit, unordered-residue, diamond, and XOR-quotient samplers for the shared centers.

## Axis periods and the minimum pre-modulus

Write $a(x)=P(x)\bmod K$. The equivalence between identical raw rows is exactly equality of the corresponding operands. For AND, OR, ADD, MULT, and CLMUL, equal rows at $x$ and $y$, evaluated in columns $x$ and $y$, force their two diagonal values to agree by commutativity. Each of those diagonal maps is injective on nonnegative operands. For CLMUL it is squaring in $\mathbb F_2[X]$. For XOR and ABSDIFF, the comparison in column $x$ already distinguishes zero from a nonzero result. Thus the least axis periods of the raw field are the least period of $a$, for every combiner. The same holds after any injective assignment of levels. For a known period $N$, test for any difference under the shift $N/2$ to certify that $N$ is least.

The family-wide minimum dyadic pre-moduli are:

| Symmetry center | Integer coefficients           | Integer-valued |
| --------------- | ------------------------------ | -------------- |
| $0$, $N=2$      | $2$                            | $2$            |
| $0$, $N\ge4$    | $2N$, witnessed by $x^2$       | $2$            |
| $-1/2$, $N=2$   | Impossible                     | Impossible     |
| $-1/2$, $N\ge4$ | $N$, witnessed by $x(x+1)$     | $2$            |

An invariant integer-coefficient polynomial is $G(t(x))$ with $G\in\mathbb Z[t]$, where $t(x)=x^2$ at center zero and $t(x)=x(x+1)$ at center $-1/2$. For the second center, subtract the leading integer coefficient times the corresponding power of $t$. The remaining invariant polynomial has lower degree and any nonconstant invariant has even degree. Induction proves the assertion. Every integer-coefficient polynomial has period $K$ modulo $K$, ruling out $K<N$. At center zero and $N\ge4$, the difference $t(x+N/2)-t(x)=(N/2)(2x+N/2)$ is divisible by $N$ for every $x$, with valuation exactly $r$ for some $x$. The shift $N$ gives a difference divisible by $2N$. At the half center the shift $N/2$ gives $(N/2)(2x+N/2+1)$, whose valuation is $r-1$ for every $x$ when $N\ge4$. At $N=2$ the half-center reflection exchanges the two residues and forces equality. The integer-valued minima follow from the orbit interpolation below and the fact that a binary word marking just the orbit of zero has least period $N$ in each feasible case.

For a specified nonconstant integer-valued polynomial $P$ of degree $d$, define

$$
b(h)=\min_{0\le i<d}\nu_2(P(i+h)-P(i)),\qquad \nu_2(0)=\infty.
$$

A shift $h$ is a period modulo $2^m$ exactly when $m\le b(h)$. The difference polynomial has degree at most $d-1$. Newton interpolation at $d$ consecutive integers expresses it in the binomial basis with coefficients that are integer combinations of those $d$ values. Binomial polynomials take integer values at every integer, including negative arguments. Thus the valuation minimum computed on those samples holds globally. The precisions for least period $N$ are exactly $b(N/2)<m\le b(N)$. When this interval is nonempty, the minimum for this particular polynomial is $2^{1+b(N/2)}$. This criterion concerns the period. Increasing $K$ for a fixed polynomial can expose additional raw groups or change their relations.

## Finite operand coordinates at fixed precision

### Integer coefficients

Set $t_j=t(j)$ and $Q_j(t)=\prod_{0\le i<j}(t-t_i)$, with $Q_0=1$. These monic Newton products form an integral basis for $\mathbb Z[t]$. Every $Q_j(t(x))$ is divisible on integer inputs by its diagonal value $D_j=Q_j(t_j)$. At center $-1/2$, $D_j=(2j)!$ and the quotient is $\binom{x+j}{2j}$. At center zero, $D_j=(2j)!/2$ for $j>0$ and the quotient is $\binom{x+j}{2j}+\binom{x+j-1}{2j}$. Use $D_0=1$ in both cases. These identities follow by factoring the products into consecutive linear factors.

The Newton coefficient of $Q_j$ has $\max(0,m-\nu_2(D_j))$ effective bits modulo $K=2^m$. Terms with zero effective bits vanish at every integer. Evaluating at $x=0,1,\ldots$ gives a triangular system with diagonal $D_j$, so the effective digits index distinct functions on all integers. The degree bound is complete for arbitrary integer polynomials. The factorial valuations follow from $\nu_2(n!)=n-s_2(n)$, where $s_2$ counts ones in the binary expansion.

At large $K$, a degree-bounded modular function can have a period longer than $N$. Impose the linear congruence $P(i+N)-P(i)=0\pmod K$ for as many consecutive inputs $i$ as the degree test requires. Apply the workbench's dyadic elimination to these difference columns. A pivot of valuation $v$ requires its transformed coefficient to be a multiple of $2^{m-v}$. Evaluate the resulting kernel generators on the reflection representatives and reduce their image to independent dyadic generators. The resulting mixed-radix index visits every distinct period dividing $N$ operand word once. The half-shift test retains exactly the requested periods. The retained words are the difference between the period dividing $N$ and period dividing $N/2$ submodules, so the two image sizes also give their exact count.

### Integer-valued polynomials

Every reflection-invariant word $f$ on $\mathbb Z/N\mathbb Z$ lifts to an exactly symmetric integer-valued polynomial modulo any $K=2^m$. To see this, let $S$ shift a periodic word by one and $\Delta=S-1$. Since $S^N=1$ and the interior binomial coefficients of $(1+z)^N$ are even, $\Delta^N f$ is even. Iterating, $\Delta^{N(m+1)}f=0\pmod{2K}$. Let $D=N(m+1)-1$ and use the Newton polynomial

$$
B(x)=\sum_{j=0}^{D}(\Delta^j f)(0)\binom{x}{j}.
$$

The Newton shift identity gives $B(x)=f(x)\pmod{2K}$ for nonnegative $x$. The recurrence $\Delta^{D+1}=0\pmod{2K}$ extends the agreement backwards because the coefficient of the earliest value is a unit. Hence $P(x)=(B(x)+B(R(x)))/2$ is exactly symmetric as a polynomial, integer-valued because the two summands always have the same parity, and agrees with $f$ modulo $K$. This gives a degree bound and an explicit witness. The generalized binomial expansion uses the conventions in the [NIST Digital Library of Mathematical Functions](https://dlmf.nist.gov/4.6.ii).

The independent coordinates are simply one residue in $[0,K)$ per reflection orbit. There are $q=N/2+1$ orbits at zero and $q=N/2$ at the half center. If $q'$ counts the orbits after imposing the half-shift, $K^q-K^{q'}$ words have least period $N$. The gallery stores their periodic residue words. The formulas here recover polynomial representatives when needed.

## Sampling distinct partitions

Commutativity and the two coordinate reflections determine the whole tile from the triangle of unordered pairs of reflection representatives, including the diagonal. Replace each raw label by its first-occurrence index in that triangle. The resulting byte representation uses the narrowest integer type for the group count. Two keys are equal exactly when the spatial partitions agree. The finite catalogue keeps one witness per key across the checked combiners. Complementing all operands in $[0,K)$ exchanges AND and OR, preserves the XOR and ABSDIFF partitions, and preserves both polynomial families and the least period. The catalogue uses these facts to avoid redundant jobs. It assigns every retained key weight one in the raw equality strategies.

At minimum precision for integer-valued polynomials the operands are binary, giving a direct sampler without any catalogue. An exact-period bipartition of the coordinate reflection orbits is indexed by an exact-period binary word with its first bit anchored at zero. There are $B=2^{q-1}-2^{q'-1}$ such bipartitions. Sample the other bits uniformly and reject the half-shift-invariant words, an event of probability at most $1/2$. Identical rows recover that bipartition from the result. Within each bipartition there are four possible raw partitions across all seven combiners:

- AND, OR, MULT and CLMUL distinguish one class's square from the other three blocks. Both orientations occur, giving two partitions when any of the four combiners is checked.
- XOR and ABSDIFF distinguish like pairs from unlike pairs, giving one partition when either is checked.
- ADD distinguishes the two squares and the mixed block, giving one partition when checked.

These possibilities are mutually distinct. Select a type in proportion to its number of orientations, then select the orientation and bipartition uniformly. This also works when the only possible operand words at the minimum happen to be arbitrary binary words in the coefficient family, as at $N=2$ about zero.

### Integer-valued draws at higher pre-precision

The identical-row relation of a raw field recovers its partition of the reflection orbits by operand value. Let $k$ be the number of blocks in this operand partition. Label the blocks by first occurrence. The remaining data is precisely the raw equality partition on the triangle of unordered pairs of these $k$ blocks. Every injection of $k$ block labels into $[0,K)$ is realizable by the integer-valued orbit lift, so the allowable triangle partitions depend only on $k$, $K$, and the checked combiners. Two different operand partitions yield different full fields, and two different triangle partitions over the same labeled blocks also yield different full fields.

Let $S(q,k)$ denote the Stirling number of the second kind. There are $S(q,k)-S(q',k)$ exact-period operand partitions with $k$ blocks, where $q'$ identifies the orbit representatives paired by the half-shift. If $C_{k,g}$ is the number of distinct combiner tables on $k$ blocks with $g$ raw groups, the number of field partitions in that row is $(S(q,k)-S(q',k))C_{k,g}$. Choose a row with this weight, multiplied by $(g-1)!$ in the circular order modes. Choose a uniform combiner table in that row. Draw the spatial partition by generating independent uniform labels in $[0,k)$ on the reflection orbits, conditioning on using every label and detecting the half-shift, and renaming labels by first occurrence. Every eligible operand partition has exactly $k!$ labeled realizations in this proposal. Inclusion–exclusion counts the operand partitions without enumerating the spatial words.

In the precomputed catalogue experiment at $K=4$ and $K=8$, the builder stores one witness per combiner and table orbit under permutations of the operand blocks. The [scaling investigation](scaling.md) derives the orbit weights for shared and split centers. The ordered-table enumeration remains a small-domain verification method and a fallback for custom work budgets.

### Direct half-centered draws at minimum K

For integer coefficients at $K=N$ and center $-1/2$, put $T=N/2$ and $A=x(x+1)/2\bmod T$. The representatives $0\le x<T$ give all codes $A$ once. For distinct $x,y$ in that range, exactly one of $x-y$ and $x+y+1$ is even, with absolute value less than $N$. Their product divided by two is therefore nonzero modulo $T$. The half-shift adds $T/2$ to $A$. Each operand is a constant common parity bit plus twice a code $b_0+a_1 A+2a_2 A^2+4a_3 A^3+\cdots\bmod T$. The half-shift distinguishes these codes exactly when $a_1$ is odd. Under that condition the code map is a 2-adic isometry and hence a permutation of all $T$ codes.

For pooled AND, OR, ADD, and ABSDIFF at this precision there is a direct sampler. The common parity bit leaves these four partitions invariant. Two AND maps with the same raw partition can differ only by a Boolean lattice automorphism of the code bits, since the diagonal defines the relabeling and the off-diagonal preserves meet. The relabeling is an isometry, and comparing singleton bits with zero forces their positions to be fixed. The same proof uses join for OR, and complementation identifies their two supports. For ADD, equalities between pairs $(i,1)$ and $(i+1,0)$ force a relabeling to be an arithmetic progression on consecutive codes. For ABSDIFF, equal consecutive distances force it to be a monotone progression, since reversing a step repeats a code. In both cases the only two relabelings are the identity and the full reversal. Each ADD partition has $2T-1$ groups. AND, OR, and ABSDIFF have $T$, with ABSDIFF's constant diagonal distinguishing it from the lattice partitions.

The mixed-radix integer-coefficient coordinates give a uniform word. Half the words have full period, by the odd-slope criterion. Removing the common parity bit divides the count by two, and the ADD and ABSDIFF quotient divides it by two again. Weight the three disjoint supports by their resulting partition counts and use the uniform word for the selected combiner. This avoids enumeration for every checked subset of those four combiners in the stated domain. The [full seven-combiner construction](scaling.md#the-half-centered-minimum) computes the XOR and product contributions for sides 32 through 4096.

### Levels and circular orders

A partition with $k$ groups admits $(k-1)!$ circular orders. The order strategies weight partitions accordingly and choose a uniform group permutation or random exchangeable levels. The equality strategies keep the weight at one when they change spacing. All placements are injective. The notebook draws with replacement, uses `cmr.emergency` with independent rotation, and centers original coordinate $(0,0)$. The saved specifications use the selected combiner on exact periodic operand lookups, followed by an injective raw-label lookup for colors, with level zero assigned to the group containing $(0,0)$.

## Equivalences and all pre-precisions

- **The two polynomial families have identical unrestricted raw supports for each fixed center and combiner.** Given a symmetric integer-valued witness modulo $2^m$, clear its rational coefficients with a positive denominator $2^d u$ for odd $u$. Multiply the resulting integral polynomial by an integer inverse of $u$ modulo $2^m$ and use $K=2^{m+d}$. Its least nonnegative residues are precisely the original residues multiplied by $2^d$. Left-shifting both operands shifts the raw outputs by $d$ bits for AND, OR, XOR, ADD and ABSDIFF and by $2d$ for MULT and CLMUL. This preserves equality and the least period. The same scaling with $P\mapsto 2P$ embeds the raw support at a fixed $K$ into the support at $2K$, so a precision cap requires only the catalogue at its largest allowed $K$.
- **The two centers are disjoint at exact period $N>1$ in fixed coordinates.** If one partition came from both, its identical-row relation would identify each coordinate with both of its reflections. Composing the two reflections gives a one-cell shift and forces a constant operand word.
- **The previous even-power and odd-odd families embed by substitution.** The shared even powers and twists on the full Cartesian grid already have center zero. The [odd-odd family](../2026-11-21-odd-odd-samplers/report.md) applies those functions at $2x+1$, giving exactly half-centered integer-coefficient polynomials in the displayed coordinate. Neither observation extends the full Cartesian period criterion to the checkerboard galleries, whose operand pairs are restricted and whose displayed coordinates mix the two axes.
- **The two simplest half-centered witnesses share five raw partitions at matched precisions.** For $N\ge4$ set $T=N/2$ and $A=x(x+1)/2\bmod T$. The triangular witness $x(x+1)\bmod N$ gives $2A$. The odd square $(2x+1)^2\bmod(4N)$ gives $1+8A$. AND and OR preserve the common low bit in the odd-square family, XOR cancels it, ADD contributes a fixed offset, and ABSDIFF cancels the offset. Thus these five partitions agree combiner by combiner. For MULT and CLMUL, the triangular witness has a zero operand that collapses an entire row. Odd-square operands are nonzero, so multiplication by any one of them is injective on the other operands. This distinguishes their raw partitions when there are at least two operand levels.
- **MULT and CLMUL have the same unrestricted raw supports, and these include the ADD support.** Nonzero operands factor uniquely into primes in the integers or irreducibles in $\mathbb F_2[X]$. Products are classified by sums of exponent vectors. Encode each vector as a nonnegative integer exponent $e$ in a base large enough to avoid carries in sums of two vectors. Then powers of two or powers of $X$ realize exactly the same equalities. Represent a zero operand separately. For an ADD witness the original operands themselves can serve as exponents.

### A finite bound for the unrestricted union

The unrestricted support can be computed using only finite operand precision. The following bounds are sufficient and are much larger than the gallery needs. Let $q$ be the number of reflection orbits and $L=q(q+1)/2$ the triangle length.

- For AND, OR, and XOR, every operand bit plane induces a two-label relation on the triangle. The raw partition is the common refinement of these relations. Keep only bit planes that strictly refine the current partition. At most $L-1$ planes suffice. Pack them into adjacent bit positions.
- For ADD and ABSDIFF, take any witness of a partition and record the signs of all operand comparisons and all relevant comparisons between pair sums or pair distances. The operand order chooses the sign of each absolute difference, leaving homogeneous linear forms with integer coefficients of magnitude at most two. Preserve equalities as zero constraints, orient each strict comparison and require its form to be at least one, and keep the variables nonnegative. A feasible vertex exists because minimizing the sum of the variables has compact sublevel sets in the nonnegative orthant. Choose independent active constraints and clear their determinant using Cramer's rule. The resulting nonnegative integer witness has each coordinate at most $A=q!2^q$. Scaling preserves all strict comparisons and equalities.
- For MULT and CLMUL, apply the pair-sum bound to the encoded exponents of the nonzero operands and then take powers of two or $X$. Each nonzero code needs at most $A+1$ bits. Preserve any zero operands separately.

The bit-plane and arithmetic replacements preserve the equivalence relation on operands by identical-row recovery, and therefore preserve the least periods. Consequently $m=\max(1,L-1,A+1)$ bits suffice for the unrestricted integer-valued union. In the orbit lift at this precision, the polynomial's coefficient denominator divides $2D!$, where $D=N(m+1)-1$. Thus $m+\nu_2(2D!)$ bits suffice for the integer-coefficient union. Enumerating and deduplicating at the appropriate cap, then selecting a uniform index, gives an exact finite unrestricted sampler.

### XOR through linear kernels

Anchor the first operand code at zero by XORing it into every code. Assign the other $q-1$ orbit representatives the standard basis vectors of $V=\mathbb F_2^{q-1}$ before mapping them to the actual operand bit vectors. The raw equality of two XOR cells says that the difference of their formal pair sums lies in the kernel of this linear map. Let $E$ be the set of differences of formal pair sums. A partition arising from a kernel $U$ has the unique canonical kernel $\mathrm{span}(U\cap E)$, since intersecting this span with $E$ recovers exactly $U\cap E$. Every canonical kernel is realized by its quotient map. Consequently $q-1$ bits suffice for XOR, and uniform unrestricted XOR draws can use uniform subspaces conditioned on being canonical and retaining the half-shift distinction.

If $q\le5$, every vector of $V$ is a difference of pair sums, so all subspaces are canonical. Let $H$ be the span of the formal differences between orbit representatives paired by the half-shift. A kernel loses the requested period exactly when it contains $H$. For each dimension $j$, subtract the number of $j$-dimensional subspaces containing $H$ from the total number of $j$-dimensional subspaces. These counts are Gaussian binomial coefficients, with the containments counted in $V/H$. Choose the dimension with these weights and draw a subspace of that dimension by selecting independent uniform vectors, rejecting subspaces containing $H$. The resulting sampler assigns every eligible XOR partition the same probability. When $q>5$, the canonical-kernel condition remains exact. Its rejection cost can grow with the domain, and an efficient count of the canonical kernels remains open.

## Computational limits and verification

The on-demand enumerator has a budget of 224 million candidate triangle cells and a 96 MiB partition-storage estimate. The gallery also uses the direct samplers and finite orbit catalogues described in the [scaling investigation](scaling.md). Integer-coefficient enumeration processes independent modular coordinates in vectorized batches, counts eligible exact-period candidates before building the catalogue, and stores packed witnesses with losslessly compressed signatures. For half-centered integer polynomials the operand parity is constant. Removing that common low bit preserves the five non-product partitions, so only one parity is enumerated for them. The integer-valued catalogue at $K=4$ or $K=8$ applies its cell budget to the small combiner tables. The requested tile itself still takes space to render. An over-budget scope produces an unavailable panel.

The following exact counts include scopes measured with the optional experimental catalogues. See the [source-only limits](scaling.md#source-only-gallery) for notebook availability.

| Side | Center | Family               | Minimum $K$ |    +1 bit |     +2 bits |
| ---- | ------ | -------------------- | ----------: | --------: | ----------: |
| 8    | $0$    | Integer coefficients |         226 |       985 |         985 |
| 8    | $0$    | Integer-valued       |          48 |     1,010 |       8,023 |
| 8    | $-1/2$ | Integer coefficients |          26 |        34 |          96 |
| 8    | $-1/2$ | Integer-valued       |          24 |       203 |         601 |
| 16   | $0$    | Integer coefficients |       4,653 |    26,416 |      33,451 |
| 16   | $0$    | Integer-valued       |         960 |   388,120 | 104,207,636 |
| 16   | $-1/2$ | Integer coefficients |         322 |       931 |       2,545 |
| 16   | $-1/2$ | Integer-valued       |         480 |    92,260 |  10,958,678 |
| 32   | $0$    | Integer coefficients |     175,704 | 1,888,817 |           — |
| 32   | $-1/2$ | Integer coefficients |       6,160 |    26,736 |      89,535 |
| 64   | $-1/2$ | Integer coefficients |      98,560 |   583,296 |   5,653,070 |

Dashes mark scopes above the default work or storage budget. Integer-valued sampling supports side 4096, the largest Field size option, at all three configured precisions for both centers and all seven combiners. At the half-centered coefficient minimum, the direct sampler covers the full pooled union through side 4096. The least axis periods are certified on the full Cartesian tile. Some classes have a shorter diagonal translation as well, as the preview's tile-shape label indicates.

An efficient general ranker for the unrestricted union remains open. The finite bound is a termination proof, and repeated class counts over adjacent precisions do not establish saturation. Obtaining smaller sharp bounds, counting overlap across combiners and across feasible multilevel operand assignments, and direct sampling of larger fixed-precision scopes are useful next problems. The checkerboard restrictions require separate period and equivalence arguments.

Run [verify.py](verify.py) to reproduce the bounded checks and class counts.

```sh
MPLCONFIGDIR=/private/tmp/rug-symmetric-mpl research/interactive/.venv/bin/python research/theory/2026-12-02-symmetric-pre-polynomials/verify.py
```

## Split vertical zero and horizontal half center

The split family uses independent polynomials $P(y)=P(-y)$ and $Q(x)=Q(-1-x)$ at a shared dyadic pre-modulus $K$. Both operands belong to the selected coefficient family. Under **Full** sampling, displayed rows are indexed by $y$ and columns by $x$. Thus the $y$-axis pattern is centered at $0$ and the $x$-axis pattern at $-1/2$. The axis orientation refers to the Cartesian view. The **Doubled full** crop applies its usual rotation to that view.

### Minimum K and exact periods

A period of an individual operand is also a period of the output along that axis. The reverse implication can fail when the operand supports differ. AND can hide bits that are absent from the other support, OR can hide bits common to it, and ABSDIFF can identify two codes symmetric about a fixed opposite operand. The exact criterion tests whether any raw row changes under the vertical half-shift, and whether any raw column changes under the horizontal half-shift. This suffices because both operand periods divide the dyadic side $N$. In particular, one cannot independently filter the operands for least period $N$ and assume every pair of filtered words is valid.

The half-centered axis rules out side 2. For $N\ge4$, the integer-coefficient minimum is $K=2N$. Below this, every even vertical polynomial has period less than $N$, by the zero-center argument above. At $2N$, use $P(y)=y^2$ and $Q(x)=2x(x+1)$. Each half-shift toggles the top bit for at least one input, and each operand support includes zero and a value with the top bit set. These values expose the change for AND and OR. Fixing any opposite operand suffices for XOR and ADD, fixing zero suffices for ABSDIFF, and fixing a nonzero operand suffices for either product. For integer-valued polynomials, the minimum is $K=2$. Each axis can realize a binary word of exact period $N$, and the full two-by-two table of each combiner has distinct rows and columns.

Clearing both polynomials' denominators with a common factor, then shifting both operand codes as in the shared-center proof, gives the same unrestricted raw supports for the two coefficient families. The split and shared-center supports are disjoint at exact period $N>1$ in fixed coordinates. A field common to both would have both reflection centers along at least one axis. Composing those two reflections gives a one-cell period.

### Integer-valued sampler

Take the equivalence of identical rows of the raw field and, independently, the equivalence of identical columns. A partition of cell labels determines both equivalences. Give the resulting row and column classes their first-occurrence labels on reflection representatives. Their quotient is a rectangular equality table with no identical rows and no identical columns.

Every effective row or column can be represented by one actual operand code. Restricting to one representative per class on the opposite axis preserves all equality tests, since every removed column or row has an identical retained copy. Conversely, every such rectangular table on injective operand lists lifts to every pair of spatial partitions with those class counts by assigning each class its chosen code. The integer-valued orbit lift realizes the two words independently. This establishes a bijection between spatial row and column partitions with a reduced table and full spatial raw partitions.

Write $q_y=N/2+1$ and $q_x=N/2$ for the orbit counts. Let $q_y'$ and $q_x'$ be the respective counts after identifying the half-shift pairs. If a reduced table of shape $r\times c$ has $g$ raw groups, its contribution to the raw field count is

$$
[S(q_y,r)-S(q_y',r)]\,[S(q_x,c)-S(q_x',c)].
$$

The sampler pools and deduplicates the reduced tables at fixed $K$, chooses one with that weight, and samples each spatial partition uniformly by drawing labels with all classes represented and rejecting a lost half-shift. The order modes multiply the contribution by $(g-1)!$. The enumeration depends on $K$ and the table sizes, so it is independent of $N$ once both axes have at least $K$ orbits.

At $K=2$, with all seven combiners checked, there are seven reduced tables for every pair of spatial bipartitions. AND, OR and either product can single out any of the four corners. XOR and ABSDIFF give the same two diagonal groups. ADD can merge either diagonal while distinguishing the two remaining cells.

For XOR, translate each code list independently so its first entry is zero. As the remaining entries are visited in row-list then column-list order, the first linearly independent code is sent to bit 0, the next to bit 1, and so on by a common invertible binary linear transformation. Earlier span elements keep their coordinates in that successive basis. This selects one code-list pair per linear orbit. Deduplicating after the reduction is still necessary because two linear orbits can give the same rectangular partition. This makes the complete three-bit XOR scope feasible at large sides.

### Integer-coefficient catalogue

Form the independent dyadic coefficient spaces for the two orbit words, impose period $N$ on both, and enumerate the rectangle of all representative pairs. Test both half-shifts on the raw rectangle, then deduplicate first-occurrence labels across the checked combiners. The enumeration retains the whole coefficient family at each supported precision.

At $K\ge2N$, the horizontal word is constant modulo four. In fact, modulo $2N$ the shift $N$ changes $x(x+1)$ by $N$ and preserves its higher powers, since $x(x+1)$ is even. Periodicity forces the linear coefficient to be even. The low two bits of the vertical word depend only on parity, since $y^2$ is zero or one modulo four. The vertical low residues can be changed separately within their four-value blocks using an integer polynomial parity indicator. The horizontal common residue can be changed by a constant. These modifications preserve the individual half-shift tests because a half-shift preserves parity.

For AND, OR, XOR and ADD, the low bits contribute either a constant label or a separation of vertical parities, independent of the column. The equality partition of the high bits together with this distinction fully determines the raw partition. For ADD the horizontal low bits can be set to zero to avoid carries. An original carry is constant within each vertical parity, and parities are compared only when their vertical low residues agree. Thus only two low-bit choices need enumeration for each of these four combiners. XOR allows each operand to flip its top bit independently. ADD allows simultaneous reversal of both high-code ranges while retaining the selected low-bit relations. For ABSDIFF, complementing both full operands preserves every distance. The catalogue assigns every retained spatial key weight one, or factorial weight in the order modes.

### Gallery sizes and verification

Split specifications record independent horizontal and vertical pre-operation lists and an injective lookup on the attained raw groups. In the Cartesian view, these preserve both named reflection centers and both least axis periods.

In the source-only gallery, all seven split integer-valued combiners reach side 4096 at $K=2,4$ and side 4 at $K=8$. At minimum integer-coefficient precision the seven-combiner split union has 6,479 raw partitions at side 8, 5,268,168 at side 16 and 5,010,853,632 at side 32. The [scaling results](scaling.md) give the verified precision ranges, sampling algorithms, measurements and remaining limits.

Run [verify_split.py](verify_split.py) for independent small-domain exhaustions, exact gallery evaluations and large-side checks.

```sh
MPLCONFIGDIR=/private/tmp/rug-symmetric-mpl research/interactive/.venv/bin/python research/theory/2026-12-02-symmetric-pre-polynomials/verify_split.py
```
