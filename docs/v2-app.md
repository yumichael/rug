# Rug studio v2

## Writing convention

**Bolded terms** are domain-specific terminology. "Quoted terms" are exact UI element names that show up for the user to see.

## Initial prompt

I want a completely revamped version of the rug app now, with incompatible saved settings compared to the original app, now under `legacy/`. I will spec out what the app should do differently by walking you through a user's experience as they use the app. Let's focus on the app being used on a web browser with a fair amount of screen space, e.g. maximized window on a computer, for now.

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

1. "Field shape". Offer the portrait aspect ratios 1:1, 1:1.25, 1:1.5, 1:1.75, 1:2, 1:2.5, 1:3, and 1:4 (width:height).
2. "Field dimensions". Use a power-of-two shorter side of at least 8 cells and the selected field shape to determine the longer side. Neither side may exceed 4096 cells. Limit the dimension options accordingly and clamp the shorter side to the largest supported value when a shape change would otherwise exceed the limit. Show dimensions in cells, not pixels. Cell size is fixed at 2× and is not shown to the user.
3. "Main border": a checkbox enabling the main border in the rug and its options in the UI to show up.
4. "Main border size". Use power-of-two widths from one cell up to half the field's shorter side, restricted to widths dividing both field dimensions. Store the intended width as a ratio of the field's shorter side.
5. "Inner guard": a checkbox enabling the inner guard in the rug and its options in the UI to show up.
6. "Inner guard size". Select a power-of-two total guard width, subject to the construction and frame fillability rules below. Store the intended width as a ratio of the main border width.
7. "Inner guard construction": "Single", "Double", or "Triple".
   - A **guard** consists of one or more **guard bands**. From the field going outwards there is the inner guard, the main border, then the outer guard (whichever of those are enabled).
   - Guard constructions explained:
     - "Single" is just one guard band, like the guard for the legacy app.
     - "Double" is two guard bands of the same size, both 1/2 of the total guard size, called the inner band and the outer band.
     - "Triple" is three guard bands, one being 1/2 of the total guard size and the other two being 1/4 each. In order from inside to outside, they are called the inner band, the middle band, and the outer band.
   - For "Triple" there is a "Wider band" option with the options "Inner", "Middle", and "Outer", defaulting to "Middle".
   - There is also a "Mirror inner guard bands" option for "Triple", available only when "Wider band" is "Middle", so that the inner and outer bands have equal widths. This makes the outer band of the inner guard take on the pattern and color styles (including the actual pattern) of its inner band. If the user changes "Wider band" to "Inner" or "Outer", turn off band mirroring as part of that editing action.
8. "Outer guard": a checkbox enabling the outer guard in the rug and its options in the UI to show up.
9. "Mirror inner guard". This is under the outer guard settings and mirrors the entire inner guard to the outside of the main border, including its size, construction, patterns and color styles. The inner and outer bands (and which one is wider) are flipped when mirrored. Hidden if "Outer guard" is unchecked.
10. If "Mirror inner guard" is not checked, "Outer guard size" becomes available as a dimension selector. Store the intended width as a ratio of the main border width.
11. If "Mirror inner guard" is not checked, "Outer guard construction" becomes available.
    - This has the exact same options as "Inner guard construction", including its own "Wider band" and "Mirror outer guard bands" options, with the same restriction that band mirroring requires the middle band to be wider.

The guards can still be enabled when the main border is disabled, with their sizes based on the retained main border width. Require every enabled main border and individual guard band to have overall frame width and height divisible by its band width, independently of the pattern tile size and stretch. Total guard widths are powers of two, with minimum widths of one, two, and four cells for Single, Double, and Triple, respectively.

Resolve construction dimensions in this order: field, main border, inner guard, outer guard. Keep the main border's width constraints independent of the guards. Restrict the inner guard width so that its bands and the enabled main border are fillable; restrict the outer guard width so that its bands are fillable. For mirrored guards, use a common width satisfying both guards' constraints, treating both as enabled for the shared width calculation and including the main border only when enabled. Use the same width for the mirrored guard configurations even when one is inactive.

For each ratio-based construction size, calculate the intended width using the resolved reference dimension, then clamp it to the supported power-of-two range. Remember the intended ratio when clamping automatically, and update it from the actual width only when the user explicitly edits that size. Mark a clamped main border or guard size in its control, showing both the actual size and the intended size in cells. Remove the indication when the intended size becomes available again.

Every rug has settings for all components, including the separate band configurations for each guard construction. Retain these settings when a component is disabled or its guard construction changes, so that they are available when the user switches back. The user can copy from an existing band explicitly using the copying UI. For an inactive component, calculate its dimensions as if that component and its corresponding guard construction were enabled, using the current rug dimensions and retained construction settings. Use these hypothetical dimensions for geometry-dependent settings, previews, generation, copying and restoration, subject to the same frame fillability rules as for visible components.

Enabling mirroring copies the source's settings to the corresponding mirrored components, overwriting their settings. Keep the entire component configurations synchronized while mirroring is enabled, including the pattern styles, seeds, realizations, remembered overrides and color styles. For "Mirror inner guard", also synchronize the guard size and construction settings, reversing the band order and wider band position as appropriate. Apply this to the corresponding band configurations for all guard constructions, including inactive ones, and synchronize the band mirroring option as well. Use the same actual pattern, tile size and stretch for every member of the group. Treat changes to a mirrored group, including copying, generation and restoration, as changes to the whole group. Disabling mirroring leaves each component with its current synchronized settings so the user can edit them independently again. Enabling or disabling mirroring is an undoable editing action, including all the resulting changes to the configurations.

#### Component selection

I want to be able to customize one component or any combination of components through the same workbench. Each component has its own stored pattern style, channel seeds, and color style, with the configurations of mirrored components kept synchronized. There is a dropdown to select the components to work on, using a collapsible tree of checkboxes. This selector stays visible at the bottom of the app alongside the generation button and the generation histories. Initially select all active components.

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

In the component count popovers, use the same grouping hierarchy as the component selector, including the combined entries for mirrored components. Whenever all members of a group are included in the list, show the group name in place of its members, using the highest fully included groups where possible. Don't collapse a partially included group into a single entry. Use the full hierarchy including inactive components to determine whether a group is fully included. After each grouped entry show the number of granular components it represents in parentheses, counting each constituent band of a mirrored group separately. E.g. "Inner triple guard bands (3)". Indicate for each individual or grouped entry whether it is currently visible in the rug. A group is "Visible" if all its members are visible and "Not visible" if none are visible. If a group contains both visible and inactive components, indicate both granular counts, e.g. "1 visible, 1 not visible" for a mirrored pair with only one visible member. When both members become visible, the pair still has a granular count of two.

#### Component settings

The shared workbench has a "Pattern style" section, a "Color style" section and a "Copy from…" button. Any change to a setting applies to the selected components, keeping their individual seeds and all unrelated settings. If nothing is selected, disable the component editing actions and the generation button.

When showing a setting, show the common value if it is the same across all applicable selected components, and otherwise show "Mixed" in italics where a textual value is shown. Use an indeterminate state for mixed checkboxes (including each combiner and pre-power group checkbox), and make the mixed state apparent for sliders, numbers and range endpoints. Choosing a value sets it for the applicable selected components. Increment and decrement controls adjust each component relative to its own current value, rather than making different values equal.

Compare and edit the logical setting rather than its derived values.

Show a setting if it applies to at least one selected component, indicating which components it applies to when it doesn't apply to all of them. Hide settings that don't apply to any. Compare values only among the applicable components, and apply changes only to them. E.g. "Pattern orientation" only applies to the checkerboard families. Treat the combiner selections for the two pre-power families as separate settings, each applicable only to components using its respective family. For a setting shared between components whose available options differ, such as symmetry center, show the union of available options and apply an option only to the components that support it. For settings and individual options that apply to only a subset of the selection, show the applicable count, e.g. "2 of 4 components". Let the user hover over or press the count to see a popover listing the applicable components, using the same grouping and visibility indications as for the selected component count. Omit the applicability count when the setting or option applies to the entire selection.

Treat each simultaneous adjustment as one editing action. The pattern realization is drawn or retrieved separately for each affected component as dictated by its own channel seeds and settings.

##### Pattern style

The user sets the **pattern style**, every changed setting of which immediately reflects in the shown rug pattern. Behind each component's pattern style are three independent 128-bit **channel seeds**, one for each sampled channel. These seeds remain unchanged across pattern style changes and allow the user to switch style families while maintaining a fixed pattern view for each different style family. The generation action replaces all three seeds together; there is no individual-channel reroll action. The seeds are not exposed in the UI.

I'll call the actual mathematical channel mappings drawn from the channel seeds (including any overrides to those mappings) the **pattern realization**. Some of the pattern style settings determine which realization is drawn from the seeds, while others simply determine how that pattern is used spatially. When the former settings change and then change back, the same realization should be drawn again. For every seed-derived realization in all four pattern families, sample an independent uniform initial circular value phase in [0, 1) for each channel, independently of its mathematical mapping. Derive the mapping, any sampled levels, and the phase deterministically from that channel's seed and the settings that determine the draw.

Let's walk through the option selections.

1. "Pattern family".
   - Options are:
     - "Checkerboard XOR (even)". Sample from no-pre-operation XOR using the [uniform union sampler over all positive exponent 2-valuations](../research/theory/2026-11-14-2-xor-positive-valuation-union/report.md#4-the-uniform-union-sampler), implemented in [union_sampler.py](../research/theory/2026-11-14-2-xor-positive-valuation-union/union_sampler.py). The sampled classes are normalized numerical shift classes (equivalently circular order classes); the valuation rows are weighted by their distinct class counts, with the shared tail counted once. Each sampled polynomial has no constant term, an odd coefficient sum, and all its nonzero terms have exponents of the same positive 2-valuation (which can vary from one sampled polynomial to another).
     - "Checkerboard XOR (odd)". Same as previous but with the 2-valuation of the exponents fixed at zero, i.e. odd-power polynomials only. Use the [closed coordinate sampler for odd-power sums](../research/theory/2026-11-02-xor-polynomial-period/2026-11-02-xor-polynomial-period.md#6-a-closed-coordinate-formula-for-odd-power-sums). The notebook's [Compare XOR post-polynomial valuations](https://github.com/yumichael/rug/blob/10f16f7a0b8fd41ea561b068f69b18a8b8f5d72a/research/interactive/notebooks/explore.py#L147-L168) illustrates both XOR families at their research precisions (Catalogue), one valuation at a time.
     - "Checkerboard even pre-powers". Use the [Uniform raw equalities / IID levels strategy](../research/theory/2026-11-15-sampler-comparison/report.md#implemented-strategies) on OR XOR ADD ABSDIFF with even pre-powers and pre-twists. In [Compare checkerboard samplers](https://github.com/yumichael/rug/blob/10f16f7a0b8fd41ea561b068f69b18a8b8f5d72a/research/interactive/notebooks/explore.py#L337-L390), this is `equality_iid` with Catalogue M-selection. The notebook conditions each draw on one pre-power group.
     - "Odd-odd even pre-powers". Use the [uniform raw equality sampler](../research/theory/2026-11-21-odd-odd-samplers/report.md#raw-equality-and-nonmerging-order-draws) with IID levels on AND OR XOR ADD ABSDIFF MUL (instead of MULT) CLMUL with even pre-powers and pre-twists. In [Sample odd-odd equality and order classes](https://github.com/yumichael/rug/blob/10f16f7a0b8fd41ea561b068f69b18a8b8f5d72a/research/interactive/notebooks/explore.py#L394-L424), this is `equality_iid` with Catalogue M-selection. Use the complete [finite raw family](../research/theory/2026-11-21-odd-odd-samplers/report.md#domain-and-finite-raw-family).
   - Regenerates the pattern from the channel seeds or loads the saved pattern-style-specific advanced-customized pattern if switched.
   - Include a short explanation of the visual characteristics of each family and a representative example preview of each.
   - Remember the family-specific settings such as the combiner selection, pre-power group selection, and pattern orientation when switching to a different family and back.
2. "Combiners". There is a separate combiner selection setting for each of the two even pre-powers families. If both settings apply within the component selection, show two separate controls labelled "Combiners (checkerboard)" and "Combiners (odd-odd)". If only one applies, label its control "Combiners". For the checkerboard family, combiner selection applies only when the effective pre-power group selection includes a head group. When only Tail is effective, retain the stored combiner selection but make it inapplicable, including for mixed-state comparisons, edits, and validation.
   - Normal options are "OR" "XOR" "ADD" "ABSDIFF" for the checkerboard one and "AND" "OR" "XOR" "ADD" "ABSDIFF" "MUL" "CLMUL" for the odd-odd one.
   - Make each list a multi-select list instead of a single-select list, and add a "Select all" checkbox. If all supported combiners are selected for every applicable component, pressing it deselects all; otherwise pressing it selects all supported combiners for every applicable component. Each list, including its individual combiner checkboxes and "Select all", applies only to the selected components for which that setting is applicable. An empty combiner selection is invalid only where combiner selection applies.
   - Each channel of an even pre-powers family independently samples uniformly from the deduplicated union of raw equality partitions attainable with any selected combiner and, for the checkerboard family, any effective selected head group, including all admissible shared pre-twists (the arbitrary integer-polynomial twist family in the linked research). A raw equality partition groups cells by exact combiner output before any post-modulus or post-operation. Include the canonical tail partition when Tail is effective, independently of the combiner selection. If only Tail is effective, use that partition alone. Give each distinct partition weight one regardless of how many combiners, powers, or twists realize it, and assign distinct uniform levels without replacement from a grid of $2^{53}$ positions, as in the [pooled combiner research](../research/theory/2026-11-15-sampler-comparison/report.md#uniform-unions-and-nonmerging-orders) and [spacing rules](../research/theory/2026-11-15-sampler-comparison/report.md#spacing-and-limits).
   - Regenerates the pattern from the channel seeds or loads the saved pattern-style-specific advanced-customized pattern if the effective combiner selection is changed.
3. "Pre-power groups". Only shows up for "Checkerboard even pre-powers".
   - Use the domain-dependent power groups from the [checkerboard sampler research](../research/theory/2026-11-15-sampler-comparison/report.md#scope-and-groups). For the sampler's checkerboard-opposite domain side $N$, the head consists of positive even pre-powers $q<\log_2 N+\nu_2(q)$, grouped by relative depth $d=q-\nu_2(q)-2$. The remaining even pre-powers form the erased-branch tail. List head groups in increasing relative depth, labelled by their pre-powers (e.g. "Pre 2", "Pre 4", "Pre 6 & 8"), then "Tail". At side 64 these are the four available groups. Determine availability from each component's sampling domain for its tile size and orientation, independently of stretch.
   - Use a multi-select checkbox list with a "Select all" checkbox, following the combiner selection behavior. Show the union of groups available to the applicable selected components, using the usual mixed states and applicability counts for individual groups. "Select all" operates on all currently available groups for each applicable component. An explicitly empty selection isn't a valid pattern style.
   - Identify each head group by its relative depth and the tail by its own stable identity. Remember each component's intended group selection when its sampling domain changes. Use the selected groups that are currently available; if a nonempty intended selection has no available groups, temporarily use the first applicable group and indicate the fallback. Restore the intended selection as its groups become available again. An explicit edit to the group selection starts from the currently effective selection and stores the edited set as the new intended selection.
   - Regenerates the pattern from the channel seeds or loads the saved pattern-style-specific advanced-customized pattern if the effective multi-selection is changed. Remember the selection when switching pattern families.
4. "Pattern orientation". Only shows up for the checkerboard families. See the research [coordinate maps](../research/theory/2026-11-03-combiners-and-order-classes/2026-11-04-combiners-and-order-classes.md#41-exact-sample-maps) and the current [sampling.py](../research/interactive/ruglab/sampling.py) implementation, including doubled-checkerboard-opposite.
   - Options are:
     - "Horizontally doubled".
       - If XOR, use checkerboard-opposite sampling with the orientation so that the doubling stretches horizontally (in the default portrait view).
       - If even pre-powers, use doubled-checkerboard-opposite sampling with the doubling stretching horizontally.
     - "Vertically doubled". Same as previous but stretches vertically instead.
     - "Diagonal". Only available for "Checkerboard XOR (even)" and "Checkerboard even pre-powers".
       - If XOR, use even-odd or odd-even sampling.
       - If even pre-powers, use checkerboard-opposite sampling.
5. "Horizontal stretch". Determines the pixel-perfect stretch level of the pattern.
   - Use an editable integer field with increase and decrease buttons that change the multiplier by one. Allow multipliers from 1 through 16384, with a default of 1. The multiplier applies to the already-oriented pattern, including any intrinsic doubling, and is independent of component dimensions and orientation.
6. "Vertical stretch". Same as horizontal stretch but vertical.
7. "Tile size". A **pattern tile** is a fundamental repeating region of the pattern. Depending on the sampling and orientation it can be rectangular or diamond-shaped. Its **tile size** is the size of the smallest axis-aligned rectangle containing the tile (the least horizontal and vertical periods), in cells before stretching.
   - Expose the **tile shape** to the user with a little rectangle or diamond symbol next to the tile size. This is informative, not independently selectable. The sampling algorithms give each channel the selected least axis periods.
   - Support square power-of-two tile sizes from 1 × 1 cells up to 16384 × 16384 cells (2^14 per axis). Use the same mathematical realization for the same tile size across the available orientations. Do additional mathematical research as needed to make all the sampling methods work for the small domains, including sizes below 8 × 8, and define the applicable pre-power groups for the small-domain extensions. A 1 × 1 tile is just a spatially constant random channel. Where the existing construction cannot attain a requested small tile size, come up with a mathematically natural extension of that sampler, retaining the intended symmetry, exact axis periods, and sampling distribution where possible.
   - For relative tile sizes, use the field's shorter side for the field and the individual band width for the main border and each guard band as the reference dimension. Store the intended ratio of the tile side length to this reference dimension. Calculate the tile side from that ratio and clamp it to the supported range, retaining the intended ratio until the user explicitly edits the tile size. Changing construction dimensions leaves the stretch multipliers unchanged.
   - Compare relative tile sizes by their intended ratios and locked tile sizes by their absolute sizes. When both sizing modes are represented among the selected components, show separate "Tile size (relative)" and "Tile size (absolute)" controls applying to the respective components; when only one is represented, label its control "Tile size".
   - Display the actual tile dimensions before and after stretching, and their ratios to the reference dimension, indicating differences among the applicable selected components. The option labels, including the selected option's label, may change even if the pattern stays the same.
   - Regenerates the pattern from the channel seeds or loads the saved pattern-style-specific advanced-customized pattern if switched.
8. "Lock tile size". Checkbox that locks the absolute tile side length. When switching sizing modes, convert the current actual tile size to the corresponding absolute side length or relative ratio so the pattern does not change.
9. "Symmetry center". No matter the pattern, the pattern phase will be aligned so that it retains exact rectangular symmetry through the exact center of the rug. There are four possible symmetry centers for a rectangular tile.
   - The options are:
     - "Corner". This is the center that's nearest to (0, 0) of the original, pre-sampling coordinates for a rectangular tile.
     - "Tile center". The center of the tile.
     - "Horizontal edge center". The horizontal edge's center as determined after grid sampling.
     - "Vertical edge center". Same as above but vertical edge.
   - For diamond tiles there are only two distinct choices, "Corner" and "Tile center", with the canonical diamond placed consistently relative to the original sampling coordinates. For "Checkerboard XOR (even)" only expose these two choices regardless of the tile shape, as the patterns in this family tend to have approximately square symmetry. For degenerate small tiles there may be even fewer meaningful choices. If the intended symmetry center becomes unavailable when other settings change, remember it and temporarily use the first applicable center in the above order, returning to the intended center when it becomes available again.
   - Again, the pattern is always centered. Therefore we will not have the spatial phase options.

Prevent invalid settings wherever possible. If the pattern style is invalid due to out of range values, an empty applicable combiner selection, or an empty applicable pre-power group selection, show a placeholder error notice for the affected component without unnecessarily hiding the rest of the rug.

There is a further collapsible "Advanced pattern settings" section.

1. "Negate channel". One checkbox per sampled channel, initially unchecked for a new realization. Negate the mathematical channel output before applying its circular value phase. For an anchored mapping, negate the already anchored output, so the anchor continues to evaluate to the channel phase regardless of this setting.
2. "Channel phase". For each sampled channel, let the user view and edit its circular value phase in [0, 1), added after negation with the result taken modulo one. The setting initially shows the phase drawn from that channel seed; editing it replaces that phase for the current realization.
3. "Channel assignment". Use a dropdown with the six permutations of the sampled channels to let the user specify which sampled channel goes to which color channel. Assign the channel values after applying the negation and phase transformations above. Initially use the identity assignment for a new realization. The channel seeds, negation settings, and phases follow the sampled channels when their assignments are changed.

Label each sampled channel by its stable channel number (1, 2, or 3) and the color coordinate currently assigned to it, such as "Channel 1 (Red)" or "Channel 1 (Hue)". When the name differs among selected components, list the applicable color-coordinate names for that sampled channel. Update the names when the assignment or color space changes. Use the usual mixed-state rules for each sampled channel's negation and phase settings.

The advanced customization options remain in place if the pattern style is changed without needing to regenerate the pattern from the channel seeds. When the pattern style is changed requiring regenerating the pattern from the seeds, the advanced customization options are remembered for when the pattern style comes back to the one used to set them. However, the advanced customization options (including any remembered pattern overrides) are reset when generating new channel seeds for that component. Copying or restoring a pattern brings along the corresponding seeds and overrides instead.

##### Color style

Just use the same settings as the legacy app's color settings. However, only keep RGB, HSV, HSL, OKLCH, and lose the "original" and "independent channels" tags. Also remove "Square RGB" (it's covered by gamma; extend the lower end of the gamma range to 0.1) and all of the hue offsets.

Remember the settings for each color space separately for each component, so switching back restores its previous settings. "Color space" and "Color levels" are shared controls across color spaces. Group all other controls separately by the active color spaces represented in the selection, using the usual applicability and mixed-state rules. With only one active color space represented, omit its group heading.

| Color space | Color-space-specific controls                                    |
| ----------- | ---------------------------------------------------------------- |
| RGB         | Red range, green range, blue range, gamma, saturation adjustment |
| HSV         | Saturation range, value range                                    |
| HSL         | Saturation range, lightness range                                |
| OKLCH       | Chroma range, lightness range                                    |

Editing "Color levels" changes the setting in each applicable component's active color space only, leaving its inactive color-space settings intact.

After negation, phase, and channel assignment, map the circular pattern values to the selected color space as in the legacy app: leave hue linear and map each non-circular coordinate using $0.5+0.5\sin(\tau t)$, where $t$ is the assigned pattern value. Hue is circular in [0, 1); non-circular normalized color coordinates have the inclusive range [0, 1]. Apply color-level quantization to these mapped coordinates, before scaling non-circular coordinates to their configured ranges and applying the remaining color adjustments. For $n$ levels, with $n\ge 2$, quantize hue $x$ using `Math.floor(n * x) / n` and non-circular coordinates $x$ using `Math.min(n - 1, Math.floor(n * x)) / (n - 1)`. Bypass quantization when color levels are disabled. Convert normalized RGB coordinates to 8-bit RGB by clamping each coordinate to [0, 1] and using `Math.round(255 * x)`.

##### Restoring saved sections

I want the user to be able to restore individual sections from the saved rug without having to revert the whole rug. Put the restore actions in the respective section headers.

- "Restore saved construction" restores the saved rug construction settings, including any resulting changes to geometry-dependent settings and synchronization of mirrored configurations.
- "Restore saved pattern" restores the pattern and its style for each selected component as it was in the saved rug, including its channel seeds, actual pattern, and remembered overrides. Preserve the saved absolute tile size and stretch. Keep the saved tile size lock setting if the saved tile size can be restored without changing it; otherwise enable "Lock tile size" so that the actual saved pattern is restored.
- "Restore saved color style" restores each selected component's color style as it was in the saved rug.

Each component restore action restores the corresponding stored settings from the saved rug for all selected components or mirrored groups, including settings for components that aren't visible in the saved rug. For a currently mirrored group, restore the saved settings of its source component to the entire group. Each restore is a single undoable editing action, so there's no need for confirmation dialogs.

##### Copying patterns and color styles

The "Copy from…" button opens up a UI to pick a rug and one of its components as the source to copy to all the selected components. For a rug with unsaved changes, default to the draft but include a toggle to copy from the saved rug instead.

The user should also be able to pick guard components whose settings have been retained from other guard constructions, even if they're not currently part of the rug being copied from. E.g. after switching a guard from "Single" to "Triple", the user might want to copy the single band's pattern and color style to the middle band of that same rug slot. Make it clear in the selection UI which components are inactive and which guard construction they belong to. Also let the user pick a visible component by clicking on it in a preview of the rug.

Let the user choose what to copy: "Pattern and color style", "Pattern only", or "Color style only", defaulting to copying both the first time. Remember the last choice for the next time the user opens this UI.

When copying a pattern, copy the channel seeds and all of the pattern style settings, including the mathematical realization and any remembered overrides. Preserve the absolute tile size and stretch even if the destination component is a different size, enabling "Lock tile size" in the destination.

These are copies, so subsequent changes to the source don't change what was copied unless the components are in the same mirrored group.

Copy to all the selected components as a single undoable editing action, even when copying both pattern and color style.

### Pattern generation

There is one generation button always visible at the bottom of the app, alongside the component selector. When all active components are selected, the button reads "New rug". Disable generation when nothing is selected or any component to be regenerated has an invalid pattern style; invalid components outside the selection do not affect generation. For a subset of components, let the label reflect the selection, e.g. "New field pattern", "New border and guard patterns", or "New patterns (4)" when there isn't a concise group name.

Each press generates a fresh master seed and derives three new independent channel seeds for each selected component and mirrored group, preserving their ordinary pattern style settings and color styles and clearing their advanced customization overrides. Generate one pattern for each selected mirrored group using its source component and synchronize the result to all its members. The seed changes are made on top of the current rug slot as unsaved changes. Generating patterns for several selected components is one editing action.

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

Let the user restore a group of patterns to the corresponding selected components, leaving the other components unchanged. Match historical entries to components by their granular identities, irrespective of the mirroring relationships at the time of generation. E.g. an "IG3IO-42" entry remains available in the history of either constituent band after disabling mirroring, and can be restored to either or both bands according to the selection. For a currently mirrored group, a matching historical pattern is restored to the entire group. When multiple historical entries within a generation action match members of the same currently mirrored group, let the user choose between their individual pattern previews directly in the history view before restoring. Default to the entry matching the group's source component if there is one. Make it clear which preview is selected for the group, and allow only one of the conflicting entries to be selected for that group. If there is only one matching entry, use it without requiring a choice. Let the user choose whether to restore just the patterns (default) or also the color styles as they were at the time of generation. As when copying a pattern, preserve the absolute tile size and stretch when restoring a pattern into a differently sized component, enabling "Lock tile size". Restoring a group is one undoable editing action.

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

When loading a workspace, the built-in list always contains the app's current built-in rugs in the order provided by the app. Restore any drafts from the file for the built-ins that are still current. If there are built-in identifiers from the file that are no longer in the current built-in list, treat those rugs as user-saved rugs using their archived definitions and any drafts on top of them. Add them to the user-saved list being loaded using the same deduplication rules as when importing rugs. This way the user still has access to the old built-in rugs as well as the newest ones. If the saved selected slot cannot be recovered, select the first current built-in.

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

Every saved rug and rug draft has an assigned value for every setting, including settings that are hidden or not currently applicable, settings for all guard constructions, and the settings of every pattern family and color space. The values and seeds are assigned when the rug is initialized; pattern realizations can be evaluated as needed. If a save file is missing a selection for a setting, use the first applicable option in the setting's usual UI order for the corresponding configuration. For a multi-select setting use the first applicable option as the selection, using the first supported combiner when combiner selection is inapplicable. For a missing checkbox value use unchecked where valid, and for a missing numeric value use the first valid value in the setting's UI order (the lower bound for a continuous range). Resolve dependent settings in an order that keeps the recovered values valid. Recover missing channel seeds for each independently editable component or mirrored group. For a mirrored group, recover a missing source channel seed from another synchronized member if available. If a seed is still missing and the stored master seed is available, derive it using the stable component identifier (the source's identifier for a mirrored group) and sampled-channel identifier; otherwise generate a fresh seed. Inform the user when recovery required generating fresh seeds. Restore the synchronization of mirrored configurations using their source settings after recovering missing values.

Give the rug slots stable identifiers independent of their names and positions in the lists. Use the browser's random number generator to pick fresh 128-bit seeds. All random derivations from these seeds should use deterministic algorithms implemented by the app. Version both the deterministic random number generation and the sampling algorithms so that saved seeds continue to produce the same patterns across app updates. Derive channel seeds from the master seed using stable component and sampled-channel identifiers. Store each of the three channel seeds explicitly for every component. Use independent random streams within each channel. Store the intended pre-power group selection using stable group identities.

I want saved rugs to continue to give the same patterns when the app gets updated. Account for changes to the save-file schema, sampling algorithms, and rendering/color conversion independently as needed to preserve the saved realizations and their appearance.

The file format should be able to support pattern mappings that are not generated with a seed. To see how this works, consider converting one of the legacy app's save settings into a single-rug workspace in the new app. Each of that rug's component patterns will not be drawn from the new random generation algorithm. That's ok. We will configure a random master seed and derive channel seeds for each component. But then for the compatible pattern style settings in each component, we will calculate the equivalent specifications for that pattern in the new app's language (e.g. converting polynomials to the IID levels) and add that as a saved override for that draw descriptor, in the same way the advanced customization does. Treat these explicit mappings as first-class pattern realizations, even when they can't be obtained by sampling from the chosen seed.

Support the full range of tile sizes without unnecessarily materializing entire pattern tiles. Build on the legacy app's efficient rendering architecture, using implicit or partial tile evaluation where materializing an entire tile would be prohibitively expensive. Carry out any additional mathematical and computational research needed to make the sampling algorithms practical at the larger tile sizes while preserving their intended distributions. Make sure expensive sampling and rendering work doesn't block the UI.
