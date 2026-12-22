# Rug studio v2 internals

This is a proposed implementation design for the save format and random number generation in [Rug studio v2](v2-app.md). The app spec is the source of truth for user-visible behavior. This document proposes the data representations and algorithms used to implement it.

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

The construction record contains `field` with a shape ID and shorter-side dimension in cells, `mainBorder` with an enabled flag and intended width ratio, and `innerGuard` and `outerGuard` with enabled flags, intended width ratios, construction IDs (`single`, `double`, `triple`), and triple-specific `widerBand` and `mirrorBands` fields. The outer guard also has `mirrorInnerGuard`.

Store intended construction size ratios as reduced positive rational pairs of bounded integers (numerator and denominator), restricted to powers of two. Resolve actual and hypothetical construction dimensions according to the [construction rules](v2-app.md#rug-construction). Do not serialize derived dimensions as independent settings.

For an interior rectangle of width and height `W` and `H`, let `D` be the greatest power of two dividing both. A frame of width `w` is fillable exactly when `w` divides both `W` and `H`. For a guard of total width `G`, the widest band has width `G` for Single and `G/2` for Double or Triple. The guard is fillable exactly when that widest width divides both interior dimensions: each preceding narrower band adds a multiple of the widest width to the dimensions. Thus its upper width bound is `D` for Single and `2D` for Double or Triple.

With the main border width `B` dividing both field dimensions, an enabled inner guard must also have `2G` divisible by `B` when the main border is enabled. This gives the additional lower bound `B/2`. A mirrored guard's shared width must satisfy the constraints of both guards; since the widest band divides `2G`, the outer guard condition with the main border enabled further requires the widest band width to divide `2B`. Intersect these bounds with the construction minima. Resolve intended widths by clamping to the resulting power-of-two ranges.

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
- `tileSize`: a tagged union with `mode: "absolute"` and `fullCellCount` (the intended Full fundamental tile cell count) when locked, or `mode: "relative"` and `ratio` (an intended reduced positive rational pair representing the ratio of the Full cell count to the squared reference dimension) when unlocked. Both counts and ratios are powers of two.
- `stretchMultipliers`: horizontal and vertical integer multipliers, stored as an object with `horizontal` and `vertical` fields.
- `symmetryCenter`: intended center ID (`corner`, `tile-center`, `horizontal-edge-center`, `vertical-edge-center`).
- `placementVersion`: version of the sampling-to-display coordinate mapping, stretch, and centering conventions.
- `patternRealizationOverrides`: an array of override records associated with their mathematical draw descriptors, defined below.

Use family IDs `opposite-parity-xor-odd`, `opposite-parity-xor-even`, `opposite-parity-even-pre-powers`, `symmetric-zero-square`, `symmetric-half-square`, and `symmetric-half-diamond`. Use orientation IDs `doubled-horizontal`, `doubled-vertical`, and `full` where applicable. Use combiner IDs `and`, `or`, `xor`, `add`, `absdiff`, `mul`, and `clmul`. Serialize a combiner set in lexicographic order, without duplicates. Store the opposite-parity even pre-powers family's intended group set as `prePowerGroups`. Use string IDs `head:<d>` (where d is the signed relative depth in canonical decimal notation) and `tail`. For example, relative depth 3 is encoded as `head:3`. Serialize group sets in lexicographic order without duplicates, independently of the UI order.

Resolve the intended Full count or the ratio times the square of the resolved reference dimension to the nearest supported Full size on the power-of-two scale. Round ties downward for Full diamond families and upward for Full square families to preserve the reference side across family changes. For the two symmetric square families, use the squares of the supported dyadic reference sides. For the other four families, use half those squares. All families also support count one. Preserve the intended setting through automatic resolution. Derive the sampler's reference side from this effective count and family. Retain that reference side for degenerate domains. Convert between the resolved Full count and ratio when changing sizing modes.

The placement contract computes the actual fundamental lattice and axis periods from the reference mappings and the orientation, then applies stretch and centering. These derived values are available to the UI and geometry resolver without affecting the draw descriptor. For the opposite-parity even pre-powers family, the sampler contract derives the available head groups and tail from the reference side, including the small-domain cases. Resolve the effective selection and fallback indicator from `prePowerGroups` according to the [pattern style rules](v2-app.md#pattern-style); neither is an independently serialized setting.

The color record contains `renderVersion`, the active `colorSpace` ID (`rgb`, `hsv`, `hsl`, `oklch`), and a `colorSpaces` map with the complete settings for all four according to [Color style](v2-app.md#color-style). Use named ranges, each an object with `min` and `max`. Store color levels separately in each color-space record. The renderer's versioned control schema defines the exact allowed values.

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

The `patternFamily` and `samplerVersion` identify the versioned sampler contract. The `domainSize` is the resolved Full reference side. The sampler contract derives operand moduli and other mathematical parameters from that side. Include the effective `shareBasePattern` boolean when the setting affects the draw, the sorted `combiners` set for either symmetric square family or opposite-parity even pre-powers with at least one effective head group, and the sorted effective `prePowerGroups` set for opposite-parity even pre-powers. At reference side one use the domain and family alone, with the sampler version. For a uniquely fixed equality base such as a tail-only draw, omit the sharing flag. Retain the intended settings in the pattern record. The descriptor must identify a valid effective draw.

Define canonical JSON for RNG inputs and descriptor identity: recursively sort object property names lexicographically by ASCII code point, preserve array order, and use JavaScript `JSON.stringify` with no whitespace. Inputs use only ASCII field names and strings, bounded integers, arrays, and objects; object property names are not integer indices. Normalize combiner and pre-power group sets to sorted duplicate-free arrays before serialization.

Use the Full orientation as the family-specific reference coordinate system for sampling and equality-class indexing. The sampler contract defines the small-domain cases. The placement contract maps the same realization to display coordinates for each supported orientation, including their different actual fundamental cell counts and bounding rectangles.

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

`channelNegations` contains three booleans indexed by sampled channel; an absent field means all false. `channelPhases` contains three values in [0, 1) or null, indexed by sampled channel. A null entry or absent field uses the seed-derived phase. `channelAssignment` is a permutation of 0, 1, 2 in color-channel order, with identity as the default. `channelMappings` contains three explicit mathematical mappings or null, indexed by sampled channel; a null entry or absent field uses the seed-derived mapping.

The canonical JSON of a descriptor uniquely identifies its override record and can serve as a lookup key in an in-memory map. Serialize the override collection as an array of records sorted by this key, with no duplicate descriptor identities. The override collection belongs to the enclosing pattern record, so individual override records do not need to include the pattern seeds or RNG version.

Ordinary seed-derived realizations do not need to be serialized. The pattern seeds, versions, and descriptor are enough to recover them. A generated realization may be cached as an implementation detail. Saving, copying or recording history must capture any explicit mappings and overrides needed to reconstruct the exact pattern, not a cache handle.

### Explicit mathematical realizations

Define a versioned tagged union of channel mapping representations. The initial representations should cover the research samplers and compatible legacy patterns:

- `constant`: one normalized channel value.
- `xor-polynomial`: canonical input modulus, post-modulus, sparse polynomial terms (exponent and coefficient), and exact normalization convention. Use a finite representative of the sampled class.
- `partition-levels`: a versioned equality-class evaluator and assigned normalized values indexed by class ID. The evaluator can use a pre-power and twist, symmetric operand-polynomial coordinates, or an equivalent operand function, together with the operand modulus and combiner to identify a class by its raw output. It can also use a direct indexing formula. The evaluator contract defines how to encode its class IDs and corresponding values.

Every representation has its own `representationVersion`, underlying mathematical domain, and enough parameters to evaluate the unphased channel mapping in the family's reference coordinates without consulting the seed. Apply the effective channel negation and phase separately, including for explicit mappings. Represent exact normalized values as numerator and denominator strings, or as a common modulus string and an ordered array of numerator strings. Use an exact modular arithmetic evaluator before converting to floating point for rendering. Explicit level arrays can be large; use an implicit evaluator whenever the underlying mathematics permits it.

For the XOR families, the anchored modular tables in the [positive-valuation union research](../research/theory/2026-11-14-2-xor-positive-valuation-union/report.md) provide a useful canonical comparison representation. For equality samplers, use the raw partition and class levels as the mathematical representation, with the versioned uniform pre-function or operand-function sampler providing the base. A canonical draw descriptor identifies which style the override belongs to; the explicit mapping itself need not be in that sampler's support. Validate its domain and spatial compatibility independently of sampler membership. When base sharing is effective, the complete set of explicit and seed-derived channel mappings must respect the shared-base relationship.

To represent a compatible legacy pattern, encode its mathematical channel mappings in `channelMappings` in the override record for the corresponding `drawDescriptor`. Supply explicit `channelPhases` that reproduce the original values (zero for a mapping that includes the original phase).

### Loading, equality and versioning

Decode and migrate supported schemas into a temporary in-memory workspace before committing the import. Apply the [missing-setting recovery rules](v2-app.md#state-format). Distinguish missing fields from explicit empty arrays and recognized but currently unavailable group IDs. A recovered pattern seed derived from `masterSeed` need not match a lost seed from a later component generation action. Separate structural validation of a record from eligibility to sample its current pattern style.

Define structural equality over normalized complete rug records: normalize record ordering, combiner and pre-power group sets, rational ratios, number encodings, and the ordering of override records by their canonical descriptors. Normalize overrides by omitting identity channel assignments, all-false channel negation arrays, phase or mapping arrays containing only null, and individual phase overrides equal to the corresponding channel's seed-derived phases. Remove records with no remaining override fields. Retain intended settings even when temporarily unavailable. Use this equality for saved-rug comparisons and to represent a working snapshot identical to its saved record as a null draft.

Implement [workspace imports](v2-app.md#workspace-state-export) using the built-in registry and normalized rug equality. Assign fresh user slot IDs to admitted slots when importing rugs. For workspace replacement, preserve unique user slot IDs and maintain a mapping of incoming IDs to resulting IDs, including slots converted from retired built-ins or deduplicated against existing slots. Resolve `selectedSlotId` through this mapping. Slot ID remapping preserves pattern seeds and overrides.

Schema migrations may rewrite encodings but must retain the RNG, sampler, representation and rendering versions necessary for existing rugs. Preserve old versioned evaluators or migrate to equivalent explicit mathematical mappings. A newly generated component can adopt the current RNG and sampler versions; existing seed-derived draws keep their versions through ordinary editing, copying and restoration. Version numerical conversion and RGB quantization as part of the rendering contract.

### IndexedDB state

Use the same logical rug and slot records for autosave. Keep UI preferences, generation histories and the edit history in separate local stores. Version the database layout independently from the portable file schema.

Use an exclusive [Web Lock](https://developer.mozilla.org/en-US/docs/Web/API/Web_Locks_API) named for the local database. Acquire it before opening IndexedDB and hold it for the lifetime of the app instance. While waiting for the lock, show the single-instance notice and do not load or modify local state. Initialize from the database once the lock is acquired. On supported browsers the lock is released automatically when the owning document unloads. If the lock API is unavailable, do not enable workspace access without an equivalent exclusivity guarantee.

Generation actions have a stable local action ID, sequence number, optional whole-rug ID and snapshot, and an array of pattern entries. Each entry stores its prefix and counter, represented granular component IDs, complete component snapshot, and resolved draw descriptor, effective Full tile size, and stretch at generation time. Store enough source geometry to restore relative settings and produce historical previews. Store per-prefix counters and the whole-rug counter in metadata independent of history entries.

For rug edits, store the slot ID, complete before and after working configurations, and relevant UI state, independently of the saved configuration. For workspace edits, use action-specific records: renames store slot IDs and names, reorders store the slot ID and before and after positions relative to stable neighboring slot IDs, and imports and deletions store affected slot IDs, records, and positions. Update the retained record whenever history navigation removes a slot, so its inverse operation restores the latest saved and working configurations. Preserve unrelated slots when restoring positions. Retain absent slot records while reachable by edit history. Do not reuse slot IDs or keep references to mutable objects.

Internally deduplicate immutable snapshots or mappings if useful, while ensuring that any surviving history entry retains all its dependencies. Commit workspace and associated history changes atomically. The portable file is a self-contained export, independent of the database's deduplication strategy.

## Deterministic RNG

### Seed hierarchy

Use `crypto.getRandomValues` to choose a fresh 16-byte master seed for each initialization and generation action. All deterministic derivation after that uses the versioned app RNG. Keep slot UUIDs, history counters and database keys independent of the pattern seeds.

For initialization, derive three channel seeds and one shared base seed for each granular component ID. For a generation transaction, derive all four new pattern seeds for each independently editable selected component's ID or mirrored group's source ID, then commit the resulting component states atomically. Store the four seeds explicitly, using the same seeds for all members of a mirrored group.

The initialization seed is optional recovery metadata; no action counter, generation history, current master seed, or sequence of previous draws is needed to reproduce a rug.

### RNG version 1

Propose SHA-256 for path derivation and ChaCha20 for deterministic counter-based streams. These are precisely specified, portable primitives with no dependence on platform-specific random number generation or global mutable state. The app owns their versioned implementation and test vectors. The seed is not a security credential.

Derive a 32-byte key from a 128-bit `seed` and a path using SHA-256 over the UTF-8 bytes of the canonical JSON array `["rug-rng-v1", seed, path]`. Use the seed's lowercase 32-digit hexadecimal encoding. The caller supplies a master seed for pattern seed derivation or the applicable stored pattern seed for stream derivation.

For example, the input for deriving the field's first channel seed from an illustrative master seed is:

```json
["rug-rng-v1","0123456789abcdef0123456789abcdef",["component","field","channel","0"]]
```

For seed derivation use the first 16 bytes of the resulting hash. For random streams use the entire hash as the ChaCha20 key. Use the IETF ChaCha20 construction with a 96-bit all-zero nonce, 32-bit block counter starting at zero, and the standard 20 rounds. A path-derived key is dedicated to its stream. Read output bytes in block order; the block counter and byte offset define the stream position. Reject stream exhaustion instead of wrapping the counter. A separate path for a further substream is available whenever a sampler requires more capacity.

Use explicit integer arithmetic, byte order and test vectors for cross-language reproducibility. Do not use `Math.random`, the browser's random generator, or an unversioned library PRNG for a deterministic draw.

### Paths

Derive each channel seed from a master seed using `["component", componentId, "channel", channelId]`, where `channelId` is the sampled-channel index as the string `"0"`, `"1"`, or `"2"`. Derive the shared base seed from the same master seed using `["component", componentId, "shared-base"]`. The same conventions work for initialization and generation because each action uses a new master seed. For a mirrored group, `componentId` is the current source's granular ID.

From the stored pattern seeds, derive streams with the prefix `["draw", descriptor]`, followed by a purpose string:

- `"mapping"`: select the mathematical base (polynomial, pre-function and combiner, or symmetric operand function and combiner) using the descriptor with the `shareBasePattern` field omitted. For independent draws, derive this stream separately from each channel seed. For a shared draw, derive it once from the shared base seed.
- `"multiplier"`: for shared no-pre-operation XOR patterns, choose an independent odd multiplier at the sampled post-modulus from each channel seed.
- `"levels"`: assign IID levels to the raw equality classes using each channel's own seed.
- `"phase"`: sample the initial circular value phase using `uniformUnitInterval()` from each channel's own seed, independently of the mapping, multiplier, and levels.

For the multiplier, levels, and phase streams, use the complete effective draw descriptor. Each sampler version defines any further subpaths, their encodings, and their consumption rules. Unneeded streams are left unused.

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

Implement the sampler targets specified in [Pattern style](v2-app.md#pattern-style) using exact integer choices and the versioned research coordinates. For XOR, evaluate the deterministic numerical shift-class representative produced by the versioned sampler. When the base is shared, sample an odd multiplier uniformly for each channel modulo the post-modulus and multiply the anchored polynomial values by it modulo that modulus. At reference side one and for the constant reference-side-two cases, use a zero unphased mapping with no multiplier or level draw.

For equality samplers, sample the uniformly selected effective group, pre-power, combiner, and conditional pre-function, or the conditional symmetric operand function and combiner, as specified for the family. When Tail is drawn use the canonical tail partition. Identify equal combiner outputs exactly. A reference level-assignment algorithm visits canonical class IDs in increasing order, drawing 53-bit numerators and rejecting previously used ones. Canonical class IDs must depend on the spatial partition, independently of raw labels and enumeration order. The sampler contract must specify their deterministic order or a provably equivalent implicit indexing.

Use the sampled equality-class levels directly. Evaluate the circular channel transformations using floating-point arithmetic, with a rounded endpoint of 1 interpreted as 0. Numerical differences may be lost to rounding or color conversion.

For large domains, an explicit set of used numerators and the full class table may be too expensive. The reference algorithm is a distributional and reproducibility specification, not a claim of practical performance at every requested size. Research a compact exact indexing and level-assignment algorithm before freezing the sampler versions. A different draw algorithm or canonical class ordering requires its own version. In particular, replacing the distinct uniform levels with independent hashes of raw labels is not equivalent to this sampler.

### Reproducibility and implementation checks

Use pure draw functions of the stored pattern seeds, RNG version, versioned descriptor, and explicit overrides. Cache by those inputs, never by slot identity. Each worker receives immutable inputs; cancellation, parallel execution, preview resolution, draw order and cache hits do not consume randomness belonging to another draw. A history entry or export must represent the committed settings even if an expensive evaluation is still pending.

Before freezing the version 1 contracts, establish JavaScript tests against fixed reference vectors for canonical JSON encoding, seed derivation, stream blocks, rejection sampling, large integer weights, and representative channel realizations. Use existing mathematical research results as reference cases for the sampler tests. Keep tests and fixtures outside the app's HTML file so the deployed app can remain self-contained. Test the following implementation invariants in addition to the behavioral requirements in the app spec:

- Equivalent effective inputs have byte-identical canonical descriptor encodings, including across all orientations at the same mathematical domain and across all stored combiner selections for tail-only checkerboard draws.
- Independent stream outputs are invariant under evaluation order, parallel execution, and the presence of overrides. Verify that independent mappings use their channel seeds, shared bases use the shared base seed, and each channel independently derives its multiplier, levels, and phase from its own seed. Changing any channel seed preserves the shared base, and changing the shared base seed preserves independent realizations and the channel streams. Verify that distinct RNG versions use distinct cache keys.
- Encoding, decoding, and supported migrations preserve normalized record equality and rendered pixels.
- Versioned sampler fixtures verify the requested class probabilities, equality signatures, tile sizes, and symmetry, including the small-domain cases and shape-specific fallbacks. Geometry fixtures cover odd and even stretch multipliers, frame fillability, mirror constraints, reversible Full size resolution across square and diamond families, and restoration of intended size ratios after clamping.
- Workspace history navigation preserves later saves and unrelated slots, including when an imported or deleted slot is removed and restored. Verify multi-slot deletions and repeated undo/redo.
- A second instance sharing the local database is blocked while another holds the lock. Verify that it cannot modify local state and that it loads the latest autosaved state after acquiring the lock when the first instance closes.
- Closing or reloading the app during an editing gesture or before the coalescing timeout leaves the autosaved workspace and edit history consistent.

The sampler algorithms and representation variants for the largest domains still need mathematical and computational validation. Verify the existing small-domain constructions and the constant side-one case in the app. This proposal fixes the boundary between storage, deterministic randomness and sampling so that those algorithms can be developed and versioned independently.
