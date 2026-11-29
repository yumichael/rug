# Rug studio v2 internals

This is a proposed implementation design for the save format and random number generation in [Rug studio v2](v2-app.md). The app spec is the source of truth for user-visible behavior. This document proposes the data representations and algorithms used to implement it.

## Save format

### Principles

- Use UTF-8 JSON for workspace files. Store portable logical state, not rendered images, browser storage keys, or materialized tiles.
- Represent a draft as a complete rug snapshot rather than a patch relative to the saved rug.
- Use stable machine identifiers instead of UI labels. Use JSON numbers for bounded integers and finite control values, and strings for integers that may exceed JavaScript's exact integer range.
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

- `constructionVersion`: version of the construction, rounding and pattern placement rules.
- `initialSeed`: the 128-bit seed used to initialize component seeds, or null when unavailable.
- `construction`: all construction settings.
- `components`: an object keyed by the 14 stable granular component IDs.

The construction record contains `field` with a shape ID and base dimension in cells, `border` with an enabled flag and intended width ratio, and `innerGuard` and `outerGuard` with enabled flags, intended width ratios, construction IDs (`single`, `double`, `triple`), and triple-specific `widerBand` and `mirrorBands` fields. The outer guard also has `mirrorInnerGuard`.

Store intended ratios as reduced positive rational pairs of bounded integers (numerator and denominator). A versioned geometry resolver derives actual and hypothetical dimensions according to the [construction rules](v2-app.md#rug-construction), with fixed rounding and tie-breaking. Do not serialize the derived dimensions as independent settings.

Use the following component IDs. These are also the IDs used in RNG paths and local history metadata. The history's display prefixes remain those in the app spec.

- `field`, `border`
- `inner.single`, `inner.double.inner`, `inner.double.outer`, `inner.triple.inner`, `inner.triple.middle`, `inner.triple.outer`
- `outer.single`, `outer.double.inner`, `outer.double.outer`, `outer.triple.inner`, `outer.triple.middle`, `outer.triple.outer`

Store complete records even for mirrored members. Derive the mirrored groups from construction rather than storing a separate group graph. Treat synchronization as a record invariant, enforced by atomic updates. Component states are values rather than references to other slots.

### Component record

A component consists of `pattern` and `color`. Pattern state contains:

- `seed`: the component's current 128-bit seed.
- `rngVersion`: version of the deterministic seed expansion and stream primitive.
- `samplerVersions`: a map from each pattern family ID to its sampler version, covering inactive families as well.
- `family`: currently selected family ID.
- `families`: a map keyed by family ID, with `orientation`, `combiners`, and `prePowerGroups` fields as applicable.
- `tile`: a tagged union of absolute or relative sizing. Store `mode: "absolute"` with the two base periods in cells when locked; store `mode: "relative"` with the intended ratios of the two base periods to the natural component domain when unlocked.
- `stretchExponents`: two nonnegative integers, representing powers of two relative to the native stretch in each axis.
- `symmetryCenter`: intended center ID (`corner`, `tile-center`, `horizontal-edge-center`, `vertical-edge-center`).
- `placementVersion`: version of the sampling-to-display coordinate mapping, stretch and centering conventions.
- `overrides`: a map keyed by the mathematical draw descriptor defined below.

Use family IDs `checkerboard-xor-even`, `checkerboard-xor-odd`, `checkerboard-even-pre-powers`, and `odd-odd-even-pre-powers`. Use orientation IDs `horizontal`, `vertical`, and `diagonal`. Use combiner IDs `and`, `or`, `xor`, `add`, `absdiff`, `mul`, and `clmul`. Serialize a combiner set in lexicographic order, without duplicates. Store the checkerboard even pre-powers family's intended group set as `prePowerGroups`. Use string IDs `head:<d>` (where d is the signed relative depth in canonical decimal notation) and `tail`. For example, relative depth 3 is encoded as `head:3`. Serialize group sets in lexicographic order without duplicates, independently of the UI order.

The geometry resolver converts the tagged tile setting to a supported least-period pair and resolves the underlying mathematical domain and effective stretch. The placement resolver maps that domain to display coordinates using the selected orientation. Absolute periods and relative ratios are converted using the resolved reference dimensions when changing the sizing mode.

For the checkerboard even pre-powers family, the versioned sampler contract maps the underlying mathematical domain to the checkerboard-opposite reference side N and its available group IDs, including small-domain extensions. Resolve the effective selection and fallback indicator from `prePowerGroups` according to the [pattern style rules](v2-app.md#pattern-style); neither is an independently serialized setting.

The color record contains `renderVersion`, the active `space` ID (`rgb`, `hsv`, `hsl`, `oklch`), and a `spaces` map containing the complete settings for all four. Use named channel ranges rather than positional arrays for color-space-specific ranges. For example, RGB has red, green and blue ranges, gamma, saturation and color levels; HSV has saturation and value ranges and color levels; HSL uses lightness in place of value; OKLCH has chroma and lightness ranges and color levels. Represent each range as an object with `min` and `max`. The renderer's versioned control schema specifies the exact supported settings, allowed values and quantization.

### Mathematical draw descriptor and overrides

Separate the current pattern style from the identity of a seed-derived draw. Define a canonical draw descriptor as the following JSON array of fixed-position fields:

```json
[
  "checkerboard-even-pre-powers",
  1,
  64,
  ["add", "or", "xor"],
  ["head:-1", "head:3", "tail"]
]
```

The fields in order are family ID, sampler version, underlying mathematical domain (here the checkerboard-opposite reference side), sorted combiner set, and sorted effective pre-power group set. Use an empty combiner array for XOR families and an empty pre-power group array for all families other than checkerboard even pre-powers. Resolve the mathematical domain from the tile size before stretch. Its encoding is defined by the family and sampler version; for the checkerboard even pre-powers example it is the integer reference side. For checkerboard even pre-powers, use the effective groups after domain resolution and any fallback, not the intended groups. Descriptors with identical effective inputs have identical keys. Do not construct a draw descriptor for an invalid style. The sampler contract defines how this domain determines the operand modulus and any other mathematical domain parameters. Any additional user-adjustable input to a future sampler must be included in its versioned descriptor.

Use the compact JSON serialization of this array as the override key. The descriptor uses only ASCII IDs and bounded integers, with no objects or floating-point numbers, so its encoding is unambiguous. Compare descriptors, not UI labels or the order in which the user reached a setting.

Use a fixed family-specific reference coordinate system for sampling, equality-class indexing, and anchoring. The placement contract maps the resulting mathematical realization to each supported orientation. The sampler and placement contracts must define the domain-to-period conversion for each orientation and any small-domain extensions. Orientation and placement coordinates are not draw descriptor fields.

An override record may contain `channelPhases` (three entries indexed by sampled channel, each a value in [0, 1) or null), `channelAssignment` (a permutation of 0, 1, 2, listed in color-channel order), and `channels` (three entries containing explicit mathematical mappings or null). A missing phase entry (null or an absent `channelPhases` field) uses the independently sampled seed-derived phase for that channel. An explicit phase entry replaces that value. Missing assignment is decoded as the identity permutation. Missing explicit mappings are evaluated from the seed. Scope the override map to the component seed and RNG version, and discard it when that scope changes. Resolve an override by descriptor key; apply phase values by sampled-channel index before applying the assignment permutation.

Ordinary seed-derived realizations do not need to be serialized. The seed, versions and descriptor are enough to recover them. A generated realization may be cached as an implementation detail. Saving, copying or recording history must capture any explicit mappings and overrides needed to reconstruct the exact pattern, not a cache handle.

### Explicit mathematical realizations

Define a versioned tagged union of channel mapping representations. The initial representations should cover the research samplers and compatible legacy patterns:

- `constant`: one normalized channel value.
- `xor-polynomial`: canonical input modulus, post-modulus, sparse polynomial terms (exponent and coefficient), and exact normalization convention. Use a finite representative of the sampled class.
- `pre-power-lookup`: shared pre-power and twist polynomial, operand modulus, combiner ID, and a mapping from reachable raw combiner outputs to normalized values.
- `partition-levels`: a versioned compact equality partition evaluator and levels indexed by its canonical class IDs. The evaluator may be a pre-map and combiner, an unordered-pair indexing formula, or another mathematically equivalent representation.

Every representation has its own `representationVersion`, underlying mathematical domain, and enough parameters to evaluate the unphased channel mapping in the family's reference coordinates without consulting the seed. The effective channel phase is applied separately, including for explicit mappings. Represent exact normalized values as numerator and denominator strings, or as a common modulus string and an ordered array of numerator strings. Use an exact modular arithmetic evaluator before converting to floating point for rendering. Explicit level arrays can be large; use an implicit evaluator whenever the underlying mathematics permits it.

For the XOR families, the anchored modular tables in the [positive-valuation union research](../research/theory/2026-11-14-2-xor-positive-valuation-union/report.md) provide a useful canonical comparison representation. For equality samplers, the raw partitions and class levels in the [odd-odd research](../research/theory/2026-11-21-odd-odd-samplers/report.md) are the corresponding representation. A canonical draw descriptor identifies which style the override belongs to; the explicit mapping itself need not be in that sampler's support. Validate its domain and spatial compatibility independently of sampler membership.

A translated legacy mapping can be encoded in the matching descriptor's `channels` override. Include explicit phase overrides for the translated channels (zero if the explicit mapping already includes its phase).

### Loading, equality and versioning

Decode and migrate supported schemas into a temporary in-memory workspace before committing the import. Apply the [missing-setting recovery rules](v2-app.md#state-format). Distinguish missing fields from explicit empty arrays and recognized but currently unavailable group IDs. A recovered component seed derived from `initialSeed` need not match a lost independently rerolled seed. Separate structural validation of a record from eligibility to sample its current pattern style.

Define structural equality over normalized complete rug records: normalize record ordering, combiner and pre-power group sets, rational ratios, number encodings, and override keys. Use this equality for saved-rug comparisons and to represent a working snapshot identical to its saved record as a null draft.

Implement [workspace imports](v2-app.md#workspace-state-export) using the built-in registry and normalized rug equality. Assign fresh user slot IDs to admitted slots when importing rugs. For workspace replacement, preserve unique user slot IDs and maintain a mapping of incoming IDs to resulting IDs, including slots converted from retired built-ins or deduplicated against existing slots. Resolve `selectedSlotId` through this mapping. Slot ID remapping never changes component seeds or overrides.

Schema migrations may rewrite encodings but must retain the RNG, sampler, representation and rendering versions necessary for existing rugs. Preserve old versioned evaluators or migrate to equivalent explicit mathematical mappings. A newly generated component can adopt the current RNG and sampler versions; existing seed-derived draws keep their versions through ordinary editing, copying and restoration. Version numerical conversion and RGB quantization as part of the rendering contract.

### IndexedDB state

Use the same logical rug and slot records for autosave. Keep UI preferences, generation histories and the edit history in separate local stores. Version the database layout independently from the portable file schema.

Generation actions have a stable local action ID, sequence number, optional whole-rug ID and snapshot, and an array of pattern entries. Each entry stores its prefix and counter, represented granular component IDs, complete component snapshot, and resolved draw descriptor, base periods and stretch at generation time. Store enough source geometry to restore relative settings and produce historical previews. Store per-prefix counters and the whole-rug counter in metadata independent of history entries.

Edit history records before and after working snapshots and relevant UI state for rug edits, and slot-list changes for workspace edits. Do not keep references to mutable objects. Internally deduplicate immutable snapshots or mappings if useful, while ensuring that any surviving history entry retains all its dependencies. Commit a completed editing action and its associated workspace and history changes atomically. The portable file is a self-contained export, independent of the database's deduplication strategy.

## Deterministic RNG

### Seed hierarchy

Use `crypto.getRandomValues` to choose a fresh 16-byte master seed for each initialization and generation action. All deterministic derivation after that uses the versioned app RNG. Slot UUIDs, history counters and database keys are not pattern seeds.

For initialization, apply the component seed derivation to each granular ID. For a generation transaction, apply it to each independently editable selected component's ID or mirrored group's source ID, then commit the resulting component states atomically.

The initialization seed is optional recovery metadata; no action counter, generation history, current master seed, or sequence of previous draws is needed to reproduce a rug.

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
- `"phase"`: sample the initial circular value phase using `uniform53()` for every channel in all four pattern families, independently of mapping and levels.

Each sampler version defines any further subpaths, their encodings, and their consumption rules. Unneeded streams are left unused.

For example, the mapping stream of sampled channel 1 in the earlier descriptor has the path:

```json
[
  "draw",
  "[\"checkerboard-even-pre-powers\",1,64,[\"add\",\"or\",\"xor\"],[\"head:-1\",\"head:3\",\"tail\"]]",
  "1",
  "mapping"
]
```

The draw path intentionally excludes the rug slot ID, granular component ID, history ID, color space, channel assignment, channel phase, orientation, stretch, symmetry center, tile lock flag, and intended ratios. The component ID participates only when deriving a new component seed. The seed-derived mapping, levels, and phase depend only on the component seed, RNG version, descriptor, and stream path; overrides are applied to their outputs.

### Random primitives and distributions

Define the following shared primitives over a path stream:

- `bits(k)`: read the next ceiling of k divided by 8 bytes, interpret them as an unsigned big-endian integer, and mask off bits above k. For k = 0 return zero without consuming bytes.
- `below(n)`: for positive integer n, use `bits(bitLength(n - 1))` and reject values greater than or equal to n. This works for arbitrary-precision sampler counts without modulo bias.
- `uniform53()`: return `bits(53)` divided by 2^53, uniformly distributed over the corresponding dyadic grid.
- `weightedChoice(weights)`: sum nonnegative integer weights exactly, draw below the positive total, and find the containing cumulative interval in the versioned candidate order.
- `shuffle(values)`: Fisher-Yates, descending from the last index to the first, using `below(i + 1)`.

Implement the sampler targets specified in [Pattern style](v2-app.md#pattern-style) using exact integer choices and the versioned research coordinates. For XOR, evaluate the anchored numerical shift-class representative.

For equality samplers, use the canonical tail partition as the tail witness for checkerboard draws, and use a canonical spatial partition representation for deduplication across the requested scope. A reference level-assignment algorithm visits canonical class IDs in increasing order, drawing 53-bit numerators and rejecting previously used ones. Canonical class IDs must depend on the spatial partition, not raw combiner labels or enumeration order. The sampler contract must specify their deterministic order or a provably equivalent implicit indexing.

Anchor the sampled equality-class levels by subtracting the level at the sampler's reference cell modulo the grid modulus, following the research convention. Add the resolved phase modulo one, keeping arithmetic exact where applicable before converting to a rendered channel value.

For large domains, an explicit set of used numerators and the full class table may be too expensive. The reference algorithm is a distributional and reproducibility specification, not a claim of practical performance at every requested size. Research a compact exact indexing and level-assignment algorithm before freezing the sampler versions. A different draw algorithm or canonical class ordering requires its own version. In particular, replacing the distinct uniform levels with independent hashes of raw labels is not equivalent to this sampler.

### Reproducibility and implementation checks

Use pure draw functions of the component seed, versioned descriptor and explicit overrides. Cache by those inputs, never by slot identity. Each worker receives immutable inputs; cancellation, parallel execution, preview resolution, draw order and cache hits do not consume randomness belonging to another draw. A history entry or export must represent the committed settings even if an expensive evaluation is still pending.

Before freezing the version 1 contracts, establish shared Python and JavaScript fixtures for the binary path encoding, seed derivation, stream blocks, rejection sampling, large integer weights, and representative channel realizations. Test the following implementation invariants in addition to the behavioral requirements in the app spec:

- Equivalent effective inputs have byte-identical canonical descriptor encodings and override keys, including across all orientations at the same mathematical domain.
- Independent stream outputs are invariant under evaluation order, parallel execution, and the presence of overrides.
- Encoding, decoding, and supported migrations preserve normalized record equality and rendered pixels.
- Versioned sampler fixtures verify the requested class probabilities, equality signatures, least periods, and symmetry, including small-domain extensions.

The sampler algorithms and representation variants for the largest domains and the small-domain extensions still need mathematical and computational validation. This proposal fixes the boundary between storage, deterministic randomness and sampling so that those algorithms can be developed and versioned independently.
