# Source-only exact scaling for shared symmetric pre-polynomials

This note documents exact source-only samplers that expand the supported domain sizes for the $0$-centered and $-1/2$-centered families in the [symmetric pre-polynomial gallery](report.md) without checked-in binary archives. Every construction preserves exact raw partition counts, exact uniform sampling over every nonempty combiner subset, and exact circular-order weights $(g-1)!$ across all seven nonmerging strategies.

## Source-only supported domain sizes

All entries below report the largest dyadic side $N$ supported from source under the default computation limits (`MAX_CELLS = 224,000,000` cells and `MAX_SIGNATURE_BYTES = 96 MiB`), up to the gallery cap $N=4096$ unless noted. Entries marked with an emptiness threshold certify that no qualifying field exists at or above that side.

### All seven combiners (before and after)

| Family               | Strategy           | Center | Shape   | Previous $(+0,+1,+2)$ | Updated $(+0,+1,+2)$            |
| -------------------- | ------------------ | ------ | ------- | --------------------- | ------------------------------- |
| Integer coefficients | Family minimum     | $0$    | Any     | $(32,16,8)$           | $(64,32,16)$                    |
| Integer coefficients | Family minimum     | $0$    | Square  | $(32,16,8)$           | $(64,32,16)$                    |
| Integer coefficients | Family minimum     | $0$    | Diamond | $(8,8,8)$             | $(8,8,8)$, empty $N\ge16$       |
| Integer coefficients | Family minimum     | $-1/2$ | Any     | $(4096,32,32)$        | $(4096,4096,64)$                |
| Integer coefficients | Family minimum     | $-1/2$ | Square  | $(4096,32,32)$        | $(4096,4096,64)$                |
| Integer coefficients | Family minimum     | $-1/2$ | Diamond | $(4096,32,32)$        | $(4096,4096,64)$                |
| Integer coefficients | Fixed at $N$       | $0$    | Any     | $(2,32,16)$           | $(2\text{ empty }N\ge4,64,32)$  |
| Integer coefficients | Fixed at $N$       | $0$    | Square  | $(2,32,16)$           | $(2\text{ empty }N\ge4,64,32)$  |
| Integer coefficients | Fixed at $N$       | $-1/2$ | Any     | $(4096,32,32)$        | $(4096,4096,64)$                |
| Integer-valued       | Family minimum     | $0$    | Any     | $(4096,4096,4096)$    | $(4096,4096,4096)$ (+3: $4096$) |
| Integer-valued       | Family minimum     | $-1/2$ | Any     | $(4096,4096,4096)$    | $(4096,4096,4096)$ (+3: $4096$) |
| Integer-valued       | Fixed at $N$       | $0$    | Any     | $(8,8,4)$             | $(16,8,4)$                      |
| Integer-valued       | Fixed at $N$       | $0$    | Square  | $(8,8,4)$             | $(16,8,4)$                      |
| Integer-valued       | Fixed at $N$       | $0$    | Diamond | $(8,8,4)$             | $(32,16,16)$                    |
| Integer-valued       | Fixed at $N$       | $-1/2$ | Any     | $(8,8,8)$             | $(16,8,8)$                      |
| Integer-valued       | Fixed at $N$       | $-1/2$ | Square  | $(8,8,8)$             | $(16,8,8)$                      |
| Integer-valued       | Fixed at $N$       | $-1/2$ | Diamond | $(8,8,4)$             | $(32,16,16)$                    |
| Both families        | Polynomial-minimum | $0$    | Diamond | $(4096,4096,4096)$    | $(4096,4096,4096)$              |
| Both families        | Polynomial-minimum | $-1/2$ | Diamond | $(32,32,32)$          | $(32,32,32)$                    |

### Exact default-budget limits including narrow combiner subsets

Narrower combiner selections often reach larger domain sizes than the all-seven union above. In the center $0$ integer-coefficient orbit sampler, non-product combiners eliminate most operand pairs through low-bit and complement reductions (by factors of $16$ for XOR, about $4.6$ for ADD and ABSDIFF, and $4$ for AND/OR), whereas MULT and CLMUL must scan every orbit pair. Similarly, omitting XOR removes the $N/4-1\le7$ XOR diamond kernel cap on half-centered diamonds, omitting diamond-capable combiners reduces square sampling to unrestricted sampling, and selecting XOR alone activates the dedicated kernel samplers. For any center and strategy, diamond sampling is empty whenever neither XOR nor ABSDIFF is selected.

#### Integer coefficients (fixed strategies)

| Pre-modulus    | Center | Shape                | Combiner selection                                                                        | Max $N$ $(+0,+1,+2)$   | Notes                                                                              |
| -------------- | ------ | -------------------- | ----------------------------------------------------------------------------------------- | ---------------------- | ---------------------------------------------------------------------------------- |
| Family minimum | $-1/2$ | Any, square          | All 7 (or any subset with XOR, MULT, or CLMUL)                                            | $(4096,4096,64)$       | Direct $G_0$ (`+0`), Branch A/B (`+1`), $G_0$-lifting (`+2`)                       |
| Family minimum | $-1/2$ | Any, square          | Subset of AND, OR, ADD, ABSDIFF only                                                      | $(>4096,4096,64)$      | At `+0`, direct draw has no table cap beyond $K\le2^{32}$                          |
| Family minimum | $-1/2$ | Diamond              | Includes XOR                                                                              | $(4096,4096,64)$       | XOR is 100% diamond at `+0` and `+1`                                               |
| Family minimum | $-1/2$ | Diamond              | ABSDIFF only (no XOR)                                                                     | $(4,8,8)$              | Empty for $N\ge8$ (`+0`) and $N\ge16$ (`+1`, `+2`) ($K<2^{N/2}$)                   |
| Family minimum | $0$    | Any, square          | All 7 (or any subset with MULT or CLMUL)                                                  | $(64,32,16)$           | Products lack low-bit and complement reductions                                    |
| Family minimum | $0$    | Any, square          | All 5 non-products together (AND, OR, XOR, ADD, ABSDIFF)                                  | $(64,32,32)$           | $243.3\text{M}>224\text{M}$ at $128,+0$; $167.1\text{M}$ at $32,+2$                |
| Family minimum | $0$    | Any, square          | Non-product subset within budget (e.g. ADD, ABSDIFF, AND/OR, AND+OR+XOR, XOR+ADD+ABSDIFF) | $(128,32,32)$          | At $128,+0$: XOR $20.3\text{M}$, ADD/ABSDIFF $71.0\text{M}$, AND/OR $81.1\text{M}$ |
| Family minimum | $0$    | Any, square          | XOR alone                                                                                 | $(128,64,32)$          | $109.8\text{M}$ at $64,+1$; $256,+0$ exceeds $224\text{M}$                         |
| Family minimum | $0$    | Diamond              | Includes ABSDIFF                                                                          | $(8,8,8)$              | Empty for $N\ge16$ ($K<2^{N/2}$)                                                   |
| Family minimum | $0$    | Diamond              | XOR alone                                                                                 | $(2,2,2)$              | Empty for $N\ge4$                                                                  |
| Fixed at $N$   | $-1/2$ | Any, square, diamond | All cases                                                                                 | Same as family minimum | Family minimum at $-1/2$ is already $N$                                            |
| Fixed at $N$   | $0$    | Any, square          | All 7 (or any subset with MULT or CLMUL)                                                  | $(2,64,32)$            | `+0` empty for $N\ge4$; `+1/+2` match family minimum `+0/+1`                       |
| Fixed at $N$   | $0$    | Any, square          | Non-product subset within budget (e.g. ADD, ABSDIFF, AND/OR, XOR+ADD+ABSDIFF)             | $(2,128,32)$           | `+0` empty for $N\ge4$                                                             |
| Fixed at $N$   | $0$    | Any, square          | XOR alone                                                                                 | $(2,128,64)$           | `+0` empty for $N\ge4$                                                             |
| Fixed at $N$   | $0$    | Diamond              | Includes ABSDIFF                                                                          | $(2,8,8)$              | Empty for $N\ge4$ (`+0`) and $N\ge16$ (`+1`, `+2`)                                 |

#### Integer-valued (fixed strategies)

| Pre-modulus    | Center      | Shape       | Combiner selection                                                 | Max $N$ $(+0,+1,+2)$ | Extra notes (`+3` is $K=16$ for family minimum)                                 |
| -------------- | ----------- | ----------- | ------------------------------------------------------------------ | -------------------- | ------------------------------------------------------------------------------- |
| Family minimum | $0$, $-1/2$ | Any         | All combiners                                                      | $(4096,4096,4096)$   | `+3`: $4096$ via unordered $K=16$ orbits                                        |
| Family minimum | $0$, $-1/2$ | Square      | Non-diamond combiners (AND, OR, ADD, MULT, CLMUL; plus XOR at $0$) | $(4096,4096,4096)$   | `+3`: $4096$ (reduces to unrestricted shape)                                    |
| Family minimum | $0$, $-1/2$ | Square      | Includes ABSDIFF (or XOR at $-1/2$)                                | $(4096,4096,4096)$   | `+3`: $32$ via per-group diamond subtraction                                    |
| Family minimum | $0$         | Diamond     | Includes ABSDIFF                                                   | $(2,4096,4096)$      | `+0` empty for $N\ge4$; `+3`: $4096$                                            |
| Family minimum | $-1/2$      | Diamond     | ABSDIFF alone                                                      | $(4096,4096,4096)$   | `+3`: $4096$                                                                    |
| Family minimum | $-1/2$      | Diamond     | Includes XOR                                                       | $(4096,4096,4096)$   | `+3`: $32$ (XOR diamond kernel cap $N/4-1\le7$)                                 |
| Fixed at $N$   | $0$         | Any, square | All 7 (or any non-XOR subset except single ADD or ABSDIFF)         | $(16,8,4)$           | $K=16$ via unordered orbits; $N=8,K=32$ exceeds $224\text{M}$                   |
| Fixed at $N$   | $0$         | Any, square | ADD alone or ABSDIFF alone                                         | $(16,8,8)$           | Single complement-invariant combiner uses $181\text{M}\le224\text{M}$ at $8,+2$ |
| Fixed at $N$   | $-1/2$      | Any, square | All 7 (or any non-XOR subset)                                      | $(16,8,8)$           | $N=8,K=32$ has $4$ orbits, fitting $224\text{M}$                                |
| Fixed at $N$   | $0$, $-1/2$ | Any, square | XOR alone                                                          | $(16,16,16)$         | Fixed- $K$ XOR kernels ($H$-decomposition at $0$)                               |
| Fixed at $N$   | $0$, $-1/2$ | Diamond     | All 7 or ABSDIFF alone                                             | $(32,16,16)$         | Midpoint-distance + WL pair backtracking                                        |
| Fixed at $N$   | $-1/2$      | Diamond     | XOR alone                                                          | $(32,32,32)$         | Works for any extra bits with $K\le2^{32}$                                      |
| Fixed at $N$   | $0$         | Diamond     | XOR alone                                                          | $(2,2,2)$            | Empty for $N\ge4$                                                               |

#### Polynomial-minimum (both polynomial families)

| Center      | Shape       | Combiner selection                                | Max $N$ $(+0,+1,+2)$                    | Notes                                                                  |
| ----------- | ----------- | ------------------------------------------------- | --------------------------------------- | ---------------------------------------------------------------------- |
| $0$         | Diamond     | All 7 or ABSDIFF alone                            | $(4096,4096,4096)$ / $(4096,2048,2048)$ | Second triple is integer coefficients (Python 4300-digit string limit) |
| $-1/2$      | Diamond     | ABSDIFF alone                                     | $(4096,4096,4096)$ / $(4096,2048,2048)$ | Same witness-lift string limit for integer coefficients                |
| $-1/2$      | Diamond     | All 7, XOR+ABSDIFF, or XOR alone                  | $(32,32,32)$                            | XOR diamond kernel cap $N/4-1\le7$                                     |
| $0$         | Diamond     | XOR alone                                         | $(2,2,2)$                               | Empty for $N\ge4$                                                      |
| $-1/2$      | Any, square | XOR alone                                         | $(32,16,16)$                            | $V/U_H$ quotient at `+0`; Sidon-corrected at `+1`, `+2`                |
| $0$         | Any, square | XOR alone                                         | $(16,16,16)$                            | $H$-decomposition with Sidon-corrected observable kernels              |
| $0$, $-1/2$ | Any, square | Bitwise with AND/OR (AND, OR, AND+OR, AND+OR+XOR) | $(8,8,8)$                               | Bit-plane closure lattice exceeds $96\text{ MiB}$ at $N=16$            |
| $0$, $-1/2$ | Any, square | Any subset with ADD, ABSDIFF, MULT, or CLMUL      | $(2,2,2)$ at $0$ / $(4,4,4)$ at $-1/2$  | Two-orbit case only; complete algorithm open for larger $N$            |

## Half-centered integer coefficients at one extra bit

Let $N\ge8$ be dyadic, put $T=N/2$, $W=T/2$, and evaluate at $K=2N=4T$. Write $u=x(x+1)/2\bmod T$. Every reflection-invariant integer polynomial has the form $P(x)=c_0+c_1(2u)+c_2(2u)^2+\cdots\pmod{4T}$. Shifting $x$ by $N$ changes $2u$ by $2T\pmod{4T}$, so $P(x+N)-P(x)\equiv2T c_1\pmod{4T}$. Thus period $N$ forces $c_1$ to be even, and every admissible operand reduces to

$$
P(x)=r+4f(u)\pmod{4T},\qquad r\in\lbrace0,1,2,3\rbrace,
$$

where $f:\mathbb Z/T\mathbb Z\to\mathbb Z/T\mathbb Z$ is represented in the Newton binomial basis by $f(u)=\sum_{j\ge0}d_j\binom{u}{j}\pmod T$ with $2$-adic digit valuations $v_0=v_1=0$ and $v_j=2j-2-s_2(j)$ for $j\ge2$ (so $d_2\equiv2c_2\pmod4$ is always even, giving $d_2/2\equiv c_2\pmod2$). Writing $c_1=2a_1$ and shifting $x$ by $N/2$ adds $T/2$ to $u$ modulo $T$; in the monomial expansion of $(2u+T)^k-(2u)^k$ for $k\ge2$, first-order terms $k(2u)^{k-1}T$ vanish modulo $4T$ because $4\mid k(2u)^{k-1}$, and higher-order terms vanish because $4T\mid T^2$ for $T\ge4$, leaving $f(u+T/2)-f(u)\equiv a_1(T/2)\pmod T$. In the Newton basis $d_1=f(1)-f(0)\equiv a_1+c_2\equiv a_1+d_2/2\pmod2$, so $P$ has exact least period $N$ if and only if $a_1$ is odd (equivalently $d_1+d_2/2$ is odd).

The exact-period space splits by the parity of $c_2$ (equivalently, $d_2\bmod4\in\lbrace0,2\rbrace$, or the parity of $d_1$) into two disjoint branches. Because identical raw rows recover the operand equivalence classes for every combiner, Branch A (with $T$ distinct rows) and Branch B (with $T/2$ distinct rows) have completely disjoint raw partition sets across all seven combiners.

### Branch A: the permutation group at second difference divisible by four

When $c_2$ is even ($4\mid d_2$ and $d_1$ odd), $f(u+1)-f(u)\equiv d_1\equiv1\pmod2$, so $f$ is a bijection on $\mathbb Z/T\mathbb Z$. Every $f$ in Branch A belongs to the permutation subgroup $G_1(\mathbb Z/T\mathbb Z)$ with Newton valuations $v_0=0$, $v_1=0$ ($d_1$ odd), $v_2=2$, and $v_j=2j-2-s_2(j)$ for $j\ge3$. Writing $4f(u)=F(4u)$ for an integer polynomial $F$ with $4\mid F(0)$ shows that $G_1(\mathbb Z/T\mathbb Z)$ is closed under composition and contains the identity, hence is a finite group acting on the base tables on $\lbrace r+4u:0\le u<T\rbrace$.

### Branch B: two-to-one surjections and the left-composition group

When $c_2$ is odd ($d_2\equiv2\pmod4$ and $d_1$ even), every forward difference of $f$ is even, so $f(u)$ has constant parity across all $u\in\mathbb Z/T\mathbb Z$ and every operand takes the form

$$
P(x)=s+8h(u)\pmod{4T},\qquad s\in\lbrace0,1,\ldots,7\rbrace,
$$

where $h:\mathbb Z/T\mathbb Z\to\mathbb Z/W\mathbb Z$ maps both the even inputs and the odd inputs bijectively onto $\mathbb Z/W\mathbb Z$. Writing $f(u)=a+2h(u)$ and substituting $u\mapsto2v$ shows $h(2v)\in G_0(\mathbb Z/W\mathbb Z)$, the minimum-precision half-centered permutation group of side $N/2$.

For any Branch B function $h$, the map $h\mapsto\phi\circ h$ preserves Branch B for a permutation $\phi$ of $\mathbb Z/W\mathbb Z$ if and only if $2\phi(h(u))$ satisfies the Branch B Newton divisibilities in $u$. Because $h(u+1)-h(u)$ alternates parity with $u$, the $k$-th forward difference of $\phi$ must be divisible by $2^{e_k}$ with $e_0=e_1=0$ (odd linear digit) and

$$
e_k=4k-3-s_2(k)\qquad(k\ge2).
$$

This condition is independent of $h$ and defines a subgroup $G_{B\text{-left}}(\mathbb Z/W\mathbb Z)\le G_0(\mathbb Z/W\mathbb Z)$. Every Branch B partition on a given base table $\lbrace s+8w:0\le w<W\rbrace$ has stabilizer equal to the table's automorphism group inside $G_{B\text{-left}}(\mathbb Z/W\mathbb Z)$.

### Certified orbits and the carryless Mobius map

As at minimum precision, AND and OR share one orbit with trivial stabilizer in both branches, while ADD and ABSDIFF each have a two-element reversal stabilizer. For XOR and the two products, direct certification across all dyadic sides from $N=32$ through $N=4096$ establishes the following exact structure:

- XOR is 100% diamond in both branches (the half-shift flips the top bit of $f(u)$ or $h(u)$). Its stabilizer pair $(\lvert\mathrm{Stab}_A\rvert,\lvert\mathrm{Stab}_B\rvert)$ is $(128,16)$ at $N=32$, $(64,16)$ at $N=64$, and $(64,32)$ for all $N\in\lbrace128,\ldots,4096\rbrace$.
- For all $N\ge128$, all 24 product base tables (4 MULT and 4 CLMUL in Branch A; 8 MULT and 8 CLMUL in Branch B) have trivial stabilizer and zero pairwise overlaps, even inside the larger group $G_1$.
- At $N=32$ ($T=16$), the carryless Mobius transformation $\Phi(p)(X)=(1+X)^d p(X/(1+X))$ on polynomials of degree $d$ preserves CLMUL equalities. Because $d$ is odd at $N=32$, $\Phi$ exchanges residue classes $r=1$ and $r=3$ in Branch A and lies inside $G_1(\mathbb Z/16\mathbb Z)$, merging the $r=1$ and $r=3$ CLMUL orbits into one orbit (with stabilizer $1$); for all $N\ge64$, $\Phi$ lies outside $G_1(\mathbb Z/T\mathbb Z)$ (already violating the $G_1$ Newton divisibilities at $N=64$), leaving all four Branch A CLMUL orbits distinct with trivial stabilizer. In Branch B, finite small-width merges and nontrivial stabilizers occur only at $N=32$ and $N=64$ (such as the merged `MULT` classes $s=3,5$ and collision-free `MULT` class $s=7$ at $N=64$).
- For $N=32$ through $N=4096$, the exact Branch A + Branch B formula matches exhaustive enumeration on all 127 nonempty combiner subsets at $N=32$ and gives $583{,}296$ total partitions at $N=64$ and $685{,}673{,}043{,}267{,}158{,}016$ total partitions ($684{,}547{,}143{,}360{,}315{,}392$ squares and $1{,}125{,}899{,}906{,}842{,}624$ diamonds) at $N=4096$.

Because both branches use fixed arithmetic progressions of step $4$ (weight $4$ per pair) or step $8$ (weight $16$ per pair), the gallery caches base pair tables and packed lookup keys up to $N=4096$ and uses exact factorial rejection for circular-order draws.

## Half-centered integer coefficients at two extra bits

At $K=4N=8T$, period $N$ forces $4\mid c_1$ for $N\ge8$, so $P(x)=r+4F(u)\pmod{8T}$ with $r\in\lbrace0,1,2,3\rbrace$ and $F:\mathbb Z/T\mathbb Z\to\mathbb Z/(2T)\mathbb Z$. For $N\ge16$ ($T\ge8$), $T^2/4\equiv0\pmod{2T}$ implies $F(u)\bmod T$ always has period dividing $T/2$. Under the quarter-shift, $F(u+T/4)-F(u)$ includes a term $c_2 T^2/16\pmod T$, which can cancel the half-shift at $T=8$ ($N=16$, leaving $F\bmod T$ with period $T/4$) but vanishes modulo $T$ once $N\ge32$ ($T\ge16$). Hence for $N\ge32$, $F(u)\bmod T$ has exact period $T/2$ whenever $P$ has exact period $N$, so every exact-period $F$ at side $N$ lifts from an exact-period $\bar F$ at side $N/2$ (starting from exhaustive enumeration of the $140$ $G_0$-orbits at $N=16$) through a $4$- to $6$-bit kernel over $\mathbb F_2$.

Moreover, the full minimum-precision nonlinear permutation group $G_0(\mathbb Z/T\mathbb Z)$ acts on the exact-period space $\mathcal F_{-1/2}(N,4N)$ by right composition $F\mapsto F\circ g$, preserving both exact period and tile shape (whereas $G_1$ does not preserve $\mathcal F_{-1/2}(N,4N)$). Starting from the $140$ $G_0$-orbits at $N=16$, lifting each orbit representative together with its stabilizer gives $268$ $G_0$-orbits at $N=32$ and $952$ $G_0$-orbits at $N=64$ in under $0.1$ seconds. Deduplicating raw tables across combiners using two-round Weisfeiler-Lehman refinement and $G_0$-backtracking (with a collision-free fast path) yields exact source-only counts:

- $N=32$: $89{,}535$ total partitions ($89{,}423$ squares and $112$ diamonds).
- $N=64$: $5{,}653{,}070$ total partitions ($5{,}651{,}022$ squares and $2{,}048$ diamonds).

## Zero-centered integer coefficients

At center $0$, writing $z=x^2$ gives $z^K\equiv x\bmod2\pmod K$, so the odd indicator is an integer polynomial modulo every dyadic $K$. Therefore the modular period- $N$ polynomial space splits as an exact direct product

$$
\mathcal F_0(N,K)=\mathcal F_{\text{even}}(N,K)\times\mathcal F_{\text{odd}}(N,K).
$$

Consequently, the full spatial symmetry group preserving $\mathcal F_0(N,K)$ is the direct product $H_{\text{even}}\times H_{\text{odd}}$, where $H_{\text{even}}$ acts by $x\mapsto ax$ (odd $a$) on even coordinates only and $H_{\text{odd}}$ acts by odd affine maps on $u=(x^2-1)/8\bmod(N/4)$ on odd coordinates only.

Three additional exact reductions further compress the orbit enumeration:

1. Complement invariance ($w\mapsto K-1-w$) preserves ADD equalities in addition to XOR and ABSDIFF, since $(K-1-a)+(K-1-b)=2(K-1)-(a+b)$.
2. For non-product combiners (AND, OR, XOR, ADD, ABSDIFF), the constant low bits shared across even coordinates ($r_e$) and odd coordinates ($r_o$) reduce by shifting by $-\min(r_e,r_o)$ or XORing by $r_e$ without wraparound, commuting with complement filtering.
3. For integer coefficients at any center, an ABSDIFF diamond requires $K\ge2^{N/2}$ ([tile-shape classification](../2026-12-05-tile-shape-classification/report.md)). Combined with the impossibility of center- $0$ XOR diamonds for $N\ge4$, this certifies that center- $0$ integer-coefficient diamonds are mathematically empty for all $N\ge16$ at $+0$, $+1$, and $+2$ extra bits, and reduces square sampling to unrestricted sampling below the cutoff.

Vectorized canonicalization over $H_{\text{even}}\times H_{\text{odd}}$ orbits yields exact source-only counts for all seven combiners at $N=64$ ($+0$: $12{,}537{,}001$ classes), $N=32$ ($+1$: $1{,}888{,}817$ classes), and $N=16$ ($+2$: $33{,}451$ classes), as well as $N=32$ at $+2$ when MULT and CLMUL are excluded.

## Source-only unordered residue orbits

For shared-center integer-valued polynomials at $K\in\lbrace4,8,16\rbrace$, every raw partition is determined by a spatial set partition of the $q$ reflection orbits into $k\le\min(K,q)$ nonempty blocks together with an ordered equality table on $k$ distinct residues. Grouping ordered tables into $S_k$-orbits over unordered $k$-subsets $S\subseteq\lbrace0,\ldots,K-1\rbrace$ eliminates the $k!$ permutation factor.

At $K=16$, five exact symmetries reduce the subset scan before canonicalization:

- Bit permutations $S_4$ (order $24$) preserve AND, OR, and XOR equalities; anchoring $0\in S$ further reduces XOR, and $3$-transitivity of $\mathrm{AGL}(4,2)$ collapses each $k\in\lbrace13,14,15,16\rbrace$ to a single XOR orbit with exact automorphism count $322{,}560/\binom{16}{k}$.
- Translation ($S-\min S$), GCD reduction, and reversal ($\max S - S$) reduce ADD and ABSDIFF.
- GCD reduction (for MULT), odd-element normalization (for CLMUL), and prefix-fixing of collision-free generic primes $\lbrace11,13\rbrace$ reduce the products.
- Inside canonicalization, collapsing generic twin vertices (vertices with no nontrivial off-diagonal collisions, contributing a factor $m!$ to the automorphism group) keeps two-round WL backtracking fast across all $k\le16$.

Across all $k\in\lbrace2,\ldots,16\rbrace$ at $K=16$, the seven combiners produce $31{,}691$ distinct $S_k$-orbits representing $83{,}727{,}219{,}056{,}881$ labeled tables, computed from source in about $8$ seconds ($2.3$ seconds through $k=8$ and $3.9$ seconds through $k=9$). Sampling a uniformly random exact-period surjection onto $k$ values uses second-kind Stirling dynamic programming for $q\le64$ so $k\approx q$ has zero rejection slowdown.

For square sampling at $K=16$ ($N\le32$), subtracting the exact per-group diamond count from the unrestricted per-group count gives the exact square count and circular-order weight for every group count $g$; drawing uniformly from the unrestricted bucket for the selected $g$ and rejecting diamonds yields exact uniform square draws. At $N=16,K=16$ with all seven combiners, this gives $19{,}092{,}672{,}680$ unrestricted classes ($19{,}092{,}661{,}910$ squares and $10{,}770$ diamonds) at center $0$, and $789{,}886{,}709$ unrestricted classes ($789{,}876{,}720$ squares and $9{,}989$ diamonds) at center $-1/2$.

## Fixed-modulus diamonds and XOR–ABSDIFF disjointness

For fixed-modulus shared-center integer-valued diamonds, a sharp disjointness theorem simplifies the pooled XOR and ABSDIFF union.

**Theorem (XOR–ABSDIFF diamond disjointness).** A symmetric ABSDIFF diamond table on $w\ge3$ distinct codes is never realizable by XOR at any pre-modulus.

_Proof._ Every symmetric ABSDIFF diamond code set consists of $p\ge1$ reflection pairs $\lbrace a_i,a_i'\rbrace$ with $a_i+a_i'=2m$ and distinct nonzero half-widths $d_i=\lvert a_i-m\rvert$, optionally together with the midpoint $m$. Suppose an XOR realization assigns codes $x_i,x_i'$ (and $x_m$ if $m$ is present). If $w=3$ ($p=1$ with midpoint), then $\lvert a_1-m\rvert=\lvert a_1'-m\rvert$ forces $x_1\oplus x_m=x_1'\oplus x_m$, hence $x_1=x_1'$, contradicting $a_1\ne a_1'$. If $p\ge2$, then $\lvert a_1-a_2\rvert=\lvert a_1'-a_2'\rvert$ forces $x_1\oplus x_2=x_1'\oplus x_2'$, hence $x_1\oplus x_1'=x_2\oplus x_2'$, which forces the cross-pair distances $\lvert a_1-a_1'\rvert=2d_1$ and $\lvert a_2-a_2'\rvert=2d_2$ to be equal, contradicting $d_1\ne d_2$. Thus the sole overlap between XOR and ABSDIFF diamonds is the binary width- $2$ table.

Enumerating reduced ABSDIFF diamond code sets at fixed $K$ by reflection midpoint parity (even midpoints with integer half-widths $1\le j<K/2$ and odd half-integer midpoints with odd separations $1\le d<K$, each filtered by $\gcd=1$) and canonicalizing each distance matrix via two-round WL pair-backtracking (with an $O(1)$ fast path when all $1+p+2\binom{p}{2}+p\cdot(w\bmod2)$ distances are distinct) scales fixed- $K$ diamonds to $N=32$ at $+0$ and $N=16$ at $+1,+2$:

- $N=32, K=32$ (all seven combiners): $330{,}477{,}778{,}042$ diamond classes at center $0$ and $583{,}530{,}481{,}802$ diamond classes at center $-1/2$.

## Observable XOR kernels and Sidon-set hidden relations

Represent a shared-center XOR realization $f$ on $m$ reflection orbits (anchored at one zero orbit) by its linear kernel $U=\ker(f)\le V=\mathbb F_2^{m-1}$, and let $E\subseteq V$ be the set of differences of two formal pair sums (Hamming weight at most $4$). Two realizations produce the same raw XOR equality partition if and only if they have the same observable subspace

$$
U_{\mathrm{obs}}=\mathrm{span}(U\cap E)\le U.
$$

A realization kernel $U$ can be strictly larger than $U_{\mathrm{obs}}$ whenever $U$ contains a relation of Hamming weight $5$ or higher that is not generated by relations of weight at most $4$. This causes two distinct effects that appear first at $N=16$ and $K=16$:

1. **Fixed- $K$ Sidon sets.** A $6$-element Sidon set in $\mathbb F_2^4$, such as $\lbrace0,1,2,4,8,15\rbrace$ with the weight- $5$ relation $1\oplus2\oplus4\oplus8\oplus15=0$, has $U_{\mathrm{obs}}=\lbrace0\rbrace$ (codimension $5$) yet lives in $4$ bits ($K=16$). Checking only canonical subspaces with $\mathrm{codim}(U_{\mathrm{obs}})\le b$ misses $266$ classes at $N=16,K=16$ for center $-1/2$ ($26{,}401$ true vs $26{,}135$), $2{,}646$ classes at $N=16,K=16$ for center $0$ ($308{,}926$ true vs $306{,}280$), and $1{,}064$ XOR diamonds at $N=32,K=32$ ($376{,}000$ true vs $374{,}936$).
2. **Polynomial-minimum hidden half-shift relations.** At $N=16$ ($t=4$ reflection pairs) with $e\ge1$ extra bits, a weight- $6$ relation $h_0\oplus h_1\oplus h_2\in U\cap H$ gives $\dim(H/(U\cap H))=2\le e+1$ even when $U_{\mathrm{obs}}\cap H$ has codimension $3$. For example, the half-centered word $(0,1,2,4,4,26,17,8)$ first attains least period $16$ modulo $K_{\min}=16$ and retains its full XOR table at $K=32$ ($e=1$), yet its observable kernel has $d(U_{\mathrm{obs}})=3$. Accounting for non-canonical realizations corrects the exact polynomial-minimum XOR counts at $N=16$ from $7{,}888$ to $7{,}934$ ($-1/2,+1$), from $22{,}806$ to $23{,}007$ ($-1/2,+2$), from $68{,}226$ to $68{,}672$ ($0,+1$), and from $273{,}224$ to $276{,}209$ ($0,+2$).

In every case, enumerating all admissible realization kernels $U$, deduplicating by $U_{\mathrm{obs}}$, and retaining one minimal-budget superspace witness $U$ produces both the exact count and valid bounded-precision witnesses. For fixed- $K$ XOR diamonds, because every observable diamond relation has $x$-component of weight $\le4$, any linear functional $\lambda$ on $U_{\mathrm{obs}}$ extends arbitrarily to a maximum-dimension superspace $U_{\min}$ with $(U_{\min})_{\mathrm{obs}}=U_{\mathrm{obs}}$ without altering the diamond table; thus a canonical $W$ is realizable at $K=2^b$ if and only if $\mathrm{codim}(U_{\min})\le b-1$, with exact multiplicity $2^{\dim W}$.

At $e=0$ ($d=1$), every pair of nonzero half-shifts satisfies $h_i\oplus h_j\in U\cap H$ of weight $4$, so $U\cap H$ is always generated by weight- $4$ vectors and $U_{\mathrm{obs}}\cap H=U\cap H$ with zero missed classes.

### Scaling polynomial-minimum and fixed-K XOR

Two decompositions scale these exact XOR enumerations beyond seven independent coordinates:

- **Center- $0$ $H$-decomposition ($N=16$).** Anchoring the fixed reflection orbit $N/4$ at $0$ splits $V=X\oplus H\cong\mathbb F_2^4\oplus\mathbb F_2^4$, where a vector $(x,h)$ has formal weight $s_2(x)+2s_2(h\mathbin{\mathrm{AND}}\neg x)$. Iterating over $U_H=U\cap H\le H$ and lifting subspaces $W\le X$ scales center- $0$ XOR to $N=16$ for both polynomial-minimum ($4{,}601$, $68{,}672$, $276{,}209$ at $+0,+1,+2$) and fixed $K$ ($308{,}926$, $395{,}467$, $398{,}593$ at $K=16,32,64$).
- **Half-centered $V/U_H$ quotient at $e=0$ ($N=32$).** At $e=0$ ($d=1$), $U_H=c^\perp$ is uniquely determined by the nonempty active-pair subset $c$ of weight $w\in\lbrace1,\ldots,t\rbrace$ (counted by $\binom{t}{w}$). Quotienting by $U_H$ reduces $U/U_H$ to a pair $(W,\lambda)$ with $W\le\mathbb F_2^{t-1}$ spanned by even vectors of weight at most $4$ ($28{,}511$ valid subspaces at $N=32$) and $\lambda:W\to\mathbb F_2$ constrained only on the small subspace $Z\le W$ spanned by inactive weight- $4$ vectors and active-coset differences. This yields $97{,}648{,}385$ exact classes ($97{,}264{,}208$ squares and $384{,}177$ diamonds) at $N=32,e=0$ in under $2$ seconds.

## Remaining combinatorial barriers

The remaining shared-center scopes below $N=32$ face sharp combinatorial growth rather than missing algebraic structure:

- **Fixed at $N$ integer-valued `any` and `square` at $N=32$ ($K=32$):** even after removing permutations, the number of unordered subsets of $\lbrace0,\ldots,31\rbrace$ of size $2\le k\le16$ is $\sum_{k=2}^{16}\binom{32}{k}\approx2.45\times10^9$.
- **Polynomial-minimum bitwise AND/OR at $N\ge16$:** restricting low planes to half-shift-invariant planes reduces the base plane pool, but the union-closure lattice of raw bit-plane partitions on $8$ or $9$ orbits still exceeds the $96\text{ MiB}$ signature budget.
- **Half-centered integer coefficients at $+2$ bits for $N\ge128$:** $G_0$-orbit lifting produces $3{,}792$ orbits at $N=128$ (in $0.6$ seconds), but full $G_0$-automorphism backtracking on width- $64$ tables with large symmetries (such as XOR) exceeds interactive budgets.

## Reproduction

Run the standalone verification script from the repository root with the research environment installed:

```sh
PYTHONPATH=research/interactive research/interactive/.venv/bin/python research/theory/2026-12-02-symmetric-pre-polynomials/verify_source_scaling.py
```
