# Rug studio v2

## Writing convention

**Bolded terms** are domain-specific terminology. "Quoted terms" are exact UI element names that show up for the user to see.

## Initial prompt

I want a completely revamped version of the rug app now, with incompatible saved settings compared to the original app, now under `legacy/`. I will spec out what the app should do differently by walking you through a user's experience as they use the app. Where this document delegates to the legacy app, more specific requirements in this document or [Rug studio v2 internals](v2-app-internals.md) take precedence. Let's focus on the app being used on a web browser with a fair amount of screen space, e.g. maximized window on a computer, for now.

One thing I want to emphasize throughout the app is that the user should be able to freely experiment with settings and get back to patterns they liked without worrying too much about saving in between. I'll leave some of the finer details of the UI and behavior up to the implementer.

### Saved rugs

First, they will be able to choose a rug out of two lists, one for built-in rugs (which cannot be deleted), and one for user-saved rugs. Even before the first-time user chooses a rug, the default first built-in rug will be chosen.

Each entry in either list is called a **rug slot**. There is a **saved rug** associated with each slot, and a **rug draft** on top of it if the user has made unsaved changes. The **current rug** is the working rug in the currently selected slot. All the rug slots, including their drafts, will together be called the **rug workspace**.

The rug previews will have a togglable (naturally small because they exist in a preview list) viewing area to display the rugs in, with an option to zoom in to the rug. They show the drafts if there are any. The list highlights the currently selected slot with a box outline, and notes which slots have unsaved changes. Switching between rug slots preserves the unsaved changes made on top of each saved rug.

The built-in rugs are always shown in the order provided by the app. The user can reorder the rug slots in the user-saved list using drag handles that work with both mouse and touch. There are also up and down buttons in a fixed toolbar outside the scrollable list for moving the selected user-saved rug up or down one position at a time. Keep these buttons stationary relative to the viewport as the rug moves so that the user can repeatedly click or tap in the same place, and scroll the list as needed to keep the selected rug visible. Let the user press and hold either of these buttons to move the rug repeatedly. Reordering doesn't change which slot is selected.

User-saved rugs can also be renamed and deleted. Names need not be unique; identify slots by their stable identifiers.

Provide a "Select rugs" action in the user-saved list to enter a temporary multi-selection mode with checkboxes and a "Select all" checkbox. Keep this selection independent of the current rug slot. Show the selected count and a "Delete selected" action to delete all selected user-saved slots as one undoable editing action. Neither individual nor multiple deletions require confirmation. If the current slot is deleted, select the nearest surviving user-saved slot, preferring the next slot in list order at equal distance, or the first built-in if none remain. Let the user exit selection mode without deleting anything.

There is a "Save rug" button and a "Save as new rug" button to save the current rug and style settings; overall UI options of the app are not saved as part of a rug. "Save rug" is disabled when the currently selected slot is one of the built-in ones. "Save as new rug" opens a prompt with an editable, fully selected suggested name based on the current slot's name, using the first available suffix starting with " (2)". Accept the entered name without automatically changing it, including duplicate names. Append the new slot to the user-saved list and select it, leaving the old slot and its draft as they were. There is also a "Revert changes" action to discard the draft of a slot and go back to its saved rug.

### Customization

Now for the rug customization workbench. There is a "Rug construction" section, then one shared workbench with collapsible sections for customizing the selected components of the rug.

#### Rug construction

Rug construction has the following options:

1. "Field shape". Offer the portrait aspect ratios 1:1, 1:1.25, 1:1.5, 1:1.75, 1:2, 1:2.5, 1:3, and 1:4 (width:height), defaulting to 1:2.
2. "Field dimensions". Use a power-of-two shorter side of at least 8 cells (defaulting to 256) and the selected field shape to determine the longer side. Neither side may exceed 4096 cells. Limit the dimension options accordingly and clamp the shorter side to the largest supported value when a shape change would otherwise exceed the limit. Show dimensions in cells, not pixels. Cell size is fixed at 2× and is not shown to the user.
3. "Main border": a checkbox enabling the main border in the rug and showing its options, including the guard checkboxes, in the UI. Unchecking "Main border" also unchecks "Inner guard", "Outer guard", and "Mirror inner guard" as part of that editing action.
4. "Main border size". Use power-of-two widths from one cell up to half the field's shorter side, restricted to widths dividing both field dimensions. Store the intended width as a ratio of the field's shorter side (defaulting to 1/8).
5. "Inner guard": a checkbox enabling the inner guard in the rug and showing its options in the UI. Hidden when "Main border" is unchecked. Unchecking "Inner guard" also unchecks "Mirror inner guard" as part of that editing action.
6. "Inner guard size". Select a power-of-two total guard width up to half the field's shorter side, subject to the construction and frame fillability rules below. Store the intended width as a ratio of the main border width (defaulting to 1/2).
7. "Inner guard construction": "Single", "Double", or "Triple".
   - A **guard** consists of one or more **guard bands**. From the field going outwards there is the inner guard, the main border, then the outer guard (whichever of those are enabled).
   - Guard constructions explained:
     - "Single" is just one guard band, like the guard for the legacy app.
     - "Double" is two guard bands of the same size, both 1/2 of the total guard size, called the inner band and the outer band.
     - "Triple" is three guard bands, one being 1/2 of the total guard size and the other two being 1/4 each. In order from inside to outside, they are called the inner band, the middle band, and the outer band.
   - For "Triple" there is a "Wider band" option with the options "Inner", "Middle", and "Outer", defaulting to "Middle".
   - There is also a "Mirror inner guard bands" option for "Triple". When "Wider band" is "Middle", the inner and outer bands have equal widths and this option makes the outer band take on the pattern and color styles (including the actual pattern) of the inner band. When "Wider band" is "Inner" or "Outer", show this option disabled and unchecked. If the user changes "Wider band" to "Inner" or "Outer", turn off band mirroring as part of that editing action. Band mirroring continues synchronizing the triple inner and outer bands even when the guard construction is switched to "Single" or "Double".
8. "Outer guard": a checkbox enabling the outer guard in the rug and showing its options in the UI. Hidden when "Main border" is unchecked. Unchecking "Outer guard" also unchecks "Mirror inner guard" as part of that editing action.
9. "Mirror inner guard". This is under the outer guard settings and mirrors the entire inner guard to the outside of the main border, including its size, construction, patterns and color styles. The inner and outer bands (and which one is wider) are flipped when mirrored. Hidden if either "Inner guard" or "Outer guard" is unchecked.
10. "Outer guard size": a dimension selector for total outer guard width up to half the field's shorter side, storing the intended width as a ratio of the main border width (defaulting to 1/2). When "Mirror inner guard" is checked, show it disabled and kept updated with the mirrored width.
11. "Outer guard construction": has the exact same options as "Inner guard construction", including its own "Wider band" and "Mirror outer guard bands" options, with the same restriction that band mirroring requires the middle band to be wider and continues synchronizing the triple bands across construction switches. When "Mirror inner guard" is checked, show these controls disabled and kept updated with the mirrored construction settings (with "Wider band" flipped between "Inner" and "Outer").

Guards require the main border to be enabled. Require every enabled main border and individual guard band to have overall frame width and height divisible by its band width, independently of the pattern tile size and stretch. Total guard widths are powers of two up to half the field's shorter side, with minimum widths of one, two, and four cells for Single, Double, and Triple, respectively.

Resolve construction dimensions in this order: field, main border, inner guard, outer guard. Keep the main border's width constraints independent of the guards. Restrict the inner guard width so that its bands and the main border are fillable; restrict the outer guard width so that its bands are fillable. For mirrored guards, use a common width satisfying both guards' constraints alongside the main border.

For each ratio-based construction size, calculate the intended width using the resolved reference dimension, then clamp it to the supported power-of-two range. Remember the intended ratio when clamping automatically, and update it from the actual width only when the user explicitly edits that size. Mark a clamped main border or guard size in its control, showing both the actual size and the intended size in cells. Remove the indication when the intended size becomes available again.

Every rug has settings for all components, including the separate band configurations for each guard construction. Retain these settings when a component is disabled or its guard construction changes, so that they are available when the user switches back. The user can copy from an existing band explicitly using the copying UI. For an inactive component, calculate its dimensions by running the same construction resolution with that component (and the main border, when resolving an inactive guard) and its corresponding guard construction enabled, using the current field dimensions and retained construction settings. Use these hypothetical dimensions for geometry-dependent settings, previews, generation, copying and restoration, subject to the same width cap and frame fillability rules as for visible components.

Enabling mirroring copies the source's settings to the corresponding mirrored components, overwriting their settings. Keep the entire component configurations synchronized while mirroring is enabled, including the pattern styles, seeds, realizations, remembered overrides and color styles. For "Mirror inner guard", also synchronize the guard size and construction settings, reversing the band order and wider band position as appropriate. Apply this to the corresponding band configurations for all guard constructions, including inactive ones, and synchronize the band mirroring option as well. Use the same actual pattern, tile size and stretch for every member of the group. Treat changes to a mirrored group, including copying, generation and restoration, as changes to the whole group. Disabling mirroring leaves each component with its current synchronized settings so the user can edit them independently again. Enabling or disabling mirroring is an undoable editing action, including all the resulting changes to the configurations.

#### Component selection

I want to be able to customize one component or any combination of components through the same workbench. Each component has its own stored pattern style, pattern seeds, and color style, with the configurations of mirrored components kept synchronized. There is a dropdown to select the components to work on, using a collapsible tree of checkboxes. This selector stays visible at the bottom of the app alongside the generation button and the generation histories. Initially select all active components.

Here's the full hierarchy of the selection tree:

- "All components"
  - "Field"
  - "Border and guards"
    - "Main border"
    - "Guards"
      - "Inner guard"
        - "Inner single guard"
        - "Inner double guard bands"
          - "Inner double guard - inner band"
          - "Inner double guard - outer band"
        - "Inner triple guard bands"
          - "Inner triple guard - inner band"
          - "Inner triple guard - middle band"
          - "Inner triple guard - outer band"
      - "Outer guard"
        - "Outer single guard"
        - "Outer double guard bands"
          - "Outer double guard - inner band"
          - "Outer double guard - outer band"
        - "Outer triple guard bands"
          - "Outer triple guard - inner band"
          - "Outer triple guard - middle band"
          - "Outer triple guard - outer band"

By default, only show the active components, with an "Include inactive components" checkbox to also show components that aren't currently part of the rug. Make it clear which are inactive. The parent checkboxes select or deselect all their selectable descendants and have an indeterminate state when only some are selected. Let the user also select a component by clicking on it in the rug view.

When some components mirror others, combine the mirrored components into a single selectable entry representing their synchronized configurations, and adapt the hierarchy and labels accordingly. E.g. if the outer guard mirrors a single inner guard, show "Inner and outer single guard". If the outer guard mirrors a triple inner guard and its inner and outer bands are also mirrored, combine the four bands sharing a configuration into one entry, with the two middle bands in another. Make it clear which components each combined entry represents. Treat the selection as a set of independently editable components and mirrored groups, so an adjustment is calculated once for each group and applied to all its members.

The selector should summarize the current selection using the group name where possible, otherwise the selected component name or number of components. Show the number of selected components alongside the selector, e.g. "4 components selected". Use granular component counts throughout the UI, including selection counts, applicability counts, generation button counts and popover counts. Count each member of a mirrored group separately. E.g. selecting a mirrored pair counts as two selected components. Let the user hover over or press the count to see a popover listing the selected components. The selection is app UI state, not a rug setting. Changing the selection doesn't edit the rug. When the rug construction or selected rug slot changes, preserve the selected component identities wherever they remain selectable. If all active components were selected, keep all active components selected, including newly visible components. Preserve any explicitly selected inactive components that remain selectable. When components become mirrored, select the resulting combined entry if any of its members were previously selected. When a mirrored group becomes unmirrored, keep all its selectable members selected if the group was selected.

In the component count popovers, use the same grouping hierarchy as the component selector, including the combined entries for mirrored components. Whenever all members of a group are included in the list, show the group name in place of its members, using the highest fully included groups where possible. Don't collapse a partially included group into a single entry. Use the full hierarchy including inactive components to determine whether a group is fully included. After each grouped entry show the number of granular components it represents in parentheses, counting each constituent band of a mirrored group separately. E.g. "Inner triple guard bands (3)". Indicate for each individual or grouped entry whether it is currently visible in the rug. A group is "Visible" if all its members are visible and "Not visible" if none are visible. If a group contains both visible and inactive components, indicate both granular counts, e.g. "1 visible, 5 not visible" for "Inner guard (6)" when Single is active.

#### Component settings

The shared workbench has a "Pattern style" section, a "Color style" section and a "Copy from…" button. Any change to a setting applies to the selected components, keeping their individual seeds and all unrelated settings. If nothing is selected, disable the component editing actions and the generation button.

When showing a setting, show the common value if it is the same across all applicable selected components, and otherwise show "Mixed" in italics where a textual value is shown. Use an indeterminate state for mixed checkboxes (including each combiner and pre-power group checkbox), and make the mixed state apparent for sliders, numbers and range endpoints. Choosing a value sets it for the applicable selected components. Increment and decrement controls adjust each component relative to its own current value, rather than making different values equal.

Compare and edit the logical setting rather than its derived values.

Separate settings that don't belong to a component's current mode (pattern family, color space, gamut-mapping mode, or enabled construction feature) from settings that belong to that mode but are temporarily constrained to be inapplicable (such as combiners under Tail-only, pre-power groups or symmetry center on constant tiles, "Share base pattern" in unique-base cases, or "Anchor mix" when lightness pull is zero). Hide a setting if no selected component is in its mode. If at least one selected component is in its mode, show the setting: enable it whenever it is applicable to at least one selected component, and show it disabled with an informative state or note when it is inapplicable to all of them. Compare values only among the applicable selected components, and apply changes only to them, leaving inapplicable components' retained settings untouched. Settings that remain enabled even when visually silent on constant tiles (such as orientation, stretch, and channel negation) are applicable and participate normally in comparisons, edits, and counts. Treat the combiner selections as separate family-specific settings, each applicable only to components using its respective family. For a setting shared between components whose available options differ, such as symmetry center, show the union of available options and apply an option only to the components that support it. For settings and individual options that apply to only a subset of the selection, show the applicable count, e.g. "2 of 4 components". Let the user hover over or press the count to see a popover listing the applicable components, using the same grouping and visibility indications as for the selected component count. Omit the applicability count when the setting or option applies to the entire selection.

Treat each simultaneous adjustment as one editing action. The pattern realization is drawn or retrieved separately for each affected component as dictated by its own pattern seeds and settings.

##### Pattern style

The user sets the **pattern style**, every changed setting of which immediately reflects in the shown rug pattern. Behind each component's pattern style are four independent 128-bit **pattern seeds**, consisting of three **channel seeds** (one for each sampled channel) and a **shared base seed** for the "Share base pattern" setting. These seeds remain unchanged across pattern style changes and allow the user to switch style families while maintaining a fixed pattern view for each different style family. The generation action always replaces all four seeds together. The seeds are not exposed in the UI.

I'll call the actual mathematical channel mappings, whether drawn from the pattern seeds or supplied explicitly in a save file, the **pattern realization**. A **realization override** is a set of remembered advanced pattern settings or explicit mathematical mappings for a particular draw. Some of the pattern style settings determine which realization is drawn from the seeds, while others determine how that pattern is used spatially. When the former settings change and then change back, the same realization should be drawn again. Sample an independent uniform initial circular value phase in [0, 1) for each channel in every pattern family, independently of its mathematical mapping.

The **Native orientation** is the family's reference pattern layout before intrinsic doubling. Throughout this section, the **reference side length** $N$ is the side length in cells of the axis-aligned bounding square of a Native tile before stretch at ordinary domain sizes. A Native square tile contains $N^2$ cells and a Native diamond tile contains $N^2/2$ cells. Retain the nominal $N$ for the small-domain exceptions where the actual bounds or shape differ. Use the Native layout to define the reference side length even for the odd-power XOR family, whose Native orientation is unavailable in the UI.

Let's walk through the option selections.

1. "Pattern family".
   - Options are:
     - "Opposite-parity XOR (odd powers)". Sample uniformly from the numerical shift classes of no-pre-operation XOR followed by an integer polynomial whose nonconstant exponents are all odd and whose nonconstant coefficient sum is odd. Use the [closed coordinate sampler for odd-power sums](../research/theory/2026-11-02-xor-polynomial-period/2026-11-02-xor-polynomial-period.md#6-a-closed-coordinate-formula-for-odd-power-sums).
     - "Opposite-parity XOR (even powers)". Same construction with all nonconstant exponents of the same positive 2-valuation. Use the [uniform union sampler over all positive exponent 2-valuations](../research/theory/2026-11-14-2-xor-positive-valuation-union/report.md#4-the-uniform-union-sampler), implemented in [union_sampler.py](https://github.com/yumichael/rug/blob/04eb0ca85a0f8e9f2e2cfd48711cdf0be0be65c3/research/theory/2026-11-14-2-xor-positive-valuation-union/union_sampler.py#L103-L126), weighting the valuation rows by their distinct numerical shift-class counts with the shared tail counted once. At $N=2$, use the single canonical nonconstant anchored mapping directly ($0$ on input 1 and $1/2$ on input 3, matching $H(z)=(z^2-1)\bmod 16$ normalized by 16). In both XOR families use an anchored mapping and sample the independent circular phase afterward.
     - "Opposite-parity even pre-powers". Use the fast uniform pre-function sampler in [sampler_comparison.py](https://github.com/yumichael/rug/blob/04eb0ca85a0f8e9f2e2cfd48711cdf0be0be65c3/research/interactive/ruglab/sampler_comparison.py#L787-L812), on the head and tail families of [checkerboard-opposite even pre-powers](../research/theory/2026-11-12-2-checkerboard-head-tail/theory.md). Choose uniformly among the applicable checked pre-power groups, using the effective fallback group if needed. Within a selected head group, choose one of its available pre-powers and an applicable checked combiner independently and uniformly, then sample the pre-function uniformly conditional on that pre-power using the finite-twist construction. Tail uses its canonical raw equality partition, shared by all its combiners.
     - "Symmetric 0-centered polynomial (square)". For each base draw, sample uniformly from the symmetric integer-coefficient modular operand functions centered at 0 of exact period $N$ at the family minimum pre-modulus. Use the sampled operand function on both coordinate axes. Choose a checked combiner independently and uniformly. Use the fast uniform operand-function sampler in [symmetric_pre.py](https://github.com/yumichael/rug/blob/04eb0ca85a0f8e9f2e2cfd48711cdf0be0be65c3/research/interactive/ruglab/symmetric_pre.py#L608-L672), the [family minimum and modular coordinates](../research/theory/2026-12-02-symmetric-pre-polynomials/report.md#axis-periods-and-the-minimum-pre-modulus), and the [tile shape criteria](../research/theory/2026-12-05-tile-shape-classification/report.md). The family minimum pre-modulus is $2N$ for $N\ge4$ and 2 for $N=2$.
     - "Symmetric -1/2-centered polynomial (square)". Same uniform symmetric integer-coefficient operand-function construction with center $-1/2$, family minimum pre-modulus $N$ for $N\ge4$, and the symmetric square combiners other than XOR.
     - "Symmetric -1/2-centered polynomial (diamond)". Use the same half-centered polynomial construction with XOR alone. At family minimum precision it gives diamonds for the nondegenerate domains.
   - For the three symmetric families use zero extra pre-bits. The square and diamond family names describe the Native tile shapes implied by the centers and combiners at ordinary domain sizes. Use the actual shape for the small-domain exceptions below.
   - The four families based on pre-functions or operand functions group cells with equal exact combiner outputs into a **raw equality partition**. Map each exact raw combiner output to a uniform 32-bit level in [0, 1) using a versioned deterministic hash keyed from that channel's seed (allowing rare hash collisions, since distinct hashed levels that land sufficiently close in [0, 1) already quantize to identical 8-bit colors).
   - Regenerates the pattern from the pattern seeds or loads the remembered advanced-customized realization if switched.
   - Include a short explanation of the visual characteristics of each family and a representative example preview of each.
   - Remember the family-specific settings (including orientation, combiners, pre-power groups, and "Share base pattern") when switching to a different family and back.
2. "Combiners". There is a separate combiner selection setting for "Opposite-parity even pre-powers" and for each of the two symmetric square families. If several apply within the component selection, show separate controls labelled "Combiners (opposite parity)", "Combiners (0-centered)", and "Combiners (-1/2-centered square)" as applicable. If only one applies, label its control "Combiners". For opposite-parity even pre-powers, combiner selection applies only when the effective pre-power group selection includes a head group. When only Tail is effective, or in the constant small-domain cases described under "Tile size", retain the stored combiner selection and make it inapplicable for mixed-state comparisons, edits, and validation; when inapplicable to all selected components in that family, show the control disabled with an informative note (such as "No effect for Tail" or "Constant at this tile size").
   - Options are "OR", "XOR", "ADD", and "ABSDIFF" for opposite-parity even pre-powers; "AND/OR", "XOR", "ADD", "ABSDIFF", "MUL", and "CLMUL" for the 0-centered square family; and "AND/OR", "ADD", "ABSDIFF", "MUL", and "CLMUL" for the half-centered square family. In the two symmetric square families, "AND/OR" merges AND and OR into one option because operand complementation modulo the pre-modulus gives them identical equality-partition distributions.
   - Use multi-select lists with a "Select all" checkbox. If all supported combiners are selected for every applicable component, pressing it deselects all. Otherwise pressing it selects all supported combiners for every applicable component. Each list, including its individual combiner checkboxes and "Select all", applies only to the selected components for which that setting is applicable. An empty combiner selection is invalid only where combiner selection applies.
   - Regenerates the pattern from the pattern seeds or loads the remembered advanced-customized realization if the effective combiner selection is changed.
3. "Pre-power groups". Only shows up for "Opposite-parity even pre-powers".
   - Use the domain-dependent power groups from the [checkerboard sampler research](../research/theory/2026-11-15-sampler-comparison/report.md#scope-and-groups). At reference side length $N$, the head consists of positive even pre-powers $q<\log_2 N+\nu_2(q)$, grouped by relative depth $d=q-\nu_2(q)-2$. Test the inequality for each pre-power. The remaining even pre-powers form the erased-branch tail. List head groups in increasing relative depth, labelled by their pre-powers (e.g. "Pre 2", "Pre 4", "Pre 6 & 8"), then "Tail". At $N=64$ these are the four available groups. Determine availability from the selected tile size, independently of orientation and stretch.
   - Use a multi-select checkbox list with a "Select all" checkbox, following the combiner selection behavior. Show the union of groups available to the applicable selected components, using the usual mixed states and applicability counts for individual groups. "Select all" operates on all currently available groups for each applicable component. An explicitly empty selection isn't a valid pattern style where this control applies. For the constant small-domain cases, retain the group selection and make this control inapplicable; when inapplicable to all selected components in this family, show the control disabled with an informative note (such as "Constant at this tile size").
   - Identify each head group by its relative depth and the tail by its own stable identity. Remember each component's intended group selection when its sampling domain changes. Use the selected groups that are currently available. If a nonempty intended selection has no available groups, temporarily use the first applicable group and indicate the fallback. Restore the intended selection as its groups become available again. An explicit edit to the group selection starts from the currently effective selection and stores the edited set as the new intended selection.
   - Regenerates the pattern from the pattern seeds or loads the remembered advanced-customized realization if the effective multi-selection is changed.
4. "Share base pattern". A checkbox, initially unchecked for every family. When unchecked, sample each channel's mathematical mapping independently from its own channel seed.
   - When checked for either no-pre-operation XOR family, sample one polynomial using the shared base seed. Use the same polynomial for all three channels, multiplying the whole polynomial by an independently and uniformly drawn odd multiplier for each channel at the chosen post-modulus. Draw each multiplier and phase from that channel's own seed.
   - When checked for an equality-sampler family, use the shared base seed to sample a single pre-function or operand function and its combiner. All three channels evaluate the same raw combiner output and independently hash it to levels and sample phases from their respective channel seeds.
   - Remember the setting for each family. Keep the shared base seed and all three channel seeds when toggling this setting, so switching back recovers the previous realization. The setting is independent of the channel assignment and orientation.
   - "Share base pattern" is inapplicable in the exact cases where the base pattern (up to odd multipliers for the XOR families, or spatial raw equality partition for the equality-sampler families) is uniquely determined:
     - "Opposite-parity XOR (odd powers)": $N\le 4$.
     - "Opposite-parity XOR (even powers)": $N\le 16$.
     - "Opposite-parity even pre-powers": $N\le 4$; Tail-only at any $N$; at $N=8$, Pre 2 only with OR unchecked (effective combiners in $\lbrace\text{XOR},\text{ADD},\text{ABSDIFF}\rbrace$) or Pre 4 only with a single combiner checked; and XOR-only with a single group at $N=16$ (Pre 2), $N=64$ (Pre 6 & 8), $N=1024$ (Pre 10), or $N=2048$ (Pre 12).
     - "Symmetric 0-centered polynomial (square)": $N=1$; and at $N=2$, effective combiners in $\lbrace\text{XOR},\text{ABSDIFF}\rbrace$ or equal to $\lbrace\text{ADD}\rbrace$.
     - "Symmetric -1/2-centered polynomial (square)": $N\le 2$; and at $N=4$, effective combiners equal to $\lbrace\text{ADD}\rbrace$ or $\lbrace\text{ABSDIFF}\rbrace$.
     - "Symmetric -1/2-centered polynomial (diamond)": $N\le 8$.
   - In these unique-base cases, retain the stored checkbox value and omit it from the draw descriptor; when inapplicable to all selected components, show the checkbox disabled and checked.
5. "Pattern orientation". Remembered separately for each pattern family. Defaults to "Native" for families whose typical Native tile shape is square (the two symmetric square families) and to "Horizontally doubled" for families whose typical Native tile shape is diamond (the two XOR families, opposite-parity even pre-powers, and the symmetric diamond family). See the research [coordinate maps](../research/theory/2026-11-03-combiners-and-order-classes/2026-11-04-combiners-and-order-classes.md#41-exact-sample-maps) and [sampling.py](https://github.com/yumichael/rug/blob/04eb0ca85a0f8e9f2e2cfd48711cdf0be0be65c3/research/interactive/ruglab/sampling.py). All orientations use the same pattern realization at the same tile size. Keep this control enabled on constant tiles. The options are:
   - "Horizontally doubled".
     - For the no-pre-operation XOR families, use checkerboard-opposite sampling.
     - For opposite-parity even pre-powers, use doubled-checkerboard-opposite sampling.
     - For the symmetric polynomial families, use doubled-full sampling.
     - Orient the coordinate mapping so that its intrinsic doubling is horizontal in the default portrait view.
   - "Vertically doubled". Same resampling, with the intrinsic doubling vertical in the default portrait view.
   - "Native". Available for the even-power XOR family, opposite-parity even pre-powers, and all three symmetric families.
     - For "Opposite-parity XOR (even powers)", use even-odd or odd-even Cartesian sampling with a fixed reference phase and orientation.
     - For opposite-parity even pre-powers, use checkerboard-opposite sampling.
     - For the symmetric polynomial families, use full Cartesian sampling.
6. "Horizontal stretch". Determines the pixel-perfect stretch level of the pattern.
   - Use an editable integer field with increase and decrease buttons that change the multiplier by one. Allow multipliers from 1 through 4096, with a default of 1. The multiplier applies to the already-oriented pattern, including any intrinsic doubling, and is independent of component dimensions and orientation.
7. "Vertical stretch". Same as horizontal stretch but vertical.
8. "Tile size". A **pattern tile** is a fundamental repeating region of the pattern. Select the reference side length $N$ in cells, using 1, 2, 4, 8, …, 4096. Keep $N$ when changing families or orientations.
   - Separately display the oriented fundamental cell count in factored form where appropriate, "Tile bounds" (the least horizontal and vertical periods in cells before explicit stretch), and "Stretched bounds" (those periods after stretching), with the bounding dimensions expressed also as ratios to the component's reference dimension. For example, at $N=1024$, a Native square tile has bounds 1024 × 1024 and contains $1024^2$ cells. Its doubled-full resampling is a diamond with bounds 2048 × 2048 and contains $2048^2/2$ cells. A Native diamond tile has bounds 1024 × 1024 and contains $1024^2/2$ cells, becoming a square with bounds 1024 × 1024 and $1024^2$ cells under doubling. The shape indicator, bounds, and cell count should change immediately with orientation.
   - For small degenerate tiles retain $N$ while showing the actual dimensions and shape. For seed-derived realizations at $N=1$ and in the constant $N=2$ cases (the opposite-parity even pre-power family and both half-centered symmetric families), use the independent channel phases directly as the channel values (unphased value 0); explicit realizations retain their stored constant values. Follow the existing research notebook small-domain behavior for [XOR post-polynomials](https://github.com/yumichael/rug/blob/04eb0ca85a0f8e9f2e2cfd48711cdf0be0be65c3/research/interactive/notebooks/explore.py#L149-L155), [head and tail](https://github.com/yumichael/rug/blob/04eb0ca85a0f8e9f2e2cfd48711cdf0be0be65c3/research/interactive/notebooks/explore.py#L343-L349), and [symmetric pre-polynomials](https://github.com/yumichael/rug/blob/04eb0ca85a0f8e9f2e2cfd48711cdf0be0be65c3/research/interactive/notebooks/explore.py#L449-L455). At $N=4$ the opposite-parity even pre-power family uses head groups only. In the 0-centered square family, XOR and ABSDIFF give diamonds at $N=2$, and ABSDIFF can give diamonds at $N=4$ and $N=8$. In the half-centered square family, ABSDIFF gives diamonds at $N=4$. These patterns occur naturally under the uniform operand-function sampler.
   - For relative tile sizes, use the field's shorter side for the field and the individual band width for each border or guard band as the component's reference dimension. Store the intended ratio of $N$ to that dimension (defaulting to 1:1). Multiply the ratio by the resolved dimension to obtain the intended reference side length, then clamp to the supported range. Retain the intended size or ratio through automatic clamping, updating it only when the user explicitly edits the size.
   - Compare relative tile sizes by their intended ratios and locked tile sizes by their intended absolute reference side lengths. When both sizing modes are represented among the selected components, show separate "Tile size (relative)" and "Tile size (absolute)" controls applying to the respective components; when only one is represented, label its control "Tile size". Indicate when the effective $N$ differs from the intended one, and indicate mixed tile bounds and stretched bounds among the applicable selected components.
   - Regenerates the pattern from the pattern seeds or loads the remembered advanced-customized realization when the effective $N$ changes. Changes to construction dimensions leave the stretch multipliers unchanged.
9. "Tile shape". Show the actual fundamental tile shape of the combined mathematical channel mappings after orientation and before explicit stretch, including degenerate small tiles. This is informative. Use a square or a diamond outline (and a rectangular outline for a rectangular tile), with a short centered horizontal or vertical line floating inside the outline for the respective doubled orientation. For the odd-power XOR family, an inset non-square rectangular outline within the square indicates its rectangular symmetry. Give the symbols accessible text descriptions of the tile shape and orientation, and show a constant pattern explicitly.
10. "Lock tile size". Checkbox locking the reference side length $N$. When switching sizing modes, convert the current effective $N$ to the corresponding absolute size or relative ratio so the pattern does not change.
11. "Symmetry center". Place every pattern so that it is mirror-symmetric both horizontally and vertically through the exact center of the rug, which determines the pattern's spatial phase alignment. Because the cell size is fixed at 2× pixels (so every stretched cell spans an even number of pixels on each axis), patterns whose reflection axes pass through cell centers align to the rug's exact center via half-cell (integer-pixel) offsets. Available choices depend purely on the actual combined fundamental tile shape after orientation:
    - Non-degenerate square or rectangular tiles have four symmetry centers:
      - "Corner". This is the center that's nearest to (0, 0) of the original, pre-sampling coordinates for a rectangular tile.
      - "Tile center". The center of the tile.
      - "Horizontal edge center". The horizontal edge's center as determined after grid sampling.
      - "Vertical edge center". Same as above but vertical edge.
    - Diamond tiles and 1 × 2 or 2 × 1 stripe tiles have two distinct choices, "Corner" and "Tile center", with the canonical tile placed consistently relative to the original sampling coordinates.
    - Constant 1 × 1 tiles make "Symmetry center" inapplicable; retain the stored intended center, and when inapplicable to all selected components, show the control disabled displaying "Constant".
    - If the intended symmetry center becomes unavailable when settings or the realization change, remember it and temporarily use the first applicable center in the above order, returning to the intended center when it becomes available again.
    - Again, the pattern is always centered. Therefore we will not have the spatial phase options.

Prevent invalid settings wherever possible. If the pattern style is invalid due to out of range values, an empty applicable combiner selection, or an empty applicable pre-power group selection, show a placeholder error notice for the affected component without unnecessarily hiding the rest of the rug.

There is a further collapsible "Advanced pattern settings" section.

1. "Negate channel". One checkbox per sampled channel, initially unchecked for a new realization. Negate the mathematical channel output before applying its circular value phase. For an anchored mapping, negate the already anchored output, so the anchor continues to evaluate to the channel phase regardless of this setting. Keep this control enabled on constant tiles.
2. "Channel phase". For each sampled channel, let the user view and edit its circular value phase in [0, 1), added after negation with the result taken modulo one. The setting initially shows the phase drawn from that channel seed; editing it replaces that phase for the current realization.
3. "Channel assignment". Use a dropdown with the six permutations of the sampled channels to let the user specify which sampled channel goes to which color channel. Assign the channel values after applying the negation and phase transformations above. Initially use the identity assignment for a new realization. The channel seeds, negation settings, and phases follow the sampled channels when their assignments are changed.

Label each sampled channel by its stable channel number (1, 2, or 3) and the color coordinate currently assigned to it, such as "Channel 1 (Red)" or "Channel 1 (Hue)". When the name differs among selected components, list the applicable color-coordinate names for that sampled channel. Update the names when the assignment or color space changes. Use the usual mixed-state rules for each sampled channel's negation and phase settings.

The advanced customization options remain in place if the pattern style is changed without needing to regenerate the pattern from the pattern seeds. When the pattern style is changed requiring regenerating the pattern from the seeds, the advanced customization options are remembered for when the pattern style comes back to the one used to set them. However, the advanced customization options (including any remembered pattern overrides) are reset when generating new pattern seeds for that component. Copying or restoring a pattern brings along the corresponding seeds and overrides instead.

##### Color style

Just use the same settings as the legacy app's color settings. However, only keep RGB, HSV, HSL, and OKLCH (defaulting to HSV), and lose the "original" and "independent channels" tags. Also remove "Square RGB" (it's covered by gamma; extend the lower end of the gamma range to 0.1) and all of the hue offsets.

The ordered color channels for each color space are RGB (Red, Green, Blue), HSV (Hue, Saturation, Value), HSL (Hue, Saturation, Lightness), and OKLCH (Hue, Chroma, Lightness).

Remember the settings for each color space separately for each component, so switching back restores its previous settings. "Color space" and "Color levels" are shared controls across color spaces. Group all other controls separately by the active color spaces represented in the selection, using the usual applicability and mixed-state rules. With only one active color space represented, omit its group heading.

| Color space | Color-space-specific controls                                    |
| ----------- | ---------------------------------------------------------------- |
| RGB         | Red range, green range, blue range, gamma, saturation adjustment |
| HSV         | Saturation range, value range                                    |
| HSL         | Saturation range, lightness range                                |
| OKLCH       | Chroma range, lightness range, "Advanced color settings"         |

Editing "Color levels" changes the setting in each applicable component's active color space only, leaving its inactive color-space settings intact.

For OKLCH, include a collapsible "Advanced color settings" section (collapsed by default and shown only when OKLCH applies) with the following gamut-mapping controls:

- "Gamut mapping": dropdown with "Hue-preserving clip" (default, using Björn Ottosson's generalized OKLab sRGB gamut clipping) and "Raw clip" (naïve linear-sRGB channel clamping to [0, 1] before applying the sRGB transfer function).
- When "Hue-preserving clip" applies, show:
  - Quick-snap preset buttons: "Preserve lightness" (sets "Lightness pull" to 0 without changing "Anchor mix"), "Adaptive" (sets "Lightness pull" to 0.2 and "Anchor mix" to 0), "Adaptive (cusp)" (sets "Lightness pull" to 0.2 and "Anchor mix" to 1), and "Preserve saturation" (sets "Lightness pull" to 1 and "Anchor mix" to 1). Each preset applies to all selected OKLCH components using "Hue-preserving clip", setting its target slider values even when "Anchor mix" was previously disabled at pull 0.
  - "Lightness pull": slider in [0, 1] (default 0), controlling how strongly out-of-gamut lightness bends from constant $L$ toward the anchor lightness as chroma increases.
  - "Anchor mix": slider in [0, 1] (default 0, labelled "Mid-gray" to "Cusp"), blending the projection anchor between mid-gray (0.5) and the hue's sRGB gamut cusp lightness. When "Lightness pull" is 0 on all applicable components, retain the stored value and show "Anchor mix" disabled.
- When "Raw clip" is selected for all applicable OKLCH components, hide the preset buttons and both sliders while retaining their stored values.
- "Reset": button resetting the gamut-mapping mode and sliders to their defaults ("Hue-preserving clip", "Lightness pull" 0, "Anchor mix" 0) for all selected OKLCH components as one editing action, including sliders that were hidden under "Raw clip" or disabled at pull 0.

After negation, phase, and channel assignment, map the circular pattern values to the selected color space as in the legacy app: leave hue linear and map each non-circular coordinate using $0.5+0.5\sin(\tau t)$, where $t$ is the assigned pattern value. Hue is circular in [0, 1); non-circular normalized color coordinates have the inclusive range [0, 1]. Apply color-level quantization to these mapped coordinates, before scaling non-circular coordinates to their configured ranges and applying the remaining color adjustments. For $n$ levels, with $n\ge 2$, quantize hue $x$ using `Math.floor(n * x) / n` and non-circular coordinates $x$ using `Math.min(n - 1, Math.floor(n * x)) / (n - 1)`. Bypass quantization when color levels are disabled. For OKLCH, convert to sRGB using the standard OKLab-to-linear-sRGB conversion, selected gamut mapping, and IEC 61966-2-1 sRGB transfer function. Convert normalized RGB coordinates to 8-bit RGB by clamping each coordinate to [0, 1] and using `Math.round(255 * x)`.

##### Restoring saved sections

I want the user to be able to restore individual sections from the saved rug without having to revert the whole rug. Put the restore actions in the respective section headers.

- "Restore saved construction" restores the saved rug construction settings, including any resulting changes to geometry-dependent settings and synchronization of mirrored configurations.
- "Restore saved pattern" restores the pattern and its style for each selected component as it was in the saved rug, including its pattern seeds, actual pattern, and remembered overrides. Preserve the saved absolute tile size and stretch. Keep the saved tile size lock setting if the saved tile size can be restored without changing it; otherwise enable "Lock tile size" so that the actual saved pattern is restored.
- "Restore saved color style" restores each selected component's color style as it was in the saved rug.

Each component restore action restores the corresponding stored settings from the saved rug for all selected components or mirrored groups, including settings for components that aren't visible in the saved rug. For a currently mirrored group, restore the saved settings of its source component to the entire group. Each restore is a single undoable editing action, so there's no need for confirmation dialogs.

##### Copying patterns and color styles

The "Copy from…" button opens up a UI to pick a rug and one of its components as the source to copy to all the selected components. For a rug with unsaved changes, default to the draft but include a toggle to copy from the saved rug instead.

The user should also be able to pick guard components whose settings have been retained from other guard constructions, even if they're not currently part of the rug being copied from. E.g. after switching a guard from "Single" to "Triple", the user might want to copy the single band's pattern and color style to the middle band of that same rug slot. Make it clear in the selection UI which components are inactive and which guard construction they belong to. Also let the user pick a visible component by clicking on it in a preview of the rug.

Let the user choose what to copy: "Pattern and color style", "Pattern only", or "Color style only", defaulting to copying both the first time. Remember the last choice for the next time the user opens this UI.

When copying a pattern, copy the pattern seeds and all of the pattern style settings, including the mathematical realization and any remembered overrides. Preserve the absolute tile size and stretch even if the destination component is a different size, always enabling "Lock tile size" in the destination.

These are copies, so subsequent changes to the source don't change what was copied unless the components are in the same mirrored group.

Copy to all the selected components as a single undoable editing action, even when copying both pattern and color style.

### Pattern generation

There is one generation button always visible at the bottom of the app, alongside the component selector. When all active components are selected, the button reads "New rug". Disable generation when nothing is selected or any component to be regenerated has an invalid pattern style; invalid components outside the selection do not affect generation. For a subset of components, let the label reflect the selection, e.g. "New field pattern", "New border and guard patterns", or "New patterns (4)" when there isn't a concise group name.

Each press generates a fresh master seed and derives four new independent pattern seeds for each selected component and mirrored group, preserving their ordinary pattern style settings and color styles and clearing their advanced customization overrides. Generate one pattern for each selected mirrored group using its source component and synchronize the result to all its members. The seed changes are made on top of the current rug slot as unsaved changes. Generating patterns for several selected components is one editing action.

There is also a "History" control alongside the generation button that opens a menu with "New rug history" and "New pattern history".

### Rug view

The legacy app's rug view is just about good as it is. Instead of "Rotate rug", we'll have "View orientation" with options "Portrait" and "Landscape"; we default to portrait. View orientation is disabled when the rug is a square.

### History

There are two types of histories.

#### Generation histories

A **generation history** tracks the previously generated patterns or rugs along with their settings at the time of generation. Both histories are accessible from the "History" menu.

##### New rug history

"New rug history" brings up a view similar to the saved rugs view but it has the rugs as they were right after a generation action that regenerated all active components, across any slot in the workspace. Selecting one of these past rugs will put the rug and style selections exactly as they were at that point, on top of the current rug slot. These past rugs are labelled by a counter of these whole-rug generations, prefixed by "R-", e.g. "R-42".

##### New pattern history

"New pattern history" tracks the patterns actually generated for each independently editable component or mirrored group when the generation button was pressed. Record which granular components each entry represents at the time of generation. Show a combined chronological history for the currently selected components, grouping entries by the generation action that produced them. Each group shows the previews and identifiers of the entries representing any of the selected granular components, and the whole-rug identifier when the action is also in "New rug history". Show each matching entry only once, regardless of how many of its constituent components are selected. Omit groups with no matching components.

Let the user restore a group of patterns to the corresponding selected components, leaving the other components unchanged. Match historical entries to components by their granular identities, irrespective of the mirroring relationships at the time of generation. E.g. an "IG3IO-42" entry remains available in the history of either constituent band after disabling mirroring, and can be restored to either or both bands according to the selection. For a currently mirrored group, a matching historical pattern is restored to the entire group. When multiple historical entries within a generation action match members of the same currently mirrored group, let the user choose between their individual pattern previews directly in the history view before restoring. Default to the entry matching the group's source component if there is one. Make it clear which preview is selected for the group, and allow only one of the conflicting entries to be selected for that group. If there is only one matching entry, use it without requiring a choice. Let the user choose whether to restore just the patterns (default) or also the color styles as they were at the time of generation. Preserve the absolute tile size and stretch when restoring a pattern, keeping the historical tile size lock setting if the tile size can be restored without changing it and enabling "Lock tile size" otherwise. Restoring a group is one undoable editing action.

These past patterns are labelled by a generation counter separately for each component or mirrored group, prefixed by an abbreviation of its name followed by a hyphen, e.g. "F-42" for the field or "G3IO-42" for the four mirrored inner and outer bands of the two triple guards. The counters are independent for each prefix and count generations across all rug slots. Associate entries with their originating generation action for grouping.

Use the following prefixes:

| Component or mirrored group                            | Prefix |
| ------------------------------------------------------ | ------ |
| Field                                                  | F      |
| Main border                                            | B      |
| Inner guard (Single)                                   | IG     |
| Inner guard (Double), inner band                       | IG2I   |
| Inner guard (Double), outer band                       | IG2O   |
| Inner guard (Triple), inner band                       | IG3I   |
| Inner guard (Triple), middle band                      | IG3M   |
| Inner guard (Triple), outer band                       | IG3O   |
| Outer guard (Single)                                   | OG     |
| Outer guard (Double), inner band                       | OG2I   |
| Outer guard (Double), outer band                       | OG2O   |
| Outer guard (Triple), inner band                       | OG3I   |
| Outer guard (Triple), middle band                      | OG3M   |
| Outer guard (Triple), outer band                       | OG3O   |
| Inner guard (Triple), mirrored inner and outer bands   | IG3IO  |
| Outer guard (Triple), mirrored inner and outer bands   | OG3IO  |
| Mirrored single guards                                 | G      |
| Mirrored double guards, inner–outer band pair          | G2I    |
| Mirrored double guards, outer–inner band pair          | G2O    |
| Mirrored triple guards, inner–outer band pair          | G3I    |
| Mirrored triple guards, middle band pair               | G3M    |
| Mirrored triple guards, outer–inner band pair          | G3O    |
| Mirrored triple guards, all four inner and outer bands | G3IO   |

For the G2 and G3 prefixes, the final I or O refers to the position within the inner guard; the corresponding band of the outer guard is reversed. Changing which band is wider doesn't change its prefix. Retain the histories and counters when switching guard constructions or changing mirroring. Each generation of a mirrored group creates one entry under its mirrored prefix and increments only that prefix's counter. Restoring, copying, adjusting existing patterns or enabling mirroring doesn't advance the generation counters.

#### Edit history

This saves a stack of editing actions. For each rug editing action there is one affected rug slot; store its rug and style settings before and after the action, along with the relevant overall app UI state. Switching rug slots, changing the component selection or changing the rug view does not itself create a return point, but the app UI state, including the component selection, is remembered at the return points. Like the browser, upon going back in history, the user can return forward still, but if they perform a new editing action, the forward part of the stack gets lost.

Going back or forward for a rug editing action selects the affected rug slot and restores its working configuration and remembered UI state. Compare that configuration with the slot's current saved rug to determine whether a draft exists. The other rug slots' drafts and all saved configurations are unaffected.

Deleting, renaming, and reordering user-saved rug slots are also editing actions that can be undone and redone. Importing additional rugs is one undoable action, even when importing several rugs from multiple files.

Undo and redo workspace edits by changing only the affected slots, preserving unrelated slots and subsequent saves. When undo or redo removes a slot, retain its complete record at the time of removal, including the current saved rug and draft. When the inverse operation restores it, restore that record with the same identity, name, and position relative to the other slots, so earlier editing actions still refer to the same slot. Undo and redo renaming and reordering without changing saved configurations or working configurations.

"Save rug" and "Save as new rug" are not undoable and do not discard forward edit history. Restoring something from a generation history or from the saved rug, or reverting changes, is a rug editing action. Undoing a generation does not remove it from the generation history.

##### Edit coalescing

I want consecutive adjustments to the same logical setting to be grouped into a single editing action, regardless of the type of UI control used, including sliders, dropdowns, groups of buttons, and checkboxes. In particular, buttons that adjust the same setting in different directions belong to the same editing group. So do the individual checkboxes and the "Select all" checkbox within each combiner or pre-power group selection, and the two endpoints of a range setting (e.g. minimum and maximum lightness). For rug slot reordering, the up and down buttons and drag handles belong to the same group for the rug slot being moved. Renaming a rug is one editing action per committed name change, not per keystroke.

Treat each logical setting independently for each rug slot and set of selected components, including the individual channel negation and phase settings and the settings for each color space. Include any automatic changes to other settings resulting from an adjustment in the same editing action. E.g. changing the field dimensions can also change the border and guard sizes and the tile sizes of the components.

End the editing group when the user starts adjusting another setting, changes editing context (e.g. switches rug slots or changes the component selection), performs a discrete action such as saving, navigates edit history, or stops making adjustments for a sufficiently long period. A continuous adjustment gesture, including dragging a slider or pressing and holding a button, always belongs to a single editing action. Leave the precise inactivity timeout up to the implementer.

Discrete actions such as generating patterns, copying, enabling or disabling mirroring, restoring from a generation history, restoring saved settings, reverting the draft, deleting rugs, and importing rugs are separate editing actions, even when repeated consecutively. If an editing group results in no net change to the underlying rug or workspace state, don't add an entry to the edit history.

### Persistence

#### Autosave

The generation histories and the entire workspace state are autosaved in IndexedDB, as are the app's UI preferences and the edit history. IndexedDB seems to be the best choice at the time of writing given the amount of data the app might end up keeping. Avoid storing full-sized rendered images in the histories and use a sensible storage budget for the histories rather than a fixed number of entries. Give the user actions to clear the edit history and the generation histories. Clearing or pruning generation histories doesn't reset their generation counters. Let the user know if autosaving fails.

Only one instance of the app may operate on the same browser-local workspace at a time. If another instance is already open, show a blocking notice asking the user to close it. When access becomes available, load the latest autosaved state before enabling the app.

#### Exporting

##### Workspace state export

There are "Export workspace" and "Import…" buttons for saving to and loading from the user's filesystem. "Import…" opens a common file picker that supports selecting multiple files, and the user then chooses whether to replace the workspace ("Import workspace") or add the rugs to the current workspace ("Import rugs"). Default to "Import rugs", and only offer "Import workspace" when exactly one file has been selected. I want this to work conveniently on both the computer and the phone. Validate a file before applying its contents to the workspace. If its format or version is unsupported, or it contains invalid data that cannot be recovered, report the error without applying that file. When importing multiple files, import the valid files together as one editing action and report which files failed.

The workspace save file will have the `.rugs` extension. Save the user-saved rug slots in order, including their saved rug and any unsaved draft changes, and remember which slot is selected. The built-in rugs are handled specially as described below. The same format can represent a file containing just one rug or several rugs. "Export workspace" always exports the whole workspace. The edit history, overall UI preferences, and generation histories are local to the app.

The app has a current list of built-in rugs, each with a permanent identifier. Keep an archive of the definitions of all past built-in rugs as well; a built-in identifier always refers to the same rug definition (give a revised built-in rug a new identifier if its definition changes). In the save file only the permanent identifier is needed for a built-in rug with no draft, and for one with a draft also save the draft on top of it. User-saved rugs have their saved configurations included in the file.

"Import workspace" replaces the workspace and starts a new edit history, retaining generation histories, generation counters, and UI preferences. A confirmation dialog pops up before overwriting unless the workspace is in a completely untouched fresh state with no unsaved changes (but possibly with view changes).

Provide a "Reset workspace" action alongside the import and export controls. After confirmation, replace the workspace with only the current built-in rugs, discard all drafts, and select the first built-in. Apply the same history and UI preference rules as for importing a replacement workspace. Neither workspace replacement nor reset is undoable.

When loading a workspace, the built-in list always contains the app's current built-in rugs in the order provided by the app. Restore any drafts from the file for the built-ins that are still current. If there are built-in identifiers from the file that are no longer in the current built-in list, treat those rugs as user-saved rugs using their archived definitions and any drafts on top of them. Add them to the user-saved list being loaded using the same deduplication rules as when importing rugs. This way the user still has access to the old built-in rugs as well as the newest ones. If the saved selected slot cannot be recovered, select the first current built-in. When loading an autosaved local workspace after an app update retires a built-in, convert each retired built-in into a distinct user-saved slot without deduplicating it against existing user-saved slots, so retained edit history continues to refer to distinct slots.

"Import rugs" lets the user add rugs from a save file to the user-saved list without touching the existing slots. For a built-in from the file that is still a built-in of the app, only bring it into the user-saved list if it has a draft change. For a retired built-in, look up its archived definition and treat it just like an incoming user-saved rug, including any draft and subject to the same deduplication rules. Preserve the relative order of the rugs being added.

When importing rugs, compare the complete saved rug configurations, including hidden settings, seeds, versions, and overrides, rather than their rendered appearance. If the name and saved rug of an incoming slot are identical to those of an existing slot, and the incoming slot has no draft change, skip that slot regardless of whether the existing slot has a draft change. Apply this same rule to retired built-ins when adding them to the user-saved list, checking against the user-saved slots. If the incoming slot has a draft change, add it as a separate user-saved slot with the draft. Preserve the original names of all admitted slots, including when names coincide. Importing rugs never overwrites a slot or its draft.

##### PNG export

There is an "Export PNG" button to save the entire current rug as a PNG file, keeping the current portrait or landscape view orientation, at the usual 2× cell size. The size of the PNG isn't affected by preview zoom, the screen size, or the device pixel ratio.

### UI layout

#### Landscape layout

On a computer or a phone with enough screen space, we can keep the UI layout much the same as in the legacy app. The rug construction and shared component workbench can stay on the left pane. The saved rugs and edit history can go on top. Keep the component selector, "History" control and generation button visible below the rug view.

#### Portrait layout

We can convert the landscape layout to a portrait layout in the same spirit as how the legacy app does it. There are two key behaviors I want in addition. When the user scrolls down to show the rug view, as the user scrolls further down to reveal the customization settings, the rug view should shrink a little to make room, but push everything above it out of view so the rug view remains at the top. The smaller rug view should always remain at the top so that the user gets instant feedback whenever they change the settings. The second behavior I want is that the component selector, "History" control and generation button should always show up at the very bottom. This way the simplest ways the user can interact with the app are always kept visible: the rug view, component selection and generation.

Choose between the two layouts based on the available window dimensions. Make sure the landscape layout also works well on short, wide viewports such as a phone in landscape orientation. Make the pinned preview expandable/collapsible by the user, and make sure the bottom controls fit within the phone's safe area. On the computer, have keyboard shortcuts for the generation button (Cmd/Ctrl+Shift+Enter), undo (Cmd/Ctrl+Z), redo (Cmd/Ctrl+Shift+Z, also Ctrl+Y where appropriate), and "Save rug" (Cmd/Ctrl+S). Use the platform's usual modifier key and make the shortcuts discoverable in the UI. Don't intercept normal text editing shortcuts when the user is editing a text input.

### State format

See [Rug studio v2 internals](v2-app-internals.md) for the save format and deterministic RNG design.

Every saved rug and rug draft has an assigned value for every setting, including settings that are hidden or not currently applicable, settings for all guard constructions, and the settings of every pattern family and color space. The values and seeds are assigned when the rug is initialized; pattern realizations can be evaluated as needed. When initializing a setting or recovering a missing setting from a save file, use its neutral default when defined; otherwise use the first applicable option in the setting's UI order (for multi-select settings, the first available option, or the first supported combiner / Tail when inapplicable), the lower bound for a numeric setting or range minimum, and the upper bound for a range maximum. Specifically, default and recover to: field shape 1:2; field shorter side 256; all construction checkboxes checked where valid for new rugs (main border, inner guard, outer guard, "Mirror inner guard", and triple band mirroring), except that missing mirroring flags ("Mirror inner guard", "Mirror inner guard bands", and "Mirror outer guard bands") recover as unchecked so synchronization does not overwrite explicitly saved settings; main border width ratio 1/8 of the field's shorter side; guard width ratios 1/2 of the main border width; "Single" guard construction and "Middle" wider band; "Opposite-parity XOR (odd powers)" pattern family; per-family orientation "Native" for square-native families and "Horizontally doubled" for diamond-native families; "Share base pattern" unchecked; "Lock tile size" unchecked with relative tile size 1:1; stretch multipliers 1; symmetry center "Corner"; channel negations unchecked, channel phases seed-derived, and identity channel assignment; color space HSV; color levels continuous; RGB gamma 1 and saturation adjustment 1; and OKLCH gamut mapping "Hue-preserving clip" with "Lightness pull" 0 and "Anchor mix" 0. Keep any explicitly stored selections, and resolve dependent settings in an order that keeps the recovered values valid (e.g. recovering a dependent construction checkbox as unchecked if its prerequisite was explicitly unchecked or its wider band was not "Middle"). Recover missing pattern seeds for each independently editable component or mirrored group. For a mirrored group, recover a missing source seed from its corresponding seed in another synchronized member if available. If a seed is still missing and the stored master seed is available, derive it using the stable component identifier (the source's identifier for a mirrored group) and the seed's purpose, including the sampled-channel identifier for a channel seed. Otherwise generate a fresh seed. Inform the user when recovery required generating fresh seeds. Restore the synchronization of mirrored configurations using their source settings after recovering missing values.

Give the rug slots stable identifiers independent of their names and positions in the lists. Use the browser's random number generator to pick fresh 128-bit seeds. All random derivations from these seeds should use deterministic algorithms implemented by the app. Version both the deterministic random number generation and the sampling algorithms so that saved seeds continue to produce the same patterns across app updates. Derive the pattern seeds from the master seed using stable component identifiers and separate paths for the shared base seed and each sampled channel seed. Store all four pattern seeds explicitly for every component. Use independent random streams within each channel. Store the intended pre-power group selection using stable group identities.

I want saved rugs to continue to give the same patterns when the app gets updated. Account for changes to the save-file schema, sampling algorithms, and rendering/color conversion independently as needed to preserve the saved realizations and their appearance.

The file format should support **explicit realizations**, consisting of complete mathematical mappings for all three channels supplied in a save file for a particular pattern style and draw. Treat them as first-class pattern realizations even when they can't be obtained by sampling from the chosen seeds. When "Share base pattern" is unchecked or inapplicable, supply a mathematical mapping for each of the three channels. When that setting applies and is checked, supply the common mathematical base and each channel's odd multiplier or set of equality-class levels. Advanced settings such as channel negation, phase, and assignment can still be overridden independently.

To see how explicit realizations are useful, consider converting one of the legacy app's save settings into a single-rug workspace in the new app. We will configure a random master seed and derive the pattern seeds for each component, initialize "Share base pattern" unchecked, and calculate the equivalent specifications for the existing pattern in the new app's language (e.g. converting polynomials to explicit equality-class levels). Store the complete result as a realization override for the applicable unshared pattern style. When the user checks sharing, draw the corresponding shared realization from the seeds or load its own remembered realization. Unchecking sharing again recovers the imported pattern.

Reject an imported v2 record whose explicit realization is incompatible with its effective "Share base pattern" setting, and explain the conflict.

Support the full range of tile sizes without unnecessarily materializing entire pattern tiles. Build on the legacy app's efficient rendering architecture, using implicit or partial tile evaluation where materializing an entire tile would be prohibitively expensive. Make sure expensive sampling and rendering work doesn't block the UI.
