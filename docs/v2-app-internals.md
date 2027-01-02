# Rug studio v2 internals

Define user-visible behavioral requirements in the [Rug studio v2 app spec](v2-app.md). This document specifies the internal representations, algorithms, and implementation contracts, linking to the relevant app requirements where needed.

## Save format

### Principles

- Use UTF-8 JSON for workspace files. Store portable logical state, not rendered images, browser storage keys, or materialized tiles.
- Represent a draft as a complete rug snapshot rather than a patch relative to the saved rug.
- Use descriptive machine identifiers based on the app's terminology rather than UI labels. Use camelCase for record field names and kebab-case for enum values. Use JSON numbers for bounded integers and finite control values, and strings for integers that may exceed JavaScript's exact integer range.
- Use lowercase 32-digit hexadecimal strings for 128-bit seeds, including leading zeros. Encode arbitrary signed integers in explicit mathematical expressions as canonical decimal strings. No BigInt values are serialized as JSON numbers.
- Distinguish schema version, RNG version, sampler version, mathematical representation version, and rendering version. Updating one does not implicitly update the others.

### Workspace envelope

The top-level record has the following fields:

- `format`: the literal string `rug-workspace`.
- `schemaVersion`: initially the integer 1.
- `selectedSlotId`: the identifier of the selected slot, or null for a file with no slots.
- `builtIns`: an array of records with `id` and `draft` (a complete rug or null).
- `userRugs`: an ordered array of records with `id`, `name`, `saved` (a complete rug), and `draft` (a complete rug or null).

For example, the following is a complete envelope for a workspace containing one unmodified built-in and no user-saved rugs. The built-in identifier is illustrative.

```json
{
  "format": "rug-workspace",
  "schemaVersion": 1,
  "selectedSlotId": "builtin:heritage-1",
  "builtIns": [
    {
      "id": "builtin:heritage-1",
      "draft": null
    }
  ],
  "userRugs": []
}
```

Resolve built-in IDs through a bundled immutable registry of complete rug definitions. User slot identifiers are UUIDs generated independently of pattern RNGs, prefixed with `user:`. A slot identifier identifies a workspace entry, not a mathematical pattern. The same rug can appear in several slots.

The two slot arrays can be empty. Local histories, counters, and UI state use separate IndexedDB records.

### Rug record

Each complete rug has the following fields:

- `constructionVersion`: version of the rug construction geometry, supported dimensions, and construction size resolution rules.
- `masterSeed`: the 128-bit master seed used to initialize pattern seeds, or null when unavailable.
- `construction`: all construction settings.
- `components`: an object keyed by the 14 stable granular component IDs.

The construction record contains `field` with a shape ID and shorter-side dimension in cells, `mainBorder` with an enabled flag and intended width ratio, and `innerGuard` and `outerGuard` with enabled flags, intended width ratios, construction IDs (`single`, `double`, `triple`), and triple-specific `widerBand` and `mirrorBands` fields. The outer guard also has `mirrorInnerGuard`. Guards require `mainBorder.enabled` to be true, and `mirrorInnerGuard` requires both guards to be enabled. `mirrorBands` continues synchronizing the triple inner and outer bands even when the guard construction is not `triple`.

Store intended construction size ratios as reduced positive rational pairs of bounded integers (numerator and denominator), restricted to powers of two. Resolve actual and hypothetical construction dimensions according to the [construction rules](v2-app.md#rug-construction). Do not serialize derived dimensions as independent settings.

For a field of shorter side `S` and an interior rectangle of width and height `W` and `H`, let `D` be the greatest power of two dividing both `W` and `H`. A frame of width `w` is fillable exactly when `w` divides both `W` and `H`. The main border width `B` has upper bound `min(S/2, D)`. For a guard of total width `G`, the widest band has width `G` for Single and `G/2` for Double or Triple. The guard is fillable exactly when that widest width divides both interior dimensions: each preceding narrower band adds a multiple of the widest width to the dimensions. Thus its fillability upper bound is `D` for Single and `2D` for Double or Triple, capped further at `S/2`.

With the main border width `B` dividing both field dimensions, an inner guard must also have `2G` divisible by `B`, giving the additional lower bound `B/2`. A mirrored guard's shared width must satisfy the constraints of both guards alongside the main border; since the widest band divides `2G`, the outer guard condition further requires the widest band width to divide `2B`. Intersect these bounds with the construction minima (1, 2, and 4 for Single, Double, and Triple) and the `S/2` cap. Resolve intended widths by clamping to the resulting power-of-two ranges.

Use the following component IDs. These are also the IDs used in RNG paths and local history metadata. The history's display prefixes remain those in the app spec.

- `field`, `mainBorder`
- `innerGuard.single`, `innerGuard.double.inner`, `innerGuard.double.outer`, `innerGuard.triple.inner`, `innerGuard.triple.middle`, `innerGuard.triple.outer`
- `outerGuard.single`, `outerGuard.double.inner`, `outerGuard.double.outer`, `outerGuard.triple.inner`, `outerGuard.triple.middle`, `outerGuard.triple.outer`

Store complete records even for mirrored members. Derive the mirrored groups from construction rather than storing a separate group graph. Treat synchronization as a record invariant, enforced by atomic updates. Component states are values rather than references to other slots.

### Component record

A component consists of `patternStyle` and `colorStyle`. The pattern record contains:

- `channelSeeds`: an ordered array of three 128-bit seed strings indexed by sampled channel (0, 1, 2).
- `sharedBaseSeed`: a separate 128-bit seed string for the shared mathematical base.
- `rngVersion`: version of the deterministic seed expansion and stream primitive.
- `samplerVersions`: a map from each pattern family ID to its sampler version, covering inactive families as well.
- `patternFamily`: currently selected pattern family ID.
- `patternFamilySettings`: a map keyed by pattern family ID, with `patternOrientation`, `shareBasePattern` (default false), `combiners`, and `prePowerGroups` fields as applicable.
- `tileSize`: a tagged union with `mode: "absolute"` and `referenceSideLength` (the intended N in cells) when locked, or `mode: "relative"` and `ratio` (an intended reduced positive rational pair representing the ratio of N to the component's reference dimension) when unlocked. Both lengths and ratios are powers of two.
- `stretchMultipliers`: horizontal and vertical integer multipliers, stored as an object with `horizontal` and `vertical` fields.
- `symmetryCenter`: intended center ID (`corner`, `tile-center`, `horizontal-edge-center`, `vertical-edge-center`).
- `placementVersion`: version of the sampling-to-display coordinate mapping, stretch, and centering conventions.
- `patternRealizationOverrides`: an array of override records associated with their mathematical draw descriptors, defined below.

Use family IDs `opposite-parity-xor-odd`, `opposite-parity-xor-even`, `opposite-parity-even-pre-powers`, `symmetric-zero-square`, `symmetric-half-square`, and `symmetric-half-diamond`. Use orientation IDs `doubled-horizontal`, `doubled-vertical`, and `native` where applicable. Use combiner IDs `or`, `xor`, `add`, and `absdiff` for `opposite-parity-even-pre-powers`, and `and-or`, `xor`, `add`, `absdiff`, `mul`, and `clmul` as applicable for the two symmetric square families (`and-or` evaluates bitwise AND in sampler version 1 because operand complementation makes AND and OR identically distributed; changing this representative requires a new sampler version). Serialize a combiner set in lexicographic order, without duplicates. Store the opposite-parity even pre-powers family's intended group set as `prePowerGroups`. Use string IDs `head:<d>` (where d is the signed relative depth in canonical decimal notation) and `tail`. For example, relative depth 3 is encoded as `head:3`. Serialize group sets in lexicographic order without duplicates, independently of the UI order.

The geometry and pattern-settings resolvers implement the [app specification](v2-app.md#pattern-style). Serialize the intended settings. Use the resolved mathematical domain and effective settings to construct the draw descriptor. The displayed bounds, shape, availability and fallback indicators are derived values.

The color record contains `renderVersion`, the active `colorSpace` ID (`rgb`, `hsv`, `hsl`, `oklch`), and a `colorSpaces` map with the complete settings for all four according to [Color style](v2-app.md#color-style). The ordered color channels are `(Red, Green, Blue)` for `rgb`, `(Hue, Saturation, Value)` for `hsv`, `(Hue, Saturation, Lightness)` for `hsl`, and `(Hue, Chroma, Lightness)` for `oklch`. Use named ranges, each an object with `min` and `max`. Store color levels separately in each color-space record. The `oklch` color-space record also contains a `gamutMapping` object with `mode` (`oklab-clip` or `raw-clip`), `lightnessPull` ($s\in[0,1]$, default 0), and `anchorMix` ($t\in[0,1]$, default 0). The renderer's versioned control schema defines the exact allowed values.

For `oklch` rendering, convert OKLCH to linear sRGB using Björn Ottosson's [standard OKLab matrices](https://bottosson.github.io/posts/oklab/) and apply the IEC 61966-2-1 sRGB transfer function after gamut mapping. Under `raw-clip`, clamp linear sRGB channels directly to $[0,1]$. Under `oklab-clip`, leave colors whose linear sRGB coordinates already lie in $[0,1]^3$ unchanged (which includes all neutral colors with $C_1=0$ and $L_1\in[0,1]$). For out-of-gamut colors ($C_1>0$), project along constant hue $H$ from $(L_1,C_1)$ toward the achromatic anchor $(L_0,0)$ onto the sRGB gamut boundary, following Ottosson's [sRGB gamut clipping](https://bottosson.github.io/posts/gamutclipping/) method and cusp lightness $L_{\mathrm{cusp}}(H)$, then convert the boundary intersection point back to linear sRGB and clamp any numerical overshoot to $[0,1]$. Pin the exact cusp and boundary-intersection numerical routine and reference test vectors in the renderer tests for `renderVersion: 1`. With generalized target anchor $L_{\mathrm{anchor}}=(1-t)\cdot 0.5+t\cdot L_{\mathrm{cusp}}(H)$ and pull strength $\alpha=s^2/(1-s)$ (taking $\alpha=\infty$ at $s=1$), set $L_0=L_1$ when $s=0$, set $L_0=L_{\mathrm{anchor}}$ when $s=1$ or when $0<s<1$ and $L_1=L_{\mathrm{anchor}}$, and otherwise compute:

$$
L_d=L_1-L_{\mathrm{anchor}},\qquad k=2\begin{cases}
1-L_{\mathrm{anchor}} & L_d>0, \\
L_{\mathrm{anchor}} & L_d<0,
\end{cases}\qquad e_1=\frac{k}{2}+\lvert L_d\rvert+\frac{\alpha C_1}{k},
$$

$$
L_0=L_{\mathrm{anchor}}+\mathrm{sgn}(L_d)\frac{k\lvert L_d\rvert}{e_1+\sqrt{\max\bigl(0,\,e_1^2-2k\lvert L_d\rvert\bigr)}}.
$$

The $L_0$ equation above is the rationalized form of Ottosson's adaptive formula $L_{\mathrm{anchor}}+\tfrac{1}{2}\mathrm{sgn}(L_d)\bigl(e_1-\sqrt{e_1^2-2k\lvert L_d\rvert}\bigr)$, written this way to avoid floating-point cancellation when $\alpha$ is large.

### Mathematical draw descriptor and overrides

A draw descriptor is a JSON object containing the effective inputs to the mathematical sampler. For example:

```json
{
  "patternFamily": "opposite-parity-even-pre-powers",
  "samplerVersion": 1,
  "domainSize": 64,
  "shareBasePattern": false,
  "combiners": ["add", "or", "xor"],
  "prePowerGroups": ["head:-1", "head:3", "tail"]
}
```

The `patternFamily` and `samplerVersion` identify the versioned sampler contract. Encode `domainSize` as the resolved reference side length N. Include the effective `shareBasePattern`, `combiners`, and `prePowerGroups` fields only when applicable under the [pattern style rules](v2-app.md#pattern-style). Omitting inapplicable inputs keeps the descriptor identity and RNG streams invariant under changes to their stored values. The descriptor must identify a valid effective draw.

Define canonical JSON for RNG inputs and descriptor identity: recursively sort object property names lexicographically by ASCII code point, preserve array order, and use JavaScript `JSON.stringify` with no whitespace. Inputs use only ASCII field names and strings, booleans, bounded integers, arrays, and objects; object property names are not integer indices. Normalize combiner and pre-power group sets to sorted duplicate-free arrays before serialization.

The sampler and placement versions share a fixed Native reference coordinate system. The placement evaluator maps display coordinates into that reference system so every pattern is mirror-symmetric horizontally and vertically through the center of the rug, using half-cell (integer-pixel) offsets enabled by the fixed 2× cell size whenever a reflection axis passes through cell centers.

Each entry in `patternRealizationOverrides` contains a `drawDescriptor` and optional `channelNegations`, `channelPhases`, `channelAssignment`, and `channelMappings` fields. For example, an override of the first channel's phase could be stored as:

```json
[
  {
    "drawDescriptor": {
      "patternFamily": "opposite-parity-xor-even",
      "samplerVersion": 1,
      "domainSize": 64,
      "shareBasePattern": false
    },
    "channelPhases": [0.75, null, null]
  }
]
```

`channelNegations` contains three booleans indexed by sampled channel; an absent field means all false. `channelPhases` contains three values in [0, 1) or null, indexed by sampled channel. A null entry or absent field uses the seed-derived phase. `channelAssignment` is a permutation of 0, 1, 2 in color-channel order, with identity as the default. `channelMappings`, when present, is the complete explicit mathematical realization defined below. When absent, derive all three mathematical mappings from the seeds.

The canonical JSON of a descriptor uniquely identifies its override record and can serve as a lookup key in an in-memory map. Serialize the override collection as an array of records sorted by this key, with no duplicate descriptor identities. The override collection belongs to the enclosing pattern record, so individual override records do not need to include the pattern seeds or RNG version.

Ordinary seed-derived realizations do not need to be serialized. The pattern seeds, versions, and descriptor are enough to recover them. A generated realization may be cached as an implementation detail. Saving, copying or recording history must capture any explicit mappings and overrides needed to reconstruct the exact pattern, not a cache handle.

### Explicit mathematical realizations

The `channelMappings` object uses a `kind` tag to identify the complete realization:

- `independent`: `channels` contains exactly three ordered unphased channel mapping representations.
- `shared-xor`: `base` is one unphased `xor-polynomial` mapping, and `multipliers` contains three odd integer residues at that base's post-modulus. Multiply the base residues by the respective multipliers modulo the post-modulus before normalization.
- `shared-partition`: `base` is one versioned equality-class evaluator, `rawOutputs` is the sorted duplicate-free array of exact raw combiner outputs, and `levels` contains three parallel normalized level arrays in the same `rawOutputs` order (repeated levels within a channel are allowed).

For descriptors with effective `shareBasePattern: true`, use `shared-xor` for the two no-pre-operation XOR families and `shared-partition` for equality samplers. Otherwise use `independent`. Validate the kind against the descriptor and validate each base, multiplier, and level table against the [explicit realization requirements](v2-app.md#state-format).

The individual mapping representations available in the independent variant are:

- `constant`: one normalized channel value.
- `xor-polynomial`: canonical input modulus, post-modulus, sparse polynomial terms (exponent and coefficient), and exact normalization convention. Use a finite representative of the sampled class.
- `partition-levels`: an equality-class evaluator with a sorted duplicate-free `rawOutputs` array and a parallel normalized level array keyed by exact raw combiner output.

The equality-class evaluator can use a pre-power and twist, symmetric operand-polynomial coordinates, or an equivalent operand function, together with the operand modulus and combiner to compute the exact raw output at each coordinate. It can also use a direct indexing formula. Its versioned contract defines how to encode its raw outputs and corresponding values.

Every mathematical mapping or shared base representation has its own `representationVersion`, underlying mathematical domain, and enough parameters to evaluate the unphased mapping in the reference coordinates without consulting the seed. Apply the effective channel negation and phase separately. Represent exact normalized values as numerator and denominator strings, or as a common modulus string and an ordered array of numerator strings. Use an exact modular arithmetic evaluator before converting to floating point for rendering. Explicit level arrays can be large; use an implicit evaluator whenever the underlying mathematics permits it.

For the XOR families, the anchored modular tables in the [positive-valuation union research](../research/theory/2026-11-14-2-xor-positive-valuation-union/report.md) provide a useful canonical comparison representation. For equality samplers, the partition and corresponding level tables provide the mathematical representation. Validate domain and spatial compatibility independently of sampler membership.

Encode a compatible legacy pattern as an `independent` realization in `channelMappings` and supply explicit `channelPhases` to reproduce its original values (zero for a mapping that includes the original phase).

### Loading, equality and versioning

Decode and migrate supported schemas into a temporary in-memory workspace before committing the import. Apply the [missing-setting recovery rules](v2-app.md#state-format). Distinguish missing fields from explicit empty arrays and recognized but currently unavailable group IDs. A recovered pattern seed derived from `masterSeed` need not match a lost seed from a later component generation action. Separate structural validation of a record from eligibility to sample its current pattern style.

Define structural equality over normalized complete rug records: normalize record ordering, combiner and pre-power group sets, rational ratios, number encodings, and the ordering of override records by their canonical descriptors. Normalize overrides by omitting identity channel assignments, all-false channel negation arrays, phase arrays containing only null, and individual phase overrides equal to the corresponding channel's seed-derived phases. Remove records with no remaining override fields. Retain intended settings even when temporarily unavailable. Use this equality for saved-rug comparisons and to represent a working snapshot identical to its saved record as a null draft.

Implement [workspace imports](v2-app.md#workspace-state-export) using the built-in registry and normalized rug equality. Assign fresh user slot IDs to admitted slots when importing rugs. For workspace replacement, preserve unique user slot IDs and maintain a mapping of incoming IDs to resulting IDs, including slots converted from retired built-ins or deduplicated against existing slots. Resolve `selectedSlotId` through this mapping. Slot ID remapping preserves pattern seeds and overrides.

Schema migrations may rewrite encodings but must retain the RNG, sampler, representation and rendering versions necessary for existing rugs. Preserve old versioned evaluators or migrate to equivalent explicit mathematical mappings. A newly generated component can adopt the current RNG and sampler versions; existing seed-derived draws keep their versions through ordinary editing, copying and restoration. Version numerical conversion and RGB quantization as part of the rendering contract.

### IndexedDB state

Use the same logical rug and slot records for autosave. Keep UI preferences, generation histories and the edit history in separate local stores. Version the database layout independently from the portable file schema. When migrating a local autosaved workspace after an app update retires a built-in, convert each retired built-in to a distinct user-saved slot with a fresh `user:` slot ID without deduplicating it against existing user-saved slots, and remap references to that retired built-in ID in `selectedSlotId` and retained edit history atomically.

Use an exclusive [Web Lock](https://developer.mozilla.org/en-US/docs/Web/API/Web_Locks_API) named for the local database. Acquire it before opening IndexedDB and hold it for the lifetime of the app instance. While waiting for the lock, show the single-instance notice and do not load or modify local state. Initialize from the database once the lock is acquired. On supported browsers the lock is released automatically when the owning document unloads. If the lock API is unavailable, do not enable workspace access without an equivalent exclusivity guarantee.

Generation actions have a stable local action ID, sequence number, optional whole-rug ID and snapshot, and an array of pattern entries. Each entry stores its prefix and counter, represented granular component IDs, complete component snapshot, and resolved draw descriptor, effective reference side length, and stretch at generation time. Store enough source geometry to restore relative settings and produce historical previews. Store per-prefix counters and the whole-rug counter in metadata independent of history entries.

For rug edits, store the slot ID, complete before and after working configurations, and relevant UI state, independently of the saved configuration. For workspace edits, use action-specific records: renames store slot IDs and names, reorders store the slot ID and before and after positions relative to stable neighboring slot IDs, and imports and deletions store affected slot IDs, records, and positions. Update the retained record whenever history navigation removes a slot, so its inverse operation restores the latest saved and working configurations. Preserve unrelated slots when restoring positions. Retain absent slot records while reachable by edit history. Do not reuse slot IDs or keep references to mutable objects.

Internally deduplicate immutable snapshots or mappings if useful, while ensuring that any surviving history entry retains all its dependencies. Commit workspace and associated history changes atomically. The portable file is a self-contained export, independent of the database's deduplication strategy.

## Deterministic RNG

### Seed hierarchy

Use `crypto.getRandomValues` to choose a fresh 16-byte master seed for each initialization and generation action. All deterministic derivation after that uses the versioned app RNG. Keep slot UUIDs, history counters and database keys independent of the pattern seeds.

For both initialization and generation, derive four new pattern seeds once for each independently editable component or mirrored group being initialized or generated, using the component ID or the mirrored group's source ID. Store the four seeds explicitly for each component and copy the source's seeds to every member of its mirrored group. Commit the resulting component states atomically.

The initialization seed is optional recovery metadata; no action counter, generation history, current master seed, or sequence of previous draws is needed to reproduce a rug.

### RNG version 1

Use SHA-256 for both path derivation and deterministic counter-based streams, and `xxHash32` for per-pixel raw-value hashing. These are precisely specified, portable primitives with no dependence on platform-specific random number generation or global mutable state. The app owns their versioned implementations and test vectors. The seed is not a security credential.

Derive a 32-byte key from a 128-bit `seed` and a path using SHA-256 over the UTF-8 bytes of the canonical JSON array `["rug-rng-v1", seed, path]`. Use the seed's lowercase 32-digit hexadecimal encoding. The caller supplies a master seed for pattern seed derivation or the applicable stored pattern seed for stream derivation.

For example, the input for deriving the field's first channel seed from an illustrative master seed is:

```json
["rug-rng-v1","0123456789abcdef0123456789abcdef",["component","field","channel","0"]]
```

For seed derivation use the first 16 bytes of the resulting hash. For random streams use SHA-256 in counter mode with the entire 32-byte path-derived key: block `counter` (a 32-bit unsigned big-endian integer starting at 0) is the 32-byte digest `SHA-256(key || u32be(counter))`. A path-derived key is dedicated to its stream. Read output bytes in block order; the block counter and byte offset define the stream position. Reject stream exhaustion past $2^{32}$ blocks instead of wrapping the counter. A separate path for a further substream is available whenever a sampler requires more capacity.

Use explicit integer arithmetic, byte order and test vectors for cross-language reproducibility. Do not use `Math.random`, the browser's random generator, or an unversioned library PRNG for a deterministic draw.

### Paths

Derive each channel seed from a master seed using `["component", componentId, "channel", channelId]`, where `channelId` is the sampled-channel index as the string `"0"`, `"1"`, or `"2"`. Derive the shared base seed from the same master seed using `["component", componentId, "shared-base"]`. The same conventions work for initialization and generation because each action uses a new master seed. For a mirrored group, `componentId` is the current source's granular ID.

From the stored pattern seeds, derive streams with the prefix `["draw", descriptor]`, followed by a purpose string:

- `"mapping"`: select the mathematical base (polynomial, pre-function and combiner, or symmetric operand function and combiner) using the descriptor with the `shareBasePattern` field omitted. If the effective descriptor contains `shareBasePattern: true`, derive the mapping stream once from the shared base seed. Otherwise derive it separately from each channel seed.
- `"multiplier"`: for shared no-pre-operation XOR patterns, choose an independent odd multiplier at the sampled post-modulus from each channel seed.
- `"levels"`: derive the 32-bit unsigned `xxHash32` seed (first 4 bytes of the path-derived SHA-256 key, unsigned big-endian) used to map exact raw combiner outputs to uniform 32-bit levels in [0, 1) using each channel's own seed.
- `"phase"`: sample the initial circular value phase using `uniformUnitInterval()` from each channel's own seed, independently of the mapping, multiplier, and levels.

For the multiplier, levels, and phase streams, use the complete effective draw descriptor. Prefer distinct path derivations for distinct logical draws (such as choosing a pre-power group, pre-power, combiner, valuation row, or polynomial coordinate vector) rather than consuming them sequentially from one stream, reserving sequential stream consumption for homogeneous numerical sequences (such as polynomial or twist coefficient vectors) or a single rejection-sampling loop. Each sampler version defines its subpaths, encodings, and consumption rules. Unneeded streams are left unused.

For example, the mapping stream of an opposite-parity even pre-power draw uses the path:

```json
[
  "draw",
  {"combiners":["add","or","xor"],"domainSize":64,"patternFamily":"opposite-parity-even-pre-powers","prePowerGroups":["head:-1","head:3","tail"],"samplerVersion":1},
  "mapping"
]
```

The draw path excludes the rug slot ID, granular component ID, sampled-channel index, history ID, color space, channel assignment, channel negation, channel phase, orientation, stretch, symmetry center, tile lock flag, and intended size. The component ID participates only in pattern seed derivation and the sampled-channel index only in channel seed derivation. Each output depends on the applicable seed, RNG version, descriptor, and stream path. Overrides are applied to their outputs.

### Random primitives and distributions

Define the following shared primitives over a path stream:

- `bits(k)`: read the next ceiling of k divided by 8 bytes, interpret them as an unsigned big-endian integer, and mask off bits above k. For k = 0 return zero without consuming bytes.
- `below(n)`: for positive integer n, use `bits(bitLength(n - 1))` and reject values greater than or equal to n. This works for arbitrary-precision sampler counts without modulo bias.
- `uniformUnitInterval()`: return `bits(53)` divided by 2^53, uniformly distributed over the corresponding dyadic grid of exactly representable JavaScript numbers in [0, 1).
- `weightedChoice(weights)`: sum nonnegative integer weights exactly, draw below the positive total, and find the containing cumulative interval in the versioned candidate order.
- `shuffle(values)`: Fisher-Yates, descending from the last index to the first, using `below(i + 1)`.

Implement the [sampler targets](v2-app.md#pattern-style) using exact integer arithmetic and the versioned research coordinates. At `domainSize: 2` for `opposite-parity-xor-even`, use the single canonical anchored mapping ($0$ on input 1 and $1/2$ on input 3, matching $H(z)=(z^2-1)\bmod 16$ normalized by 16) directly without consuming `"mapping"` or `"multiplier"` streams. For seed-derived constant small-domain cases (`domainSize: 1` in any family, and `domainSize: 2` in `opposite-parity-even-pre-powers`, `symmetric-half-square`, and `symmetric-half-diamond`), use unphased channel value 0 directly without consuming `"mapping"` or `"levels"` streams; explicit `constant` realizations retain their stored values.

For nonconstant equality-sampler draws in sampler version 1, compute the exact nonnegative integer raw combiner output $r$ at each evaluated coordinate, encode $r$ as an 8-byte unsigned little-endian integer, compute `xxHash32` over those 8 bytes using the 32-bit unsigned big-endian seed taken from the first 4 bytes of the channel's `"levels"` path-derived SHA-256 key, and divide the unsigned 32-bit digest by $2^{32}$ to obtain an exact IEEE-754 float64 level in $[0,1)$. This evaluates in constant time per pixel without materializing a class table or tile; rare collisions between distinct raw values are permitted, since distinct hashed levels that land sufficiently close in $[0,1)$ already quantize to identical 8-bit colors.

Use the resulting channel levels directly. Evaluate the circular channel transformations using floating-point arithmetic, with a rounded endpoint of 1 interpreted as 0. Numerical differences may be lost to rounding or color conversion.

### Reproducibility and implementation checks

Use pure draw functions of the stored pattern seeds, RNG version, versioned descriptor, and explicit overrides. Cache by those inputs, never by slot identity. Each worker receives immutable inputs; cancellation, parallel execution, preview resolution, draw order and cache hits do not consume randomness belonging to another draw. A history entry or export must represent the committed settings even if an expensive evaluation is still pending.

Before freezing the version 1 contracts, establish JavaScript tests against fixed reference vectors for canonical JSON encoding, seed derivation, stream blocks, rejection sampling, large integer weights, and representative channel realizations. Use existing mathematical research results as reference cases for the sampler tests. Keep tests and fixtures outside the app's HTML file so the deployed app can remain self-contained. Test the following implementation invariants in addition to the behavioral requirements in the app spec:

- Equivalent effective inputs have byte-identical canonical descriptor encodings, including across all orientations at the same mathematical domain and across changes to settings that are inapplicable in the current domain.
- Independent stream outputs are invariant under evaluation order, parallel execution, and the presence of overrides. Verify that independent mappings use their channel seeds, shared bases use the shared base seed, and each channel independently derives its multiplier, levels, and phase from its own seed. Changing any channel seed preserves the shared base, and changing the shared base seed preserves independent realizations and the channel streams. Verify that distinct RNG versions use distinct cache keys.
- Initialization and generation maintain identical stored pattern seeds across every mirrored group.
- Encoding, decoding, and supported migrations preserve normalized record equality and rendered pixels. Verify rejection of incomplete mapping sets, shared-base representation mismatches, and invalid multipliers or level tables.
- Versioned sampler fixtures verify the requested class probabilities, equality signatures, tile sizes, and symmetry, including the small-domain cases. Geometry fixtures cover odd and even stretch multipliers, frame fillability, mirror constraints, stable reference side lengths across family and orientation changes, and restoration of intended size ratios after clamping.
- Workspace history navigation preserves later saves and unrelated slots, including when an imported or deleted slot is removed and restored. Verify multi-slot deletions and repeated undo/redo.
- A second instance sharing the local database is blocked while another holds the lock. Verify that it cannot modify local state and that it loads the latest autosaved state after acquiring the lock when the first instance closes.
- Closing or reloading the app during an editing gesture or before the coalescing timeout leaves the autosaved workspace and edit history consistent.

Verify the small-domain constructions, the constant cases, and the raw-value hash vectors across the full range of domain sizes before freezing version 1. This specification fixes the boundary between storage, deterministic randomness, sampling, and color rendering so that each layer can be tested and versioned independently.
