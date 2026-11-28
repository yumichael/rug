# Rug studio v2 internals

This is a proposed implementation design for the save format and random number generation in [Rug studio v2](v2-app.md). The app spec governs user-visible behavior. The identifiers, encodings and algorithms below are proposed contracts to review before implementing them.

## Save format

### Principles

- Use UTF-8 JSON with the `.rugs` extension. Store portable logical state, not rendered images, browser storage keys, or materialized tiles.
- Store each rug as a complete configuration, including inactive components and remembered settings. A draft is a complete rug snapshot, not a patch relative to the saved rug.
- Use stable machine identifiers instead of UI labels. Use JSON numbers for bounded integers and finite control values, and strings for integers that may exceed JavaScript's exact integer range.
- Use lowercase 32-digit hexadecimal strings for 128-bit seeds, including leading zeros. Encode arbitrary signed integers in explicit mathematical expressions as canonical decimal strings. No BigInt values are serialized as JSON numbers.
- Distinguish schema version, RNG version, sampler version, mathematical representation version and rendering version. Updating one does not implicitly update the others.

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

Built-in identifiers are assigned permanently by the app and refer to immutable complete rug definitions in a bundled registry. User slot identifiers are UUIDs generated independently of pattern RNGs, prefixed with `user:`. A slot identifier identifies a workspace entry, not a mathematical pattern. The same rug can appear in several slots.

Export the current built-in IDs even if they have no drafts. The format can also represent a single user rug with an empty built-in list. Include no edit history, generation history, generation counters, view orientation, component selection or other UI preferences in the envelope.

### Rug record

Each complete rug has the following fields:

- `constructionVersion`: version of the construction, rounding and pattern placement rules.
- `initialSeed`: the 128-bit seed used to initialize component seeds, or null when unavailable.
- `construction`: all construction settings.
- `components`: an object keyed by the 14 stable granular component IDs.

The construction record contains `field` with a shape ID and base dimension in cells, `border` with an enabled flag and intended width ratio, and `innerGuard` and `outerGuard` with enabled flags, intended width ratios, construction IDs (`single`, `double`, `triple`), and their retained triple-specific `widerBand` and `mirrorBands` settings. The outer guard also has `mirrorInnerGuard`. Retain the triple-specific settings when a single or double guard is active.

Store ratios as reduced positive rational pairs of bounded integers (numerator and denominator). The border ratio uses the field's shorter side as its reference length; guard ratios use the retained main border width. The geometry resolver calculates allowed widths from the intended ratios and construction constraints, with a fixed versioned rounding and tie-breaking rule. Actual dimensions are derived, including the hypothetical dimensions of inactive components. They are not independent settings.

Use the following component IDs. These are also the IDs used in RNG paths and local history metadata. The history's display prefixes remain those in the app spec.

- `field`, `border`
- `inner.single`, `inner.double.inner`, `inner.double.outer`, `inner.triple.inner`, `inner.triple.middle`, `inner.triple.outer`
- `outer.single`, `outer.double.inner`, `outer.double.outer`, `outer.triple.inner`, `outer.triple.middle`, `outer.triple.outer`

Store complete records even for mirrored members. Derive the mirrored groups from construction rather than storing a separate group graph. Synchronization is an invariant of the rug record; a transaction that changes a member updates the entire group. Disabling mirroring leaves the records intact. Copying and restoring transfer the source pattern state, not a reference to another slot.

### Component record

A component consists of `pattern` and `color`. Pattern state contains:

- `seed`: the component's current 128-bit seed.
- `rngVersion`: version of the deterministic seed expansion and stream primitive.
- `samplerVersions`: a map from each pattern family ID to its sampler version, covering inactive families as well.
- `family`: currently selected family ID.
- `families`: settings remembered separately for each family. Keep orientation for each checkerboard family and the combiner set for each even pre-power family.
- `tile`: a tagged union of absolute or relative sizing. Store `mode: "absolute"` with the two base periods in cells when locked; store `mode: "relative"` with the intended ratios of the two base periods to the natural component domain when unlocked.
- `stretchExponents`: two nonnegative integers, representing powers of two relative to the native stretch in each axis.
- `symmetryCenter`: intended center ID (`corner`, `tile-center`, `horizontal-edge-center`, `vertical-edge-center`).
- `placementVersion`: version of the sampling-to-display coordinate mapping, stretch and centering conventions.
- `overrides`: a map keyed by the mathematical draw descriptor defined below.

Use family IDs `checkerboard-xor-even`, `checkerboard-xor-odd`, `checkerboard-even-pre-powers`, and `odd-odd-even-pre-powers`. Use orientation IDs `horizontal`, `vertical`, and `diagonal`. Use combiner IDs `and`, `or`, `xor`, `add`, `absdiff`, `mul`, and `clmul`. Serialize a combiner set in lexicographic order, without duplicates.

For borders and guard bands, the natural pattern domain is a square determined by band width, as in the legacy renderer. For the field it is determined by the field dimensions. The geometry resolver maps the requested tile dimensions to supported least-period pairs for the selected family and orientation. Resolve all actual tile and stretch settings before sampling. Keep the intended sizing and stretch settings when a temporary geometry constraint changes the effective values. When locking or unlocking tile size, convert between absolute periods and relative ratios using the current resolved domain and periods.

The color record contains `renderVersion`, the active `space` ID (`rgb`, `hsv`, `hsl`, `oklch`), and a `spaces` map containing the complete settings for all four. Use named channel ranges rather than positional arrays for color-space-specific ranges. For example, RGB has red, green and blue ranges, gamma, saturation and color levels; HSV has saturation and value ranges and color levels; HSL uses lightness in place of value; OKLCH has chroma and lightness ranges and color levels. Represent each range as an object with `min` and `max`. The renderer's versioned control schema specifies the exact supported settings, allowed values and quantization. Retain independent values for settings appearing in multiple color spaces.

### Mathematical draw descriptor and overrides

Separate the current pattern style from the identity of a seed-derived draw. Define a canonical draw descriptor as the following JSON array of fixed-position fields:

```json
[
  "checkerboard-even-pre-powers",
  1,
  "doubled-checkerboard-opposite",
  [64, 64],
  ["add", "or", "xor"]
]
```

The fields in order are family ID, sampler version, canonical sampling regime, canonical base period pair, and sorted combiner set. Use an empty combiner array for XOR families. The periods are resolved before stretch. The sampler contract defines how the periods determine its operand modulus and any other mathematical domain parameters. Any additional user-adjustable input to a future sampler must be included in its versioned descriptor.

Use the compact JSON serialization of this array as the override key. The descriptor uses only ASCII IDs and bounded integers, with no objects or floating-point numbers, so its encoding is unambiguous. Compare descriptors, not UI labels or the order in which the user reached a setting.

Propose using one canonical doubled orientation, transposing the coordinates and period axes for the other doubled orientation. Thus switching between horizontal and vertical doubling reuses the draw when the canonical periods are the same. Diagonal sampling uses a different regime. The canonical coordinate maps and any small-domain extensions are part of the sampler and placement contracts.

An override record contains `channelPhases` (three values in [0, 1), indexed by sampled channel), `channelAssignment` (a permutation of 0, 1, 2, listed in color-channel order), and an optional `channels` array of explicit mathematical realizations. Missing phases or assignment in an override use zero phases and identity assignment. Missing explicit channels are evaluated from the seed. Overrides are scoped to the current component seed and RNG version; generating a fresh seed clears the entire override map. Phase adjustments are applied after the sampled channel's own base values, and follow the sampled channel through reassignment.

Ordinary seed-derived realizations do not need to be serialized. The seed, versions and descriptor are enough to recover them. A generated realization may be cached as an implementation detail. Saving, copying or recording history must capture any explicit mappings and overrides needed to reconstruct the exact pattern, not a cache handle.

### Explicit mathematical realizations

Define a versioned tagged union of channel mapping representations. The initial representations should cover the research samplers and compatible legacy patterns:

- `constant`: one normalized channel value.
- `xor-polynomial`: canonical input modulus, post-modulus, sparse polynomial terms (exponent and coefficient), and exact normalization convention. Use a finite representative of the sampled class.
- `pre-power-lookup`: shared pre-power and twist polynomial, operand modulus, combiner ID, and a mapping from reachable raw combiner outputs to normalized values.
- `partition-levels`: a versioned compact equality partition evaluator and levels indexed by its canonical class IDs. The evaluator may be a pre-map and combiner, an unordered-pair indexing formula, or another mathematically equivalent representation.

Every representation has its own `representationVersion`, canonical sampling regime, canonical base periods and enough parameters to evaluate a cell without consulting the seed. Represent exact normalized values as numerator and denominator strings, or as a common modulus string and an ordered array of numerator strings. Use an exact modular arithmetic evaluator before converting to floating point for rendering. Explicit level arrays can be large; use an implicit evaluator whenever the underlying mathematics permits it.

For the XOR families, the anchored modular tables in the [positive-valuation union research](../research/theory/2026-11-14-2-xor-positive-valuation-union/report.md) provide a useful canonical comparison representation. For equality samplers, the raw partitions and class levels in the [odd-odd research](../research/theory/2026-11-21-odd-odd-samplers/report.md) are the corresponding representation. A canonical draw descriptor identifies which style the override belongs to; the explicit mapping itself need not be in that sampler's support. Validate its domain and spatial compatibility independently of sampler membership.

For legacy conversion, construct a complete v2 rug, generate component seeds, and put translated channel mappings in the matching descriptor's override record. Preserve the actual compatible pattern through the explicit evaluator, without attempting to find a seed that generates it. This is a representation contract, not a requirement to implement an automatic legacy importer. Legacy patterns that cannot satisfy the v2 spatial or color constraints need a separate conversion decision.

### Loading, equality and versioning

Parse and validate the entire file before mutating the workspace. Migrate supported schema versions to the current in-memory schema. Recover missing settings and seeds according to the app spec. Use the initialization seed to derive a missing component seed if available; this is a recovery rule, not a way to reconstruct a lost independently rerolled seed. Reject unsupported versions or invalid explicit representations with a useful message rather than silently generating a different pattern. Allow intentionally empty combiner sets as editable invalid styles, but do not attempt to sample them.

Normalize record ordering, combiner sets, rational ratios, number encodings and override keys when comparing complete rugs. Compare their logical state, including hidden settings, intended settings, seeds, versions and overrides; do not compare rendered previews. A null draft means that the working state equals the saved state. Undo restores a complete working snapshot and compares it against the currently saved rug to determine whether a draft remains.

Keep current built-in IDs in their shipped order. Resolve retired IDs using the immutable registry and convert them to user slots. When importing rugs, assign new slot IDs to admitted slots, applying the spec's name and saved-rug deduplication rules. When importing a workspace, preserve its user slot IDs where unique and remap any IDs that must change, including the selected-slot reference. If the selected slot cannot be recovered, select the first current built-in. None of these identity changes alters component seeds or overrides.

Schema migrations may rewrite encodings but must retain the RNG, sampler, representation and rendering versions necessary for existing rugs. Preserve old versioned evaluators or migrate to equivalent explicit mathematical mappings. A newly generated component can adopt the current RNG and sampler versions; existing seed-derived draws keep their versions through ordinary editing, copying and restoration. Version numerical conversion and RGB quantization as part of the rendering contract so that a renderer update does not silently recolor saved rugs.

### IndexedDB state

Use the same logical rug and slot records for autosave. Keep UI preferences, generation histories and the edit history in separate local stores. Version the database layout independently from the portable file schema.

Generation actions have a stable local action ID, sequence number, optional whole-rug ID and snapshot, and an array of pattern entries. Each entry stores its prefix and counter, represented granular component IDs, complete component snapshot, and resolved base periods and stretch at generation time. Store enough source geometry to restore relative settings and produce historical previews. History counters and IDs belong to the browser installation, not individual slots, and are never reused when entries are pruned or cleared.

Edit history records before and after working snapshots and relevant UI state for rug edits, and slot-list changes for workspace edits. Do not keep references to mutable objects. Internally deduplicate immutable snapshots or mappings if useful, while ensuring that any surviving history entry retains all its dependencies. Commit a completed editing action and its associated workspace and history changes atomically. The portable file is a self-contained export, independent of the database's deduplication strategy.

## Deterministic RNG

### Seed hierarchy

Use `crypto.getRandomValues` to choose a fresh 16-byte master seed for each initialization and generation action. All deterministic derivation after that uses the versioned app RNG. Slot UUIDs, history counters and database keys are not pattern seeds.

Derive the initial seed for each granular component from the initialization master seed and its stable component ID. For each generation action, derive a new seed for each selected independent component or mirrored group from the fresh master seed and the ID of its source component. Assign the same seed and pattern state to every member of a mirrored group. Unselected independent components keep their seeds.

Persist the actual component seeds individually. The initialization seed is optional recovery metadata; no action counter, generation history, current master seed or sequence of previous draws is needed to reproduce a rug. A copied component retains its seed rather than deriving one from its destination identity.

### RNG version 1

Propose SHA-256 for path derivation and ChaCha20 for deterministic counter-based streams. These are precisely specified, portable primitives with no dependence on platform-specific random number generation or global mutable state. The app owns their versioned implementation and test vectors. The seed is not a security credential.

Use the following binary framing to derive a 32-byte key from a 16-byte seed and a path of ASCII string segments:

1. Append the ASCII bytes of `rug-rng-v1`, followed by a zero byte.
2. Append the 16 raw seed bytes in their serialized hexadecimal order.
3. Append the path segment count as an unsigned 32-bit big-endian integer.
4. For each segment, append its byte length as an unsigned 32-bit big-endian integer, followed by its ASCII bytes.
5. Hash the resulting bytes with SHA-256.

For seed derivation use the first 16 bytes of the resulting hash. For random streams use the entire hash as the ChaCha20 key. Use the IETF ChaCha20 construction with a 96-bit all-zero nonce, 32-bit block counter starting at zero, and the standard 20 rounds. A path-derived key is dedicated to its stream. Read output bytes in block order; the block counter and byte offset define the stream position. Reject stream exhaustion instead of wrapping the counter. A separate path for a further substream is available whenever a sampler requires more capacity.

Use explicit integer arithmetic, byte order and test vectors for cross-language reproducibility. Do not use `Math.random`, the browser's random generator, or an unversioned library PRNG for a deterministic draw.

### Paths

Paths below are arrays of strings; braces in descriptions denote a substituted value rather than literal characters.

Derive a component seed from a master seed using `["component", componentId]`. The same convention works for initialization and rerolling because each action uses a new master seed. For a mirrored group, `componentId` is the current source's granular ID.

From a component seed, derive channel streams with the prefix `["draw", descriptor, channelId]`, where `descriptor` is the canonical compact JSON described above and `channelId` is the string `"0"`, `"1"` or `"2"`. Append a purpose string to create separate streams:

- `"mapping"`: select the mathematical mapping or equality partition, including any exact weighted choices and rejection sampling needed by the versioned sampler.
- `"levels"`: place the selected equality classes on the numerical value grid.
- `"base-phase"`: sample any initial circular value phase required by the sampler.

Each sampler version defines any further subpaths, their encodings and their consumption rules. In particular, the mapping algorithm must select uniformly over the required union, not select the combiner uniformly and then sample its individual family. If a sampler does not need a purpose stream it leaves that stream unused.

For example, the mapping stream of sampled channel 1 in the earlier descriptor has the path:

```json
[
  "draw",
  "[\"checkerboard-even-pre-powers\",1,\"doubled-checkerboard-opposite\",[64,64],[\"add\",\"or\",\"xor\"]]",
  "1",
  "mapping"
]
```

The draw path intentionally excludes the rug slot ID, granular component ID, history ID, color space, channel assignment, channel phase, stretch, symmetry center, tile lock flag, and intended ratios. The component ID participates only when deriving a new component seed. A component seed and descriptor must reproduce the same draw when moved to a different rug or component. Changing a setting affects the draw only if it changes the canonical descriptor or the component seed.

### Random primitives and distributions

Define the following shared primitives over a path stream:

- `bits(k)`: read the next ceiling of k divided by 8 bytes, interpret them as an unsigned big-endian integer, and mask off bits above k. For k = 0 return zero without consuming bytes.
- `below(n)`: for positive integer n, use `bits(bitLength(n - 1))` and reject values greater than or equal to n. This works for arbitrary-precision sampler counts without modulo bias.
- `uniform53()`: return `bits(53)` divided by 2^53, uniformly distributed over the corresponding dyadic grid.
- `weightedChoice(weights)`: sum nonnegative integer weights exactly, draw below the positive total, and find the containing cumulative interval in the versioned candidate order.
- `shuffle(values)`: Fisher-Yates, descending from the last index to the first, using `below(i + 1)`.

For the checkerboard XOR families, use exact integer choices in the research sampler (including class-count weighting of the positive valuations and shared tail). Apply its grid normalization and independently sampled base phase if required.

For the even pre-power families, select a raw spatial equality partition uniformly over the distinct pooled partitions of the selected combiners. Follow the existing research's finite-precision IID level convention: assign distinct uniformly sampled numerators from the 2^53 grid to its classes. One reference algorithm visits canonical class IDs in increasing order, drawing 53-bit numerators and rejecting previously used ones. It is the discrete analogue of continuous IID values conditioned on no collisions. Canonical class IDs must depend on the spatial partition, not raw combiner labels or enumeration order. The sampler contract must specify their deterministic order or a provably equivalent implicit indexing.

Keep phase arithmetic exact on this grid where applicable, including any sampled base phase, before converting to a rendered channel value. The app's channel phase control is an adjustment to the resulting value, not another random draw.

For large domains, an explicit set of used numerators and the full class table may be too expensive. The reference algorithm is a distributional and reproducibility specification, not a claim of practical performance at every requested size. Research a compact exact indexing and level-assignment algorithm before freezing the sampler versions. A different draw algorithm or canonical class ordering requires its own version. In particular, replacing the distinct uniform levels with independent hashes of raw labels is not equivalent to this sampler.

### Reproducibility and implementation checks

Use pure draw functions of the component seed, versioned descriptor and explicit overrides. Cache by those inputs, never by slot identity. Each worker receives immutable inputs; cancellation, parallel execution, preview resolution, draw order and cache hits do not consume randomness belonging to another draw. A history entry or export must represent the committed settings even if an expensive evaluation is still pending.

Before freezing the version 1 contracts, establish shared Python and JavaScript fixtures for the binary path encoding, seed derivation, stream blocks, rejection sampling, large integer weights, and representative channel realizations. Test at least the following:

- Returning to the same draw descriptor recovers the same realization; changing only color or spatial placement does not change its mathematical mapping.
- Reordering slots, changing selection order, rendering in parallel, and evaluating inactive settings do not change seeded results.
- Copying a pattern to another component preserves its seed, versions, overrides, and actual mathematical mapping at the preserved base periods.
- A partial reroll changes only the selected independent components or mirrored groups; a mirrored group stays identical.
- Export/import, history restoration, undo/redo and supported migrations reproduce the expected state and rendered pixels.
- Small-domain samplers satisfy their specified symmetry and exact least periods; pooled draws use the intended class probabilities, including cross-combiner deduplication.

The sampler algorithms and representation variants for the largest domains and the small-domain extensions still need mathematical and computational validation. This proposal fixes the boundary between storage, deterministic randomness and sampling so that those algorithms can be developed and versioned independently.
