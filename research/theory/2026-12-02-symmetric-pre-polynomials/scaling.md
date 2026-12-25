# Scaling the symmetric pre-polynomial gallery

The domain is a full Cartesian tile with least horizontal and vertical periods equal to its dyadic side $N$. Each row below uses the deduplicated union of all seven combiners unless noted otherwise. The precision offsets are measured from the family and center's [minimum pre-modulus](report.md#axis-periods-and-the-minimum-pre-modulus). The sampler supports every nonempty combiner subset and all seven nonmerging strategies within each listed scope. Each full preview centers original coordinate $(0,0)$ and uses `cmr.emergency` with independent rotation.

## Source-only gallery

With all seven combiners selected, the largest source-only coefficient sides at zero, one and two extra bits are $(64,32,16)$ for center zero, $(4096,4096,64)$ for the half center and $(8,4,\text{none})$ for split (at two extra bits, checking global lattice periods for AND and OR exceeds the default work limit even at side 4). Shared integer-valued draws reach 4096 at all three precisions (and at three extra bits, $K=16$). Split integer-valued draws reach $(4096,4096,4)$. The notebook builds and caches its small tables on demand. See [source-only exact scaling](source-scaling.md) for the direct group-orbit constructions, unordered residue orbits, fixed-modulus diamond samplers, and Sidon-set XOR kernel results that establish these bounds without checked-in binary archives.

## Experiment with precomputed catalogues

The remaining tables and timings describe the experiment with locally generated archives.

| Polynomial family    | Center | Minimum $K$ | One extra bit | Two extra bits |
| -------------------- | ------ | ----------: | ------------: | -------------: |
| Integer coefficients | $0$    |          64 |            32 |             16 |
| Integer coefficients | $-1/2$ |        4096 |           128 |             64 |
| Integer coefficients | Split  |          32 |    16 (hist.) |      8 (hist.) |
| Integer-valued       | $0$    |        4096 |          4096 |           4096 |
| Integer-valued       | $-1/2$ |        4096 |          4096 |           4096 |
| Integer-valued       | Split  |        4096 |          4096 |           4096 |

Entries are side lengths in cells. Split uses center $0$ vertically and $-1/2$ horizontally. The historical split coefficient archive entries marked `(hist.)` assumed each axis polynomial individually has period $N$, so at one and two extra bits those archives apply only to subsets without AND or OR (with AND or OR selected, the sampler bypasses the archive for the global lattice check, reaching side 4 at one extra bit and exceeding the default work limit at two extra bits). The previous coefficient limits across the three precisions were $(32,16,8)$ for zero, $(64,32,32)$ for the half center and $(8,4,4)$ for split. Both shared integer-valued centers already reached 4096. For split integer-valued draws at two extra bits, all seven combiners previously fit only at side 4.

At the half-centered coefficient minimum, the previous side-64 exhaustive union took 4.75 seconds to construct before painting a panel. Side 128 exceeded the 224-million-cell work budget. The direct construction below gives 1,581,056 partitions at side 128 and 6,772,991,627,100,160 at side 4096. At the split coefficient minimum, sides 16 and 32 give 5,268,168 and 5,010,853,632 partitions respectively.

### Page cost

The following are seconds for a 64-draw page at each corresponding side in the table above. Each run used a fresh process, all seven combiners (for the historical split `+1` and `+2` archive runs, using the individual-axis-period archive), the uniform raw equality strategy with IID levels, and 384-pixel previews. The measurement ends when the saved specs and page PNG are ready. Browser painting and exporting a full-resolution image have separate costs.

| Polynomial family    | Center | Minimum $K$ | One extra bit | Two extra bits |
| -------------------- | ------ | ----------: | ------------: | -------------: |
| Integer coefficients | $0$    |        0.27 |          0.23 |           0.25 |
| Integer coefficients | $-1/2$ |       14.48 |          0.30 |           0.24 |
| Integer coefficients | Split  |        0.31 |  0.30 (hist.) |   0.23 (hist.) |
| Integer-valued       | $0$    |        5.09 |          5.09 |           5.01 |
| Integer-valued       | $-1/2$ |        4.72 |          5.27 |           4.91 |
| Integer-valued       | Split  |        5.11 |          4.86 |           5.15 |

For half-centered coefficients at minimum precision, the same 64-draw benchmark took 0.29 seconds at side 128, 1.10 seconds at 1024 and 2.85 seconds at 2048. At side 4096 its process peaked at 1.33 GiB. Integer-valued side-4096 pages peaked between 421 and 478 MiB. This difference comes in part from the number of raw groups. With eight operand residues there are at most 64 occupied pair cells, while the odd ordinary-product table at the half-centered coefficient minimum has 1,465,621 distinct groups at side 4096. Each draw assigns its own level to every group.

The coefficient and residue archives together occupy about 10.6 MiB on disk. On this machine the side-32 minimum split archive took 81 seconds to build, and the side-16 split archive with one extra bit took about 14 minutes. Those computations occur when regenerating the archives. A notebook draw reads the precomputed classes and reconstructs only the chosen operands.

## The half-centered minimum

Put $T=N/2$ and $u=x(x+1)/2\bmod T$. The [minimum-precision argument](report.md#direct-half-centered-draws-at-minimum-k) identifies every exact-period operand with $p+2f(u)$, where $p$ is a common parity and $f$ is a permutation of the $T$ codes. Write $G$ for this group of permutations. Its polynomials have an arbitrary constant and coefficients divisible by $2^{j-1}$ at degree $j\ge1$, with odd linear coefficient. Substitution preserves that form, as is also seen by writing $2f(u)=F(2u)$ for an integer polynomial $F$ with even constant. These permutations contain the identity and are closed under composition on a finite set, hence form a group.

In the binomial basis, the digit multiplying $\binom{u}{j}$ is a multiple of $2^{v_j}$ with $v_0=0$ and $v_j=j-1+\nu_2(j!)$ for $j\ge1$. Indeed, the scaled falling factorial $2^{j-1}j!\binom{u}{j}$ has the required lower-degree divisibilities and the same leading coefficient as $2^{j-1}u^j$. Triangular elimination works in both directions. Evaluation at consecutive integers makes the surviving digits independent. The mixed-radix coefficient sampler draws $f$ uniformly by retaining an odd linear digit or, equivalently, conditioning its operand word on the half-shift test.

For a combiner and parity, take the raw equality table on all codes. Acting by $G$ on both indices gives exactly its realizable partitions. Each partition has as many witnesses as the base table has stabilizing permutations. Dividing the group size by the stabilizer size therefore gives the partition count, and drawing a uniform group element samples the orbit uniformly. [Orbit-stabilizer counting formula, MIT Algebra I](https://ocw.mit.edu/courses/res-18-011-algebra-i-student-notes-fall-2021/mit18_701f21_lect17.pdf#page=5)

- AND and OR share one orbit with trivial stabilizer. ADD and ABSDIFF each have a two-element stabilizer from reversal.
- A code permutation preserves XOR equalities exactly when it is binary affine. Compare $(a,b)$ with $(a\mathbin{\oplus}b,0)$ and subtract the image of zero by XOR. The verifier starts with both one-bit maps. Each lower affine polynomial permutation has a full set of polynomial lifts obtained by trying the new top bit of every live Newton digit. The digit baselines are its forward differences modulo the lower precision. On the lower half of the input, the top output bit must agree everywhere with its affine interpolation from zero and the binary unit vectors. On the upper half, the isometry toggles that bit. This retains precisely the stabilizer at the next precision.
- For either product, fix the parity and compute the base table on operands $2u+p$. A stabilizing permutation preserves each cell's global multiplicity. It preserves the diagonal multiplicity, the sum of multiplicities along each row, and the sum of their squares. These three integers restrict the possible images of successive Newton nodes. Each image fixes the next digit. The verifier tries every compatible image and checks the completed permutation against the entire equality table. Both products at both parities have trivial stabilizer at every certified side.
- The four product tables have distinct group counts, all different from $T$ and $2T-1$, at every certified side. The lattice diagonal distinguishes AND from XOR and ABSDIFF. Every XOR row attains all $T$ labels, while an interior ABSDIFF row has fewer. ADD has $2T-1$ labels. These tests certify that the pooled orbits are disjoint after identifying AND with OR. At side 128 the XOR stabilizer has size 32. At the other certified sides from 32 to 4096 it has size 64.

Circular order draws weight an orbit of size $w$ with $g$ raw groups by $w(g-1)!$. For large products, propose the orbit with weight $w$ and accept with probability $(g-1)!/(L-1)!$, where $L$ is the largest selected group count. Independent uniform integer tests for the factors from $L-1$ down through $g$ implement this probability and stop on the first failure. The largest bucket always accepts. This samples the exact weights even when a factorial would have over a million factors.

## Finite coefficient catalogues at other precisions

The gallery stores representatives of orbits of spatial permutations. Each representative records its raw group count, the number of distinct spatial partitions in the orbit and one admissible coefficient rank for each combiner that reaches it. The ranks refer to the independent dyadic generators stored alongside the table. Selecting the first checked witness in each row deduplicates overlaps for any subset. Choose an orbit in proportion to its size, apply the circular order weight when requested, then draw a uniform spatial permutation. The resulting tile has fixed spatial coordinates. Each distinct spatial partition in the orbit receives the same probability.

At the half center, use $u=x(x+1)/2\bmod (N/2)$ on all reflection representatives. At zero, use $u=(x^2-1)/8\bmod (N/4)$ on the odd representatives and fix the even representatives. Each code visits a complete residue interval. For the zero center, write $x=2j+1$ to get $u=j(j+1)/2$ and apply the same triangular-code bijection. In either interval, act by $u\mapsto au+b$ for odd $a$ and arbitrary $b$. For split axes the two affine maps are independent. For a shared center the same map acts on both axes.

These transformations preserve the full constrained polynomial space, including at extra precision. At the half center they substitute $az+2b$ for $z=x(x+1)$. At zero they substitute $1+a(z-1)+8b$ for odd $z=x^2$ and use $z$ on even inputs. The two branches combine into one integer polynomial modulo dyadic $K$ using $z^K$ as the odd indicator. To justify the substitution on the finite representatives, use the triangular-code bijection also at a sufficiently large dyadic period to enumerate every code modulo the operand precision. A word periodic modulo $N$ depends on the code modulo the stated interval width. On moving coordinates the spatial half-shift toggles its top bit, which commutes with every odd affine map. Hence both the admissible words and the required period tests are preserved.

The [coefficient catalogue builder](build_coefficient_orbits.py) enumerates one operand per affine orbit. The images of codes zero and one run through all ordered pairs of opposite parity, so the smallest attainable first pair can be tested before comparing tied orientations. On each axis, identical columns of the coefficient generator matrix identify positions that agree in every candidate. The builder checks that both the affine action and the half-shift descend to these reduced positions. For split it then tests visibility of both half-shifts on the raw rectangle.

The [canonical table comparison](canonical_tables.cpp) first minimizes sequences of row and column multiplicity statistics over the allowed permutations. For tied orientations it minimizes the full first-occurrence equality labels. As every statistic is intrinsic to the partition, all minimizing orientations give the same key on an orbit. The number giving the final minimum is its stabilizer size. The generator compares the full keys across combiners. Complementing both operands supplies the OR witness from an AND representative.

Building larger coefficient catalogues still requires visiting more operand orbits and distinguishing their raw tables. The checked-in scopes keep that cost outside notebook interaction. The ordinary bounded enumerator also serves smaller domains, narrower checked subsets and custom budgets.

## Integer-valued polynomials

The [orbit interpolation result](report.md#integer-valued-polynomials) realizes any residue word on the reflection representatives. For shared operands the spatial partition is recovered from identical raw rows. For split operands the raw field determines both its identical-row and identical-column partitions. After removing repeats, the remaining object is an equality table on distinct operand codes. All arrangements of these effective axis classes are possible. This makes it sufficient to enumerate unordered subsets of the $K$ codes once and count their possible labelings.

The [residue catalogue builder](build_residue_orbits.py) represents each reduced table as a colored graph. Axis vertices represent operand codes. Each raw group occurring more than once has a vertex connected through one vertex per cell to the incident axis vertices. Remaining cells each have a distinct singleton label. A shared table uses unordered pairs and one axis color. A split table uses different colors for rows and columns and omits tables with indistinguishable rows or columns. Every color-preserving graph isomorphism restricts to an allowed axis relabeling, and that relabeling determines the image of every cell and group. Thus canonical graph labeling deduplicates exactly the desired table orbits. [igraph canonical permutations and automorphism counts](https://python.igraph.org/en/main/api/igraph.GraphBase.html#canonical_permutation)

If the shared table has $r$ codes and stabilizer size $h$, it contributes $r!/h$ labeled tables. A split table of shape $r\times c$ contributes $r!c!/h$. For each orbit and combiner the builder retains a witness using the smallest possible pre-precision, so the same data covers $K=4$ and $K=8$. At $K=8$ all seven combiners give 165 shared table orbits and 31,795 split table orbits across the eligible shapes. For each supported shape the sampler multiplies the labeled-table count by the [exact-period spatial partition count](report.md#integer-valued-sampler) on the applicable axes. A uniformly labeled surjective axis word conditioned on distinguishing its half-shift assigns equal probability to each spatial partition and labeling. For split the two assignments are independent. The stored representative determines the actual operand values and preserves the chosen combiner in the saved specification.

## Reproduction

Run from the repository root with the research environment installed. [verify_orbits.py](verify_orbits.py) recomputes every minimum-precision stabilizer and the four product group counts, then checks every nonempty combiner subset against the full side-32 and side-64 enumerations. By default [verify_families.py](verify_families.py) exercises the source-only gallery. With the experimental archives regenerated, its `--archives` option compares histograms indexed by group count and the exact set of witnessing combiners against independent ordered catalogues. It also checks stored witnesses against explicit affine orbits, exercises the intermediate dyadic sizes, and checks each limiting field, its half-shifts and native saved-spec replay for all seven strategies.

```sh
export MPLCONFIGDIR=/private/tmp/rug-symmetric-mpl
py=research/interactive/.venv/bin/python
theory=research/theory/2026-12-02-symmetric-pre-polynomials
"$py" "$theory/verify_orbits.py"
"$py" "$theory/verify_families.py"
"$py" "$theory/verify_orbits.py" --benchmark 1024
"$py" "$theory/verify_orbits.py" --benchmark 4096 --center split --family integer_valued --extra 2
```

For a one-panel timing add `--draws 1`, and use `--strategy order_iid` to measure a circular order draw. The timer covers construction of the final Explore widget, saved specifications and PNG in a fresh Python process. Process peak memory includes the imported notebook libraries.

The coefficient archives can be regenerated with a C++17 compiler and the research Python environment. For example, `"$py" "$theory/build_coefficient_orbits.py" split 32 0` rebuilds the side-32 split minimum. The builder names each output after its center, side and extra precision. Regenerating the residue data requires python-igraph 1.0.0 for the construction only. Run `build_residue_orbits.py` with that library and the research environment on the Python path. Notebook draws read the stored arrays with NumPy.

Large level assignments are stored as sorted raw values and their exact assigned levels in two base64-encoded, little-endian unsigned columns. The native `lookup_packed` operation handles cropped evaluation and JSON round trips. A post-lookup with fewer than 4096 entries uses the ordinary hexadecimal dictionary. Large assignments use vectorized uniform permutations, sampling without replacement, gamma gaps or cell-mass accumulation according to the selected strategy. Sampling through an orbit can change which draw a given seed selects. The explicit lookups preserve previously saved tiles and allow a new saved draw to replay independently of its random generator.
