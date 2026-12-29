# Technical handoff: mathematical rugs with connected Truchet paths and filled areas

## 1. Task and artistic requirements

Continue my experimental mathematical rug generator. **Assume you have no access to my rug GitHub repository or previous conversation.** Implement the techniques described here, actually render many rugs, and explore combinations of the ideas. This prompt is standalone; a companion package of previous implementations and manifests may also be available. You may choose a different implementation language. Python with NumPy, SciPy, and Pillow worked well.

The concept is a scalar-valued, periodic algebraic rug pattern whose cells are replaced by Truchet tiles. The numerical value determines a tile's geometry, and possibly other properties. Edge ports are standardized. Local strands or areas join globally, and the global connected components determine the color. Keep the numerical sampler, tile alphabet, value-to-tile mapping, connectivity graph, and rasterizer separate.

My preferences:

- Curves should be geometrically tangent-continuous (G¹) where they cross tile seams. Avoid visible kinks, disconnected lines, and an artificial square-cell grid. Thick curved ribbons worked very well. For area partitions, angular edges or multiway junctions can be intentional; distinguish those from failures of smoothness.
- No independently colored background behind the Truchet markings. For strands use a single neutral contrasting substrate, and derive all pattern color from markings. For the area version all pixels should belong to at least one painted area; no second underlying color field.
- Explore permutation-based tile alphabets in combination with connected-path coloring. Use connected-area coloring for filled regions, including possibly overlapping areas where overlap need not imply connectivity.
- Preserve the scalar pattern's axis symmetries in geometry and pigment. Special care is necessary when a symmetry axis bisects cells, rather than running between cells.
- Each field, main border, outer guard, and inner guard is its own infinite periodic tiling. Identify cells modulo that component's fundamental translation lattice, wrap its own connectivity graph at its seams, repeat, and only then clip to the component's physical shape. Do not join the field, border, and guards to one another. Their physical boundaries should be sharp.
- Label each result by its actual base mathematical pattern family, not simply the Truchet construction. Record parameters and component-specific choices.
- Favor strong square/rectangular symmetry, mountain-like/diamond motifs, visible large-scale structure, and interesting detail when zoomed. Avoid griddy/confetti-like noise and dull massive flat regions. Use several resolutions, including very high cell counts.
- Natural algebraic mappings are attractive, but a seeded random mapping from values to tile varieties is fine. Be explicit about the mapping, including when fewer geometries are available than values.
- Show actual full-rug renders and enlarged details. I was very happy with the permutation + connected path experiments, but the string aesthetic eventually got repetitive. The current main avenue is filled-area geometry rather than adding yet more varieties of strings.

## 2. Mathematical base pattern samplers

Notation: N=2^n is a proposed axis period in cells, independent of the field size. Start with N=32,64,128,256; also explore 512 and 1024. x increases right and y down. nu₂(q) is the exponent of 2 in nonzero q. Use exact integer modular arithmetic, not floating-point exponentiation. Use modular Horner evaluation for large powers/polynomials.

The requested current sampler families are:

1. No-pre-operation checkerboard XOR with odd post-powers only, and odd sum of nonconstant coefficients.
2. No-pre-operation checkerboard XOR with even post-powers all of the same 2-adic valuation, and odd sum of nonconstant coefficients.
3. Checkerboard-opposite head/tail using the simple uniform pre-function sampler.
4. Symmetric integer-coefficient operand polynomials centered at 0 or -1/2, sampled at family minimum pre-modulus, with no extra pre-bits.

A combiner means bitwise XOR, OR, AND, ordinary ADD, or absolute difference (ABSDIFF), according to the specified family. Do not automatically reduce ADD modulo the operand modulus. Draw within the indicated family. The gallery may be curated; uniformity of the draws within a family does not imply uniformity over all curated rugs.

### 2.1 No-pre XOR: uniform same-valuation post-polynomials

Set C=2N. Use checkerboard-opposite diagonal sampling

$$
a=(x+y)\bmod C,\quad b=(y-x-1)\bmod C,\quad z=a\mathbin{\mathrm{XOR}}b.
$$

The operands have opposite parity, so z is odd. This already gives a rectangular-grid representation of the checkerboard pattern; do not subsample a second time.

Choose valuation v=0 (odd post-powers), or positive integer v (even post-powers). Set r=2^v, M=C*2^v, w=log₂ M. Allowed nonconstant exponents r,3r,5r,... all have the same valuation v; the sum of their coefficients must be odd. Anchor at z=1, i.e. subtract the value at 1. The output is P(z) mod M.

Efficient uniform Newton-basis sampler, used in the later study:

$$
s=2^{v+3},\quad B_0(z)=z^r-1,\quad
B_j(z)=z^r\prod_{i=0}^{j-1}(z^{2r}-(1+si))\quad(j>0),
$$

$$
d_j=j(v+3)+\nu_2(j!),\qquad d_0=0.
$$

Draw b₀ uniformly among odd residues modulo 2^w; for j>0 with d_j<w, draw b_j uniformly modulo 2^(w-d_j). Stop when d_j≥w. Return P(z)=sum b_j B_j(z) mod M. The original implementation iterated at most C/2 columns, expanded the basis polynomials modulo M, and evaluated by Horner. All nonconstant powers satisfy the valuation constraint, the first coefficient sets the odd-sum/period bit, and the bases vanish at 1. Uniform coefficient coordinates push forward uniformly to the resulting anchored polynomial functions.

Useful even valuations in the experiments were 1 through max(1, log₂ C-4), separately from the odd case. At large positive v the same-valuation family stabilizes to a single generator; the historical fast branch at v≥max(1,log₂ C-5) uses P(z)=(2i+1)(z^(2^v)-1) mod M for uniformly chosen i=0..C/8-1. Its exact code enumerates via seeded start and odd stride. This describes the studied dyadic sizes, not a claim that arbitrary new cutoff choices preserve every property. Verify actual output periods.

For quick deterministic representative examples instead of uniform draws: odd P=3z+2z³-5 mod C; even P=z²+2z⁶-3 mod 2C.

### 2.2 Head and tail: uniform checkerboard-opposite pre-functions

Choose positive even pre-power q. Let d=nu₂(q), K=N*2^d, k=log₂ K, t=x^q mod K. Use a shared pre-function

$$
A(x)=[t+2t(t-1)Q(t)]\bmod K
$$

for both operands. Q is an integer polynomial. Define

$$
h=d+2,\quad a_q=\max(0,\lfloor(k+q-2)/q\rfloor-1),
\quad b_q=\max(0,\lfloor(k+h-2)/h\rfloor-1).
$$

The simple uniform pre-function draw samples D=a_q+b_q coefficients of Q independently uniformly modulo K (degree less than D; zero if D=0). The twist reduction polynomial is the monic t^a_q (t-1)^b_q. Uniform coefficient vectors push forward uniformly onto the pre-function image because the variation is linear in coefficients, even if multiple coefficient vectors produce the same function. Precompute the N values of A.

The tail cutoff is the least even q≥2 such that every even p≥q satisfies p≥n+nu₂(p), where n=log₂ N. Checking even powers up through 64 was sufficient for the studied N≤1024. A head draw chooses an even q below that cutoff; q=2 and q=4 are common examples when admissible. A tail draw uses the cutoff q and Q=0, the canonical erased-even-branch representative. Skip head cases with no admissible head q at tiny periods. Do not claim the tail is an arbitrary random post-polynomial sampler.

Evaluate

$$
R[y,x]=\mathrm{comb}(A((x+y)\bmod N), A((y-x-1)\bmod N)).
$$

Use OR, XOR, ADD, or ABSDIFF. The checkerboard opposite sample has opposite parity operands and the observed full-period cases are diamond-shaped. Check rather than assume the period.

The later study used distinct IID level assignment on the raw equality classes instead of arbitrary post-polynomials here. Enumerate sorted distinct values of R, assign a uniformly random distinct integer in [0,2^53) to each class (sample without replacement); subtract the level of the (0,0) class modulo 2^53. The normalized scalar is the assigned level divided by 2^53. This preserves equality sets and approximates continuous IID level assignment; it does not preserve the order or arithmetic of the combiner's outputs.

### 2.3 Symmetric integer-coefficient operand polynomials

Full Cartesian sampling, not checkerboard-opposite sampling.

- Center 0: u(x)=x², reflection x↦-x, minimum pre-modulus K=2N.
- Center -1/2: u(x)=x(x+1), reflection x↦-x-1, minimum pre-modulus K=N.

Use A(x)=F(u(x)) mod K for an integer-coefficient polynomial F, shared along both axes. No extra pre-bits. Do not use general integer-valued polynomials with rational coefficients or arbitrary independently assigned reflection-orbit words.

A simple exact-in-distribution sampler at these minimum moduli uses Newton polynomials. With epsilon=0 or 1 for centers 0 or -1/2, define

$$
G_j(x)=\prod_{i=0}^{j-1}[x(x+\epsilon)-i(i+\epsilon)],\qquad G_0=1.
$$

For j>0 these products are divisible at all integers by (2j)! when epsilon=1 and (2j)!/2 when epsilon=0. Find the first positive J with

$$
2J-\mathrm{popcount}(J)-\mathbf1_{\epsilon=0}\geq\log_2 K.
$$

All subsequent G_j vanish modulo K. Draw independent uniform coefficients modulo K for G_0,...,G_(J-1). Evaluate the sum at x=0,...,N-1, mod K. These monic Newton basis polynomials span the integer-coefficient function image; uniform coefficients produce uniform distinct operand functions. At the specified minimum modulus the polynomials are N-periodic, as follows from u(x+N)-u(x) being divisible by K. This is a simpler equivalent distribution, not necessarily the same seeded sequence as the retained source.

The original implementation uses independent dyadic image coordinates for increased efficiency and to handle general period constraints. To reproduce it: construct the Newton value matrix for those J columns. Compute period constraints G_j(x+N)-G_j(x) on 2J-1 consecutive integers (sufficient to verify the polynomial difference). Diagonalize modulo K by choosing a nonzero pivot of minimum 2-valuation, swapping rows/columns, scaling the pivot's column by the inverse of its odd part, and clearing row/column by additions while retaining the invertible column transform. A pivot 2^d has image coordinate width log₂ K-d. Multiply the transformed coefficient variable for each period-constraint pivot by 2^(log₂ K-d) to force the constraint to vanish; leave unconstrained variables unrestricted. Evaluate generator images on reflection orbit representatives (N/2+1 for center 0, N/2 for -1/2), diagonalize their image once more, then draw uniform independent coordinates of the calculated widths. Restore the operand word using the representative index min(x,(-x-epsilon) mod N). Source in companion package implements this algorithm.

Reject words invariant under the N/2 shift, conditioning on exact period N of the operand. Combine R[y,x]=comb(A(y),A(x)). OR, AND, XOR, ADD and ABSDIFF are candidates. Center 0 with ADD/OR/XOR, center -1/2 with OR/ADD/AND/ABSDIFF (square tests) or XOR (diamond tests) worked. Reject proposals if the combined pattern does not have the targeted actual axis period or tile shape. Finally apply the same distinct IID equality-class level assignment as in section 2.2.

### 2.4 Older representative formulas for the string experiments

Earlier strand batches used representative formulas rather than the above exact samplers. These are useful for visual regression. The older renderer mirrored the finite rug's scalar grid and tile orientation, and connected its entire finite graph, before the independent periodic-component requirement was specified. For new work use section 3 instead.

- XOR odd/even representative: C=2N, z=C-1-2*(x XOR y), not the checkerboard-opposite formula of section 2.1. Odd normalized label = ((3z+2z³-5) mod C)/2, range modulus N; even = ((z²+2z⁶-3) mod 2C)/8, range modulus N/2. Divisions are exact on these inputs.
- Odd-odd even pre-power representatives: a=(((2x+1)² mod 4N)-1)/8, similarly b for y. Combine with XOR, OR, AND, ADD, or ABSDIFF. Each operand is below N/2; ADD below N.
- Checkerboard opposite q=2 or q=4 with identity twist: K=Nq, R=comb((x+y)^q mod K,(y-x-1)^q mod K) with XOR, OR, ADD, ABSDIFF. R is always odd. Normalize by (R-1)/2; range modulus K for ADD and K/2 otherwise.

For 2-adic/bit experiments use the normalized integer labels or another algebraically justified reduction of the original outputs. If every unnormalized value is odd, its valuation is 0, so width by valuation would be constant. Removing common low bits is intentional and must be documented. For IID levels rank-based bits are legitimate artistic codes but do not preserve the original arithmetic.

## 3. Periodic tiling and symmetry

Start with complete N×N scalar square. Find the least dyadic cyclic shift along each axis that leaves it unchanged. The studied families use equal axis periods. Relabel N with the actual least axis period. If invariant under simultaneous shift (N/2,N/2), it has a diamond-shaped fundamental tile. Verify, don't infer from appearance.

Square translation lattice: vectors (N,0),(0,N). Diamond: vectors (N,0),(N/2,N/2), quotient of N²/2 cells. Use a rectangular representative of width W=N and height H=N/2 for a diamond; square H=N. Define graph neighbors:

    right(x,y) = ((x+1)%W, y)
    down(x,y)  = ((x + (W//2 if diamond and y==H-1 else 0)) % W,
                  (y+1)%H)

Union matching physical ports across both seams. A full square raster of a diamond period is its first half plus the same half cyclically x-shifted by N/2 cells. Unlike a finite rug graph, a quotient connected class can identify several infinite covering copies or a winding component. Coloring by quotient class is intentional; don't describe its finite size as the exact size of an infinite connected region.

Compute each component independently: field, outer guard, main border, inner guard. Give each independent sampler, seed, palette, period, connectivity, and phase. Repeat each period and clip to its rectangular or annular mask. No graph edges across those physical component boundaries. To preserve reflection in the finished composition, align the crop's phase with the intended reflection axes; an arbitrary crop of a symmetric period need not be symmetric.

A starting layout is F×2F field, two guard widths g=max(2,F/32), border width b=max(4,F/16); use integer sizes. Each frame band uses small-period independent texture: outer guard XOR even, border center -1/2 symmetric XOR diamond, inner guard XOR odd. Vary phases/palette deliberately, not via painted flat-color outlines.

### 3.1 Reflection and midcell axes

Detect scalar axis maps x↦(c_x-x) mod N and y↦(c_y-y) mod N by array equality. Candidate constants N-1,0,N/2-1,N/2,1,N-2 sufficed in the historical study. Odd c corresponds to axes between cells, even c to axes bisecting cells. For pixel index X at P pixels per cell, the reflection is X↦(c+1)P-1-X mod NP.

Choose representatives of each reflection orbit; assign the mapped geometry to the representative and its reflected geometry to reflected cells. Reflect all ports, lane order, curves, crossing/over-under order, and membership masks as appropriate. Don't just reverse palette labels or use the same unreflected tile at every occurrence of a value. Axes are independent: reflection flags commute. For diamond periods use the same reflection-orientation flags modulo N/2 in both coordinates so the diagonal half-period survives.

**Reflection-fixed cells:** if 2x=c_x mod N, the local tile itself must be x-reflection invariant; similarly y. If both conditions hold, it must obey both. For example the 64×64 center-0 scalar pattern had 252 special cells (two rows + two columns minus four intersections). Checkerboard XOR often has constants (N-1,0); opposite head/tail (N-1,1); -1/2-centered patterns (N-1,N-1). Detect actual axes rather than relying on these examples.

The area prototype achieved symmetry by folding the assigned local tile: use its left half for x-fixed, top half for y-fixed, or upper-left quadrant for both; mirror the chosen piece(s). Recompute local connected regions, splitting disconnected raster pieces and reconstructing the interval-to-region table **before** establishing global connectivity. This is a position-dependent modification, not restricting to symmetric members of the original alphabet. Rare fragment/port-ambiguity cases need special handling. Folding may produce internal creases and shapes outside the alphabet; it need not preserve G¹. A cleaner production solution is to construct symmetric subalphabets analytically and select compatible states on fixed cells. For strands arbitrary cutting/folding risks violating the matching, so prefer actual symmetric port pairings and reflection-compatible curves/crossings. One fully joined permutation-area control deliberately disabled reflection.

Give reflected global components equal colors, either by coloring the orbit under reflections explicitly (best for strict symmetry), or by using reflection-invariant integer/quantized component statistics as the previous renderer did. Never hash arbitrary component IDs to colors and assume symmetry. Verify pixel reflections, not only scalar reflections.

## 4. Shared graph/geometry architecture

For every tile state precompute identical ordered boundary ports; mapping from boundary ports to local strand/region IDs; vector geometry or local raster membership mask; geometry size/length statistics; and reflected/rotated variants. Strand ports are points. Area ports are whole boundary **intervals** separated by marks.

Create one graph node per local strand (exactly two ports) or local region (possibly many ports, or no ports; retain interior-only regions). Union matching ports of every adjacent cell in section 3. Over/under crossings or overlapping fills do NOT automatically connect different nodes. A strand graph has two connections per node in the periodic tiling, counting multiplicity; areas can branch. Intentionally grouped disconnected pieces may share a logical region if the particular experiment allows that; distinguish this from ordinary topological connectedness.

Use sparse connected-components or union-find, with precomputed local port tables and contiguous node offsets. Do not flood-fill giant completed images or allocate millions of Python objects. For rendering, use each tile's cached local mask and the global color of its component ID. Compose repeated fundamental tiles only after labeling connectivity.

## 5. Strand tiles: permutation, weaving, and continuous pigment

The string experiments included classic Smith arcs, binary mosaics and independent switches, hierarchical/quaternary routes, thick ribbons, nested and inlaid markings, algebraic permutation routing, independently selected geometry/color sources, and globally colored paths. The most substantial retained code covers the permutation suite and its 28-design number-theoretic follow-up, not every early sketch pixel-for-pixel.

### 5.1 Geometry and boundary ports

For L lanes per side choose positions (i+1/2)/L, i=0,...,L-1. The special two-lane woven tile uses 1/3 and 2/3. Use the unit square, sides N,E,S,W. In the strand code lanes increase with physical x on N/S and physical y on E/W (equal index mates on opposite sides; reverse indices if using clockwise numbering).

Inward normals are (0,1),(-1,0),(0,-1),(1,0). For a strand with endpoints P0,P3 use a cubic Bezier whose control points P1=P0+h0*n0 and P2=P3+h1*n3 have positive handle lengths. For adjacent sides use quarter-ellipse-like curves: h0 is kappa times the absolute projection of P3-P0 onto the first inward normal, h1 similarly at the second, kappa=4/3*tan(pi/8). Equal radius gives a quarter-circle approximation. Opposite-edge connections can use short straight normal collars (~0.025–0.075 cell units) followed by a cubic with normal handles. This ensures G¹ at the ports (neighboring tangent lines are identical). Check curves remain in their cell, aside from intended endpoints. Sample curves densely (previously 97 points) and compute refined point-to-segment distance, or use vector curves; thick offset polygons can self-intersect.

A visual crossing is a weave: add a small substrate-colored knockout/halo around the over-strand near the crossing. Do not join graph components at crossings. Choose crossing order deterministically or as part of the code. Typical full widths for L=2 were 0.18–0.24 cell units, L=4 about 0.09–0.12. Fine lines are less successful; high-resolution thick ribbons contribute their colors more substantially. Adjust near crowded crossings, and keep width below port spacing. A plain dark indigo or ivory substrate is useful, not a second scalar-based background.

### 5.2 Algebraic permutation tile alphabets

Set m=2L=2^k. Inputs are N in reverse lane order then S forward; outputs are E forward then W reversed. Each permutation pi pairs input i with output pi(i). This yields adjacent-edge curves; an opposite-edge fabric may pair N↔S and W↔E. All states use all 4L ports exactly once. Families:

| Family                  | Permutation on i in 0,...,m-1               |                   Encoded states |
| ----------------------- | ------------------------------------------- | -------------------------------: |
| XOR                     | i XOR a                                     |                                m |
| Addition                | (i+a) mod m                                 |                                m |
| Odd-unit multiplication | ui mod m, u odd                             |                              m/2 |
| Affine                  | (ui+a) mod m, u odd                         |                             m²/2 |
| Bit-reversed addition   | rev_k((rev_k(i)+a) mod m)                   |                                m |
| Dihedral                | ((-1)^s i+a) mod m                          | 2m (possible small-m degeneracy) |
| Rotate-XOR              | rot_j(i) XOR a (k-bit rotate)               |      m times number of rotations |
| Binary switches         | i XOR b[floor(i/2)], b independently binary |                              2^L |

Affine state v decodes a=v mod m, u=2 floor(v/m)+1. Rotate-XOR uses an allowed bit rotation count; historical code used floor(log₂ k) bits for rotations, so when k is not itself dyadic it restricts the rotation set. Hybrid adds a mode bit choosing adjacent-edge XOR routing vs opposite-edge N/S and W/E independent XOR offsets. Check every pairing really is a bijective perfect matching. Distinguish encoded states from visually distinct states and symmetries. Draw the actual reflected geometry, not just the same state code on both sides of a symmetry axis.

### 5.3 Bit slices and odd-unit/valuation factorizations

For a dyadic integer v use low b bits for geometry (v mod 2^b), upper bits floor(v/2^b) for a pigment statistic; compare high-bit geometry and XOR-folding successive b-bit chunks together. Small codebooks preserve legibility in dense grids.

For nonzero v write v=2^k u with u odd. Use k for local width, ribbon/double-line density, etc., and u for geometry. Historically zero remained a valid tile, with a capped maximal rendering valuation k and u=1. Do not delete that tile, which would break the port continuity. A width law that worked:

$$
w(k)=w_{\min}+(w_{\max}-w_{\min})(\min(5,k)/5)^{0.70}.
$$

Try varying width locally (smooth transitions, below), or constant width along each global component computed from its rounded mean valuation (historically mean times 1.4) or max. Colors may use full scalar or upper bits of odd core.

Odd units modulo 8 form C2×C2: 1,3,5,7 map naturally to bit codes 0,1,2,3 using (u-1)/2. Odd units modulo 16 form C2×C4: write uniquely u=(-1)^s 5^j mod 16, s=0,1 and j=0,1,2,3. Encode j+4s. This is a natural rotation-plus-crossing-order pair.

### 5.4 Four- and eight-state faithful small geometries

A bare Smith tile has one midpoint per edge, paired N↔W and S↔E. Rotating it 180° gives the original, so rotations alone give only two states. Add a filled NW corner accent (historically a disk centered at (0.16,0.16), radius 0.089, drawn off the yarn and colored like its adjacent strand). Now all four rigid rotations are distinct; for cyclic C4 select rotations 0,90,180,270 degrees. For a Klein action select quarter-turns [0,1,3,2] on codes 0,1,2,3, corresponding to the two independent axis flips. Add a third bit for hollow vs filled accent (inner radius about 0.048) for eight states. The accent is a marking, not an extra path with ports. At extremely small sizes a filled diagonal wedge alternative can be considered, but it is not a smooth strand construction.

An eight-state woven tile uses two ports per side, 1/3 and 2/3, numbered N1,N2,E1,E2,S1,S2,W1,W2 in physical increasing lane order. Base pairs are N1↔W1, N2↔E1, W2↔S2, E2↔S1. The first two are tight upper corner turns, the last two sweep across the lower part and cross. The two crossing strands remain distinct graph nodes. Rotate every curve and crossing together by j quarter-turns (four distinct positions of the crossing); independently choose which of last two strands passes over (bit s). Use low three bits or j+4s from the odd-unit decomposition mod 16. These were actually rendered, not just proposed.

### 5.5 Seamless local width and tint combined with global pigment

Assign a global base pigment to each path. Optionally blend it with a locally varying cell pigment (from full, upper-bit or odd-core scalar). A shared port has equal endpoint width w_e=(w_here+w_neighbor)/2 and equal tint C_e=(C_here+C_neighbor)/2. Both shared values must be computed with periodic neighbors from the same component. Parameterize along a strand from start port to center to end. Interpolate endpoint to local value with smoothstep S(t)=t²(3-2t) on each half. This gives flat width/tint gradients at endpoints and avoids edge notches. The pigment is (1-alpha) times the global color plus alpha times the smoothly varying tint (alpha 0 for pure component coloring; about 0.48–0.78 for prior gradients). Width can be constant global or smoothly local as desired. The historical raster used 3x local supersampling and an exact shared one-output-pixel edge strip with the intended width and color. Both adjoining cells use the same coverage. A collar may help discretization but isn't a substitute for G¹ curve geometry.

Earlier alternative controls included adaptive thickness by component size, narrow inlaid bands, finite edge caps, aggregate vs contrast/length colors and cross-region connected graphs. Treat finite exterior caps and whole-rug graph joins as historical only; new experiments should use separate periodically wrapped components.

## 6. Filled-area Truchet constructions (main direction)

Replace the ribbon marks with entire color regions. Mark key points at the tile boundary, connect them with separating edges, or group the boundary intervals into subsets representing logical areas. Color by global region. All pixels are filled by region memberships, possibly several where areas overlap. Multiple memberships may be kept independent even where visually overlapping. No fixed background beneath them.

Use the same boundary alphabet for all local states in a given component. Two useful conventions:

- Mid-edge markers: p marks per side at (j+1/2)/p, total 4p cyclic marks. Area port i is the interval from mark i to mark i+1 (wrap), so some area intervals straddle corners. Each side has p+1 interval pieces, including two corner half-interval pieces.
- Corner-inclusive markers: p marks per side at j/p, total 4p cyclic intervals, no straddling intervals. Point-only contacts at corners don't connect regions. Four-bank permutations use this convention.

For areas, index the sides clockwise N(left to right), E(top to bottom), S(right to left), W(bottom to top). Neighboring opposite-side interval orders must reverse. Check exact port membership rather than matching coordinates by a guess.

### 6.1 Noncrossing pairings of boundary points

Pair all 4p boundary marks in noncrossing perfect matchings. Each arc separates complementary areas, not a stroke to be colored. The number of pairings is Catalan C_(2p)=binom(4p,2p)/(2p+1): p=1 gives 2, p=2 gives 14, p=3 gives 132, p=4 gives 1430. Enumerate recursively: pair point 0 with odd j; independently enumerate inside (1,...,j-1) and outside (j+1,...,4p-1). Base case empty. For huge alphabets use Catalan unranking.

A smooth exact geometry used before: conformal square-to-Poincare-disk mapping, hyperbolic geodesic between each pair of boundary marks, and then back to square. Geodesics meet the disk circle orthogonally, so they meet ordinary square edge points normally. Noninterleaving pairs don't cross. Rasterize efficiently by inverting the square map into the disk and then mapping to the Klein model, where geodesics are straight chords.

For the square [-1,1]^2 the map from disk to square is

$$
I=B(1/4,1/2)/4,\quad A=\sqrt2\,e^{i\pi/4}/I,\qquad
f(z)=Az\,{}_2F_1(1/4,1/2;5/4;z^4).
$$

z=-1 maps to NW. Invert at each pixel center q=X+iY by damped Newton update z←z-(f(z)-q)*sqrt(1-z^4)/A. Initial guess (X sqrt(1-Y²/2)+iY sqrt(1-X²/2))*exp(-i*pi/4); halve updates leaving open disk. Transform z to Klein coordinate 2z/(1+|z|²); cache per P. Boundary mark at fraction t along clockwise side s has disk angle pi+s*pi/2+theta(t), where theta solves integral from 0 to theta of (sqrt(2)/I)/sqrt(2*sin(2a)) da=2t, theta in [0,pi/2]. Mark equals exp(i*angle). This can be computed once using quadrature and root finding.

Classify each pixel by the signs of the chord cross products. For ordered pair a<b give the corresponding bit to intervals a,...,b-1, and the opposite bit to other intervals. Every distinct boundary signature represents one complementary region. Match the pixel signatures by testing their sides of all chords; assign IDs, 2p+1 regions per pairing. Raster ties can be resolved using nearest valid sample. Ensure edge pixels agree with declared interval memberships. Analytical G¹ continuity at shared marks follows from normal tangents across edges; numerical raster quality nonetheless depends on resolution. Alternatively construct nonintersecting normal-tangent Beziers, but test that they really don't intersect.

### 6.2 Dyck-word recursive binary pairings

A natural 2^b-state subclass: start with word "()". Process b bits high-to-low, wrapping the entire word in parentheses for 0, prepending "()" for 1. Pad with fixed adjacent pairs until length 4p (b≤2p-1). Pair matching parentheses by a stack. Render complementary regions using section 6.1. This is an injective bit-driven subclass before positional folding, with nested/adjacent shapes.

### 6.3 Noncrossing partitions of boundary intervals

Partition m=4p cyclic intervals into blocks; no two blocks alternate a,b,c,d with a,c in one block and b,d in another. Number of noncrossing partitions is Catalan C_m; fixed block count k gives Narayana number binom(m,k)binom(m,k-1)/m. Generate via the Catalan matching bijection: duplicate each interval i to indices (2i,2i+1), enumerate all noncrossing perfect pairings on 2m points, union floor(a/2),floor(b/2) for each pair, canonicalize block labels by first occurrence. For large counts use unranking.

Render each block's hyperbolic convex hull in Klein coordinates: for consecutive member intervals in cyclic order, exclude the gap's area beyond the chord joining the end mark of one member interval to the start mark of the next. A singleton is a cap hull. Noncrossing block hull interiors are disjoint. Fill internal unclaimed pixels with nearest hull using a distance transform; deterministic tie policy. Force edges to agree with declared interval IDs. This produces filled shapes and possibly multiway junctions. It is a raster approximation not necessarily G¹ everywhere. Vary block counts to control the branching factor of the global components.

### 6.4 Binary path and star merging: exactly power-of-two varieties

Start with 4p sectors corresponding to the boundary intervals. For b≤4p-1 independent bits, merge sector i with i+1 if bit i is 1 (path graph), or sector 0 with i+1 if bit i is 1 (star). Because these graphs are forests, different edge subsets produce different partitions: exactly 2^b states before axis variants.

For path merge divide Klein disk into radial sectors by angles of boundary marks; give each sector its merged ID. In square space these may have curved/angular boundaries, with clear geometric motifs. Remove merged interfaces, paint the resulting union. For star merge use hull + nearest-hull fill as above (one anchor group and singleton caps). These were particularly good area constructions; p=3 provided up to 11 bits.

### 6.5 Arbitrary boundary partitions with overlap (Bell space)

All partitions of m=4p boundary intervals, including crossing blocks, are legitimate experimental groupings. Enumerate by restricted-growth strings: first label 0; successive label from 0 to max(previous)+1. There are Bell B_m total or Stirling S(m,k) for exactly k blocks. For p=2, m=8, B_8=4140 is practical; unrank using Bell/Stirling counts when large.

Use the same hull rule as in 6.3, but retain overlapping memberships. A pixel may have a membership bitset containing several region IDs. The overlap alone doesn't join their graph identities. Uncovered pixels are filled with nearest existing hull's memberships. The previous renderer averaged the RGB pigments of all participating global regions equally. Compare other blend/compositing rules if desired. If a logical block uses visually disconnected pieces and they are meant to be grouped, preserve that logical group rather than assuming all partitions have a planar connected interpretation.

Unrestricted block sizes frequently cause one global region to absorb most of the field. Compare fixed block counts (especially more, smaller blocks), sparse groupings and gated groupings. Don't just add independent per-cell color to disguise this.

### 6.6 Area permutation groups; gated alternative

Use four banks of p corner-inclusive intervals with p a power of two. For each N lane i, group it with E(i XOR a), S(i XOR b), W(i XOR c), offsets a,b,c independent mod p. Code space p³ = 2^(3 log₂ p). Render the possibly overlapping hulls. This four-way connectivity often percolates into a single huge area. That happened in a deliberate full permutation control.

A successful gated variant appends log₂ p gate bits. Decode a,b,c from the successive low bit blocks, then gate from remaining bits. For each i let ns,es,ss,ws be the intended four ports. If i==(gate mod p) and gate is odd, join all four. Else if (i XOR gate) is odd, join only ns↔es; otherwise join only ss↔ws. Leave all other intervals as singleton regions. These sparser rules preserve rich interlocking areas with less collapse. Some codes can give equivalent partitions when a particular offset isn't used; don't confuse encoded alphabet size with distinct realized geometry. Experiment with other branching/gating rules.

### 6.7 Independent planar switches

A macrocell is a 3×3 grid of classic two-state filled Truchet microtiles, each with p=1 (section 6.1). Use b≤8 bits to select the first b microtile states; fix remaining ones (historically alternating by microtile index). Union the local region nodes across all 12 interior microtile dividing edges (six horizontal-neighbor, six vertical-neighbor). Include interior-only areas. The resulting macrocell has three midpoint marks per side; use that consistent alphabet to join to neighboring macrocells. Choose P divisible by 3. There are 2^b codes, guaranteed planar at the microtile level and rich even with very few macrocell types.

## 7. Map the output range into tile varieties explicitly

Record distinct scalar count k, codebook cardinality A, realized different states, and mapping:

- Seeded random injective: assign distinct scalar values k distinct sampled codes without replacement if A≥k. This is a single consistent value→tile correspondence, not iid random choice at each occurrence. If A<k, repeat a shuffled permutation of A as needed and shuffle the assignments; this balances the many-to-one projection. Equal scalar always maps to same base state.
- Algebraic direct bits: for normalized dyadic integers use low bits, high bits, odd unit, XOR/add/action or binary switches. Record congruence normalization. Keep unused bits for pigment. Gray code or bit reversal are additional deterministic code permutations.
- Rank/enumerative: compute sorted distinct value rank r=0,...,k-1. For enumerated alphabets with A≥k, spread across via floor(r*(A-1)/max(1,k-1)); otherwise r mod A. Binary alphabets use b=min(available bits,ceil(log₂ k)), at least one bit if needed, then r mod 2^b. This preserves equality when injective but doesn't imply an algebraic operation on raw values.
- Upper-bin: if A<k choose floor(r*A/k), otherwise evenly-space ranks. Small alphabets at high cell count often read better from afar. For genuine dyadic integers one can instead use upper-bit slices.
- Separate geometry and pigment: geometry from selected slice/projection, pigment statistic uses remaining or full scalar. Do not apply those extra values to a cell background.

For both path and area modes, axis-constrained variants are additional position-dependent geometry as in section 3.1. Codebook sizes may be non-dyadic (Catalan/Bell); binary forest merging and many permutation families naturally give powers of two. Choose more ports if more geometric states are useful, not simply to hit an arbitrary state count.

## 8. Color globally and evaluate thoughtfully

Assign pigment by geometric and scalar statistics of the global quotient graph, not by arbitrary graph ID. Use each region/path's mean original normalized scalar (not merely projected tile code), logarithmic size, length/extent (on a quotient avoid non-invariant bounding box estimates), average or maximum valuation (for widths), invariant hash of node count, rounded sum of values and area, and seed. Mixed mean + roughly one palette-bin offset from such a hash worked well. Experimental graph coloring between crossing/neighbor regions can increase contrast, but must operate on reflection orbits for exact symmetry.

For a region with local memberships i of area a_i (pixel count) and scalar s_i, mean = sum(a_i*s_i)/sum(a_i). Palette index=min(last index,floor(mean*palette length)). Overlapping membership area counts separately, then average global pigments at pixels with multiple memberships. Single-color substrate only for strands. For exact symmetry assign pigments per symmetry orbit; invariant-statistic coloring works if all statistics agree exactly. The earlier palettes used earthy muted pigments and strong brightness variation, not exclusively red/green distinctions (I have red-green color vision deficiency).

Example area palettes:

- Lapis: #172b3e #28516b #387f90 #75abb0 #ebe2c6 #d6ad62 #bb713d #853e3e #4b3540.
- Mineral: #172930 #34474d #485c70 #66999b #b1ccbc #ddd0af #cbb068 #aa7645 #834b48 #5a3e3e.
- Terracotta: #3b2826 #66423a #92513f #c56e48 #e6aa70 #efddaf #c4bba0 #6f9a96 #365f67 #213b4b.

Record number of global quotient regions/path components, sizes, median pieces, and largest coverage = largest component mass / total painted membership mass. The unrestricted permutation grouping collapsed into one field region; some Bell and noncrossing partitions similarly yielded a dominant region. That is a meaningful control, not necessarily a rendering error. Conversely extreme fragmentation can yield noise. Try varying local branching and mapping, and retain enough scalar-driven structure. Good rug motifs show up at both overview and zoom.

## 9. Reproduction starting configurations and empirical findings

There were several earlier string batches: initial smaller 16×32 logical fields (classic, mosaic, quaternary, hierarchical, ribbon, inlaid, nested, XOR/add routing), then a 28-design permutation suite with globally colored components, and a 28-design bit-split/2-adic/gradient/faithful-rotation×crossing showcase. The latter mostly used 64×128 fields at 48 pixels/cell or 128×256 at 32 pixels/cell. The permutation suite even tested 256×512 at 24 pixels/cell. Good combinations to reproduce:

- XOR odd + 4-lane odd-unit geometry, valuation-driven local width, raw-value aggregate pigment.
- XOR even + 2-lane XOR, compare low-bit and high-bit geometry at same upper-bit pigment statistic.
- Odd-odd OR + affine permutation, 2 lanes, global color alone or gradual local tint.
- Odd-odd ADD + 4-lane addition permutation, thick stripes.
- XOR odd + 2-lane woven units mod16, global-max valuation width or local width plus tint.
- Checkerboard opposite q=2 XOR + odd-unit woven geometry; q=4 ADD + woven gradients.
- Classic corner-accent cyclic/Klein four states and eight-state filled/hollow accents, and eight-state rotated crossing.

The latest filled-area batch comprised **47 rugs across nine constructions** (pair, recursive, noncrossing partition, path merge, star merge, Bell overlap, four-way permutation grouping, gated permutation, planar switches). Here are selected actual configurations; each field used the new research sampler families, not the older representative formulas. Field size was 64×128 through 1024×2048, with full images up to 11,520×20,736 pixels. Actual period is measured, not assumed equal to the proposal.

|   ID | Area tile mode   | Field family               | Field cells | Proposed N | P px/cell | Parameters                           |
| ---: | ---------------- | -------------------------- | ----------: | ---------: | --------: | ------------------------------------ |
|    2 | pair             | XOR odd                    |      64×128 |         64 |        48 | p=2, random, lapis                   |
|    3 | pair             | head OR                    |      64×128 |         64 |        48 | q=2, p=3, random                     |
|    6 | pair             | tail                       |     256×512 |        128 |        24 | p=3, random, ocean                   |
|    7 | pair             | XOR even                   |    512×1024 |        256 |        12 | v=2, p=3, lapis                      |
|   19 | tree/path        | symmetric -1/2 XOR diamond |     128×256 |        128 |        32 | p=3, rank, ocean                     |
|   20 | star             | head XOR                   |     128×256 |         64 |        32 | q=2, p=3, rank                       |
|   22 | Bell             | XOR odd                    |      64×128 |         64 |        48 | p=2, 6 blocks, random                |
|   26 | full permutation | XOR even                   |      64×128 |         64 |        48 | p=4, rank, reflection off; collapsed |
|   27 | gated            | symmetric 0 ADD            |     128×256 |         64 |        32 | p=4, rank, mineral                   |
|   29 | gated            | tail                       |    512×1024 |        256 |        12 | p=4, random, ocean                   |
|   30 | switch           | XOR odd                    |      64×128 |         64 |        48 | p=3, rank, saffron                   |
|   37 | Bell             | symmetric -1/2 OR          |     256×512 |        128 |        24 | p=2, 6 blocks, mixed pigment         |
|   42 | pair             | XOR even                   |     256×512 |        256 |        24 | v=1, p=1, upper-bin                  |
|   43 | pair             | XOR odd                    |   1024×2048 |       1024 |         8 | p=4, random, mixed, lapis            |
|   46 | gated            | symmetric -1/2 XOR diamond |   1024×2048 |       1024 |         8 | p=4, random, mixed                   |
|   47 | pair             | tail                       |    512×1024 |        512 |        12 | p=1, upper-bin                       |

Historical area seed default was 1000+17*ID; separate band sampler seeds seed+800+i and tile seeds seed+900+i, i=0,1,2 for outer guard, border, inner guard. Palette phases differed by band. Actual random draw implementation uses stdlib Random and NumPy default_rng with particular seed strings; see supplied code for exact sequence if available. Table is a starting set, not the full manifest.

The promising area results were especially binary sector/path or star mergers (strong geometric motifs), gated permutation areas (irregular interlocking mosaic), and noncrossing curved pairings (organic/marbled up close, mathematical from far away). Some full-period 1024 examples had interesting micro-detail but washed-out macrostructure; compare a smaller alphabet or different color scheme. Unrestricted grouping is a useful negative control. Do not interpret these artistic observations as a theorem about all seeds.

## 10. Verification, rendering, deliverables

Implementation and tests:

1. Verify least axis periods, diagonal half-period when present, exact scalar symmetries, and crop phase. Test uniform sampler behavior in small cases when practical.
2. For every strand code verify all ports exactly once, no unintended self-intersection, genuine intended crossing topology, reversed matching edge order where needed, and normal tangents. For areas assert every interval has an intended region ID, every pixel has ≥1 coverage membership, local region connectivity as appropriate, and noncrossing for declared planar modes. Verify fold variants remain compatible.
3. Assert every paired physical port has the same global component ID, including both cyclic seams, with x shift on diamond vertical seam. Test exact repetition of the quotient raster. No cross-component edges between field, border and guards.
4. For smooth geometry, enforce G¹ at shared ports; don't confuse pixel coincidence with tangent continuity. Test equal endpoint widths, pigments, and raster edge strips. Corner-point raster ties can be explicitly special-cased (point contact is not an interval).
5. Test actual RGB reflection for both axes, especially axes passing through centers. The prior 47 area configurations passed representative seam and diamond-period tests at 64×64 and 24 px/cell; corner pixels of corner-port modes were excluded from edge-strip comparison. A later 11-configuration test passed both pixel reflection tests exactly, including midcell fixed axes. These were representative tests, not proof of every native export or of G¹ for all area modes.
6. Diagnose dominant-component collapse, extreme fragmentation, visible seams, symmetry-axis creases, crossing errors, palette-tie artifacts, periodicity, and macro motif legibility. Fix bugs, but retain clearly labeled aesthetic controls that illustrate genuine overconnection.

Rendering: cache local geometry and membership masks at a given P; use sparse graphs and compact component IDs. Chunk vectorized raster creation and export PNG without excessive memory. Use sufficient P to read the geometry (earlier strand tests used 3× supersampling; area tests used exact native pixel membership and antialiased gallery downsampling). For area switches P divisible by 3. High count tests around 8–24 px/cell are exploration, not maximum-quality smooth zoom. For good candidates raise P. A preview at smaller N changes the mathematical pattern, rather than just downsampling the finished image. Preview properly when judging identical configurations.

Deliver many lossless high-resolution PNGs; thumbnails/contact sheets for each construction with actual full rugs and enlarged native-pixel details; tile-alphabet visualization of local geometry; and manifests and code. Every gallery label must identify base field family and actual parameters, tile construction, number of field cells, square/diamond period, codebook/realized state count vs distinct scalar count, quotient component count, largest coverage, and pixel size. Include actual sampler and tile mapping details for all the border/guard components in manifests, even if gallery label focuses on field. Store seeds, coefficients/operand words, moduli, raw or assigned levels, orientation method, palette, and geometry/mapping schemes. Do not label simple representative formulas as uniform research samples. Provide an honest assessment of what is visually strongest and what failed. Don't replace the mathematical texture with unrelated text-to-image artwork.

## 11. Optional companion source package

If supplied, the reproducibility ZIP contains this prompt and both historical standalone Python source sets. It does not require the mathematical rug repo, nor does it include the hundreds of megabytes of original rendered PNGs. Use it to rerender exact configurations or bootstrap a new renderer, not as an obligation to preserve research-prototype design choices.

- strands/perm_rugs.py: 28 algebraic permutation routes and connected whole-rug path experiments. strands/showcase.py: 28 bit-slice, valuation-width, continuous tint, 4/8-state and woven geometry configurations. The finite whole-rug connection model in these old scripts is historical; adapt it to independent periodic components for new work. Supporting verification, tile gallery, and manifests from the older classic experiments are included.
- areas/samplers.py and areas/rugmath/: standalone numerical samplers, including reused research Newton and symmetric image coordinate algorithms. Adapted from the research implementation at revision cb262673cf7062a28d9c6abe85d8d92743b80f72, with no dependency on a repo checkout. The head/tail twist and level assignment are implemented as the simple conditional draws described above. areas/tiles.py: area alphabet geometry/memberships; areas/render.py: independent periodic graphs, symmetry folds, all 47 configurations; areas/verify.py: representative checks. Retained manifests record exact historical parameters.
- Install Python 3.11+, numpy, scipy, pillow. From strands/, run python showcase.py --preview or python showcase.py; python perm_rugs.py for the earlier suite. From areas/, run python render.py --ids 2 19 27 30 43 (include --preview for smaller exploratory grids; omit --ids to generate all 47), python verify.py, and python gallery.py after the full renders. OPENBLAS_NUM_THREADS=1 is an optional performance setting. See each README for more flags. The two scripts generate files in separate local renders/ folders. Preserve the supplied manifests before rerunning if necessary.

The primary success criterion is reproduction of these _types of rugs_, not exact historical pixels. Exact images depend on the original code, seed sequences, rasterization, dependencies, and configuration; the earliest initial sketches survive mainly as manifests. The prompt is self-contained even without that code. Build a fresh, mathematically principled renderer with sharp independently clipped component boundaries, preserved symmetries, smooth joins wherever appropriate, and a broad set of visually distinct exploratory rugs.
