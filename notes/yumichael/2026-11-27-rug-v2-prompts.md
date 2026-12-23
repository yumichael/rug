# Rug v2 prompts

Read the v2 app spec and review it, see if I'm missing anything or if it can be improved. I'm also open to rethinking any of the quoted or bolded terminology I came up with.

---

Oh yes: for some of the pattern families, the tile is diamond oriented instead of rectangle. That fact should be exposed to the user. The size of the tile should still be the smallest containing rectangle though.

---

Wait, the symmetry centers must have different names if the tile shape is diamond.

---

~~For edit history, I also forgot to mention, group changes in the exact same UI component. I.e. if I keep adjusting saturation, no matter how many times I adjust it, it only counts as one edit.~~

---

I'm not a big fan of "guard arrangement". I think I would prefer **guard construction**. Do you think that works?

I want an option to change which of the triple style guard bands is the bigger of the three.

Make XOR (even) have only two symmetry centers, because it approximately has square symmetry instead of rectangle symmetry.

Copying patterns and color styles edge cases, some clarifications:

- Copy from a saved rug with unsaved changes: include a toggle button to copy from saved rug instead of current draft.
- Copy a pattern into a differently sized component: yes, preserve, especially noting to use the lock tile size option.

History decision clarifications:

- Deleting a rug with edit-history entries: let's actually put the deletion in the stack so the user can recover deleted rugs as well through undo.

When the user imports rugs from a workspace and the workspace being imported from has a rug slot whose name and saved rug is identical to one already in the current workspace, what should be done depends on whether the workspace being imported from has a draft change at that slot. If there is no draft change in the workspace being imported from, skip importing that slot, even if in the working workspace there is a draft change in that matching slot. If there is a draft on top of that slot in the workspace being imported from, import it, automatically append a name deduplication suffix to the name.

We can change the max tile size to 2^14 to be more conservative.

For PNG export, just always export at the usual 2× cell size.

Request the sampling algorithms to do some work to make all pattern sampling methods work even for overly small cell dimensions, like below 8 × 8 all the way down to 1 × 1.

What do you think?

---

There needs to be an outer and an inner version of "Mirror flanking bands".

---

Forgot to say, let's support reordering rug slots.

---

Wait, if we can reorder built-in rugs, will we save the built-in rug settings in the save files, even if they don't have drafts on them?

---

I think I would prefer to separate the built-ins list from the user-saved list. That way loading an old workspace still lets the user look at the newest built-in rugs. The built-in rugs will only be specified by their permanent identifier in saved files if there is no draft on top of them, taking up less space. The app remembers all past built-in rugs, so loading or importing rugs from an old workspace will populate the saved rugs with the old built-ins, now as user-saved rugs.

---

Great. I like everything you proposed, with my requests on top. Can you make a pull request to edit the spec for the v2 app to include all the things we covered in this chat? I moved the doc to under `docs/`. Try to keep the writing style similar to what's already in the doc (I wrote it by hand). While I say it's a spec, it's not meant to be an airtight behavioral contract; it leaves some choices up to the implementer.

---

Actually, I don't want the built-in rugs to be reorderable.

---

~~About "Give newly available bands sensible default settings if they haven't been configured before." Actually, since all user created rugs branch off of some built-in rug save, this just means that the impl~~

---

"Each of "Field", "Main border", and the various guard bands gets its own section if it's enabled and independently configurable." Let's actually have a placeholder section explaining that the component is locked if it's set as mirroring another component and therefore not independently configurable, just like in the legacy app.

---

"It would also be nice to have ways to reset individual pattern and color settings without having to revert the whole rug." Make this a requirement. Let's discuss how this will work before you edit the PR.

---

I think there should be only two choices for each section. The behaviors in the current PR works perfectly as it is. The only thing I think needs changing is the naming. Can you change the naming so that the expanded scope of the reverts is clear?

---

I don't like how for copying patterns and color styles one has to do it twice if they want to copy both pattern and color style. Suggestions?

---

You have "rug color style", both unquoted and quoted and capitalized. It is confusing to understand what the unquoted "rug color style" is exactly referring to.

---

"it would be nice to be able to do the latter by clicking on the component in a preview of the rug": I just want to note that I want the user to be able to copy from guard components that are not included in the active guard construction. The user might want to do this for example when copying the middle band from the same rug slot's single guard.

---

"Possibly combine the two import actions into a common file picker": Yes, I want them combined.

---

"For a retired built-in, bring it into the user-saved list using its archived definition even if there are no draft changes." only if it either has a draft or it doesn't already appear as an identically defined saved rug among the user-saved list. In other words just treat it as a user-saved rug.

---

"a landscape phone might not actually have enough height for the landscape layout" How is this possible? Doesn't the landscape view demand less vertical space than the portrait view to look good?

---

"Use a deterministic, versioned RNG for the sampling, and generate fresh 128-bit seeds using the browser's random number generator." I don't want to be confused here: you're saying the random value derivations from the seed should be code we write ourselves, and versioned, but the seed picking can come from the browser?

---

**Changes checklist (for me to go through manually only).**

1. Concept of a draft. DONE
2. Missing saved-rug operations. DONE
3. Global color style inheritance. DONE
4. Locking component patterns when using "New rug". DONE
5. Let the user see the source rug and select its individual components visually. DONE
6. Restore pattern only instead of necessitating restoring color style as well. DONE
7. I would not mandate `localStorage` as the underlying persistence mechanism. DONE
8. Provide convenient resets for individual pattern and color settings. DONE
9. Extend supported cell dimensions down to 1 × 1. DONE

---

I merged the PR. We are going to make another PR to decide right now on decisions left to the implementer via e.g. "it would be nice". Before making the PR, let's walk through the decisions we have to make.

---

I agree with all your recommendations, except for these clarifications I want to make:

- "Default settings used by resets" - we'll work on this later.
- "Newly introduced guard bands" - I thought about this, but I think having defaults while also being able to copy from ... explicitly using the UI is better.
- "Component history identifiers" - delay doing this.
- "Exporting a single rug" - don't allow this; I think it will only confuse the user since we require them to choose between this and exporting the whole workspace.
- "Browser storage" - ok we can commit, but note that technologies change, I guess; this choice was decided to be optimal at the time of writing.
- "Large tile evaluation" - can you explain what exactly I have to figure out here? Doesn't the legacy app handle large rug sizes fine?

Discuss.

---

"The user can reorder the rug slots in the user-saved list using drag handles that work with both mouse and touch." I think drag and drop could be inefficient if there are many rug slots. I think additional buttons to move it up and down the list would work well because they the user can keep clicking one of those buttons. What do you think?

---

"the buttons should remain stationary relative to the slot so that the user can repeatedly press them conveniently" you mean relative to the whole display right?

---

You used "It might also be useful". Just ask for it directly. Also put "User-saved rugs can also be renamed and deleted." in a new paragraph.

---

"Group continuous slider changes and" It should be more than just continuous slider changes. Consecutive presses within a button family that controls the same thing should probably be grouped too. Let's discuss this and make this explicitly clear. Go over all possible groups actions in the app.

---

"We'll work out the default settings in a separate design pass." Add a TODO here so we know to come back to it later. Add other TODOs as appropriate as well.

---

"I want to be able to lock individual component patterns with a toggleable lock icon in their section headers" To clarify, I don't want only a lock icon. I want words saying what it does too. I would be careful with the wording here. I think a typical interpretation of what UI needs words mostly works. I would err on the side of that whenever there is space to use words, it's better to use both words and icon.

---

Ok, I merged the PR. Now let's create another PR to specify all the icons we want to use. Before creating the PR, let's walk through and discuss.

---

~~Why are `redo-2` and `undo-2` not mirror images of each other?~~

---

Actually, I thought about it, and I don't think I want icons in general. Since I want both words and icons, icons just end up taking extra space. I would be careful not to state this explicitly though; some icons are so basic and ingrained into people's understanding that they're best left alone, like arrows and the grip symbol for dragging. I would just not explicitly use the word "icon" in the spec. If the implementation doesn't end up doing what I want I can just incrementally update it.

---

Next PR, component history identifiers. Propose them here first and wait for my approval.

---

Ok, now let's do default settings. Here's what I want.

- Field defaults to XOR (even) for square rug, XOR (odd) for non-square rug.
- All border and guards default to XOR (even).
- All components default to horizontally doubled, lowest zoom, tile size fits component exactly.
- All color spaces default to widest ranges for each channel.

Something else I want to add. Right now, I don't think the spec requests to have locking or auto-copying of pattern styles. I originally wanted this because pattern styles manifest very differently depending on the dimensions and structure of the visible surface. However, I can imagine that the user may often want to align, at least partially, the pattern style for at least all of the border and guards. Any idea on how to make this easier for the user?

---

Yes, simultaneous editing.

How about have individual settings either show up as "different" or "unequal" or something if they're not all the same across the selected components?

And how about have the same component editing menu for all the components, but have a dropdown that lets users select using checkboxes which union of components to edit together? The hierarchy could be nested, like this:

- All components
  - Field
  - Border and guards
    - Border
    - Guards
      - Inner guard
        - Inner single guard
        - Inner double guard bands
          - Inner double guard - inner band
          - Inner double guard - outer band
        - Inner triple guard bands
          - Inner triple guard - inner band
          - Inner triple guard - middle band
          - Inner triple guard - outer band
      - Outer guard
        - Outer single guard
        - Outer double guard bands
          - Outer double guard - inner band
          - Outer double guard - outer band
        - Outer triple guard bands
          - Outer triple guard - inner band
          - Outer triple guard - middle band
          - Outer triple guard - outer band

The component list can also change to combine components locked together, e.g. "Inner and outer single guard" or "Inner and outer triple guard - inner and outer band" for the longest example.

And I'm not sure if the global rug color style would still be worth the complication considering the "All components" handles approximately the same function.

I'm also having doubts about whether we need the reset ability at all. Resetting to a constant default may not align with the style that the rug has fallen into, and there aren't that many options to manually change anyway. Just being able to restore to saved might be enough.

---

Do we need "Component pattern lock" if we can just "New pattern" for selected components?

And can you specify how "New pattern history" will work for multi-selected components?

---

Great, all your proposals plus my amendment requests seem fine. Now, are the "New rug" and "New pattern" buttons somewhat mutually redundant? I'm thinking about how to make it easier for the user.

Also, when selecting multiple components, how about settings that only show up for some components due to different dependent settings, like "Pattern orientation" where not all components have checkerboard pattern family?

---

Should we specify that "Mixed" appear in italics?

And should we specify to display the "4 components selected" and "2 of 4 components" info, maybe with hover-over or pressable bubble showing what all the components are?

---

Regarding the hoverover. I think we should be more specific. Where possible, it should list the grouped version of the components if they are all included. But it should display in parenthesis the number of actual granular components inside the group. Also, it should display whether the component or component group is visible or not.

---

"3 visible, 9 not visible". But a mirrored component counts as the same component. So what happens if only one of the mirror-paired components is hidden?

---

Isn't that confusing though? If the user makes the whole pair visible again, it would only show as 1 visible.

---

"If both pre-power families are selected, show the union of their available combiners, indicating the scope of options that are only available to one family." Actually, I think you should treat the two differently optioned combiner sets as different settings altogether.

---

Wait, so how do we expect e.g. the symmetry center to work?

---

"or the component restore actions, only restore selected components that have a corresponding configuration in the saved rug" Actually, we will simply have all saved rugs have assigned selections in all settings, even if hidden or not applicable. We won't have a need for dealing with defaults in this case as well. Although should a save file be corrupted and have no selection for a setting, we can just default to the first applicable selection.

---

Aren't there no more initialization defaults?

---

Remove the TODO. I will manually set built-in rugs using the app itself after it's been built.

---

"Retain these settings when a component is disabled, its guard construction changes, or mirroring is enabled, so that they are available when the user switches back." Actually, should we have this? Why not have the mirror options just force the mirrored components to be edited together, overwriting their individual component settings as usual?

---

"Mirrored components don't get separate entries when their source patterns are generated" Instead of this, why don't we have altogether different tags for when components are mirrored? E.g. Drop the "I" or "O" prefix to mean inner and outer guards are mirrored, and have e.g. "G3IO" for when the inner and outer bands are mirrored.

---

Easy fix for "Mirroring versus relative tile size — important": Only allow mirroring bands if the wider band is the middle band.

Everything else looks good. You think you can make the new PR now?

---

"the source component governs geometry-dependent pattern settings throughout a mirrored group" Aren't all mirrored components that actually get the same pattern going to be identical in geometry now?

---

"When the rug construction or selected rug slot changes, preserve the selected component identities wherever they remain selectable." What's a selectable entity?

---

"When components become mirrored, selecting any member selects the whole group" Didn't we already say combine the components into one item when mirrored?

---

I want to go over the details of the internals of the implementation before generating code. Write your proposals for the save file format and the RNG paths used in a new file `docs/v2-app-internals.md`, in a new PR.

---

Oh, oops. I actually forgot to specify that the v2 app should also expose multi-select option to conditionally sample from a select power group subset. Can you make another PR to address this, which we'll work on first?

---

Just want to check. So relative depth groups pre-powers 6 and 8 together for domain size 64? And how will the UI look like when multiple components each with different tile size?

---

"such as the combiner selection, pre-power group selection and pattern orientation" I prefer always using the Oxford comma.

---

"Treat the multi-selected combiners and the effective multi-selected pre-power groups as separate sets when deriving the draw." What does this sentence mean?

---

Is this sentence even necessary?

---

Merged. Ok, now let's check back with PR #9.

---

Resolve the merge conflict.

---

Oh ok right I forgot the random initial channel phase. Can you add that to the spec in a new PR?

---

No actually the advanced "Channel phase" should be the same setting as the sampled initial phase. This is a simpler model while accomplishing equivalent functionality right?

---

"The two doubled orientations reuse the same mathematical draw" The diagonal one should also use the same draw.

---

**Internals doc review.**

Should the word "guard" appear in the internal label for the guards?

Should stretch allow any integer multiple instead of just multiples of two?

Why do we have camelCase for the keys and kebab-case for the values?

Why not `doubled-horizontal` instead of `horizontal`, and same for vertical?

What does "The geometry resolver maps the requested tile dimensions to supported least-period pairs for the selected family and orientation." mean? In particular what does "least-period pairs" mean?

Why `spaces` instead of something like `colorSpaces`? In general I prefer full names that as much as reasonable preserve the full in-app context of what they refer to rather than shortened ones.

"Define a canonical draw descriptor as the following JSON array of fixed-position fields" Why array instead of object?

"Use the compact JSON serialization of this array as the override key." What's the override key?

What's the difference between `pre-power-lookup` and `partition-levels`?

What does "A translated legacy mapping can be encoded in the matching descriptor's `channels` override." mean?

I want to understand "Use the following binary framing to derive a 32-byte key from a 16-byte seed and a path of ASCII string segments:" better.

`uniform53()`: Why do we need a 53-bit thing?

"Anchor the sampled equality-class levels by subtracting the level at the sampler's reference cell modulo the grid modulus, following the research convention." What is the reference cell in the research? I think we should just always (0, 0) in the app. Although I'm not sure if (0, 0) should be before sampling or after.

"Before freezing the version 1 contracts, establish shared Python and JavaScript fixtures" What Python fixtures? The app should use no Python.

If I wanted the app as a single-page HTML file, can the testing specified in the internals doc still be done by code outside that single-page file?

Discuss.

---

~~Why do we need `partition-levels` right now? Aren't all the partition level samplers using the same~~

Regarding the RNG binary framing diagram. You used "Master seed" in the diagram, but I think you mean just the seed. Because patterns can be resampled independently per component, the component-specific seed has to be used.

Why do we need a reference cell to anchor at all? XOR gets anchored at post-sampled (0, 0) by having no constant term. Equality level ones don't need sampling: their canonical identity is just expressible as a set of grouped coordinates.

---

Why `initialMasterSeed` instead of `masterSeed`?

"Scope the collection to `patternSeed` and `rngVersion`, and discard it when that scope changes." What's the context for the scoping, and what does discarding it mean?

---

Merged. Can you give a comprehensive review of the v2 app docs?

---

As it happens to be, the tiling should not need more specifications to have a natural correct interpretation. It's constrained by the three orientations keying off of the same basic pattern when the tile size is the same, and by the tile size being made to be the smallest axis-aligned period lengths. Double check this.

The research also guarantees fundamental tile shape, I think. I won't get into it, but some pattern families are guaranteed square (possibly only with rectangular symmetry though), some are guaranteed 4-way symmetric diamond (i.e. rotated square). Double check this too.

Large sampling work is deferred.

We'll ignore floating point accuracy loss; at different channel values with that much closeness, they'll convert to more or less the same color anyway so it won't matter.

I think we should just let the user be responsible for usefully stretching the pattern. I propose just making the stretch an editable integer field with maximum 2^14, also with increase and decrease buttons for easy editing.

"The internals spec leaves the precise rounding and tie-breaking rules to a versioned geometry resolver." What rounding and tie-breaking? I can't think of any such cases in the app.

About "Mixed tile size lock settings"... What does the currently specified behavior do?

"Generating with an invalid pattern style": I would say disable generation if and only if the invalid pattern style component is one of the components being rerolled.

"Undo/redo and saving". Your proposals still sound underspecified. Let's go over this in depth.

"Equivalent override records": Ok, let's go with your suggestions.

"Missing seeds and recovery": Yes, indicate generating fresh seeds as you suggest.

"Versioning": ok, do that.

"Multiple-file partial failures.": Ok, works.

"Color styles" - "Multi-component editing": What are you proposing be shared? Let's review the collection and put it in the behavioral spec.

"Browser persistence": Yes, mention these cases in the testing section of the internals doc.

"Remaining documentation duplication": Ok, apply the fixes.

The rest can be ignored.

---

"The diagonal orientation of Checkerboard XOR (odd) is an exception." I totally forgot about this. Do not allow diagonal orientation for checkerboard XOR (odd).

"Orientation's native stretch" I think it might be less confusing to just considered the doubled dimension's native stretch to be 1.

"That's a simple clamp, not really a rounding problem." How is it a clamp? "The only relevant decision is how to resolve an unavailable intended dimension to a supported one." I think we need to work through this.

"4. Mixed tile size lock settings": Fine; let's do it your way.

"6. Undo/redo and saving — detailed proposal". Sure, it seems fine.

"6.6. Name conflicts during historical restoration". I'm ok with not requiring unique names. Because of this, we should rethink adding the distinction suffix across all existing cases.

We should give the user a way to mass delete rug slots, since they can easily spam click save as new rug (I think). We should also give the user the option to completely reset the workspace (to only built-in rugs, with no draft changes); I guess this action can be not undoable, just like importing a workspace is.

I actually think none of the controls should be shared across the color spaces. It's not really worth the confusion to save the user from needing to just manually sync two controls.

---

Yes, guard widths should be powers of two. For what it means to be fillable, it's not quite one or the other. First, fields are fine no matter what size they are. Then for the border/guards. For them, their overall frame side lengths need to be integer multiples of their width. That's what I meant.

Unified sizing model is fine.

Ok, yes, let's just remove automatically added name suffixes, except for in the pre-filled name for the "Save as new rug" prompt. Do you think this is a good idea?

Mass deletion proposal looks fine. Resetting workspace too.

I actually wanted color levels to be the only shared control between color spaces.

---

- I don't understand this: """The effective group set conditions the same equality-partition union defined under "Combiners"."""
- What does "Keep the exact symmetry alignment for every multiplier." mean?
- In the paragraph with this sentence, "Compare relative tile sizes by their intended ratios and use each component's own reference dimension to calculate its actual tile size.", should this exposition on tile size UI be there or rather consolidated in the tile size section under "Pattern style"?
- "Concurrent tabs cannot silently overwrite newer workspace state with stale snapshots." How would this be implemented? Might it be better to just notice when the user has multiple tabs open on the rug app using the same save location and notify the user only one instance of the app can be open at a time, like how Netflix does for example?

---

Before acting on the following ask, discuss with me on its design and be sure to clarify with me if you have any confusion or hangups about it:

```md
Update the `rug` v2 app specification and accompanying internals specification to incorporate a two-collection model:

- **Workspace**: the user's primary collection of rug slots, including built-in rugs.
- **Rug bundle**: an independently editable collection of rug slots for import, export, sharing, and archival.

Both collections are autosaved in IndexedDB. The bundle is not associated with a particular external file.

Support selecting, editing, saving, renaming, reordering, and deleting rugs in either collection, subject to the existing restrictions on built-in rugs. Support multi-selection and bulk collection-management operations, including selecting all.

Use the following action terminology:

- "Copy to bundle"
- "Copy to workspace"
- "Move to workspace"
- "Replace bundle from file…"
- "Append to bundle from file…"
- "Export bundle to file…"
- "Clear bundle"

When the bundle is empty, change the export button's label to "Export workspace to file…" and export the workspace instead. Use the same `.rugs` file format in both cases. Exporting does not modify either collection.

Copy and move entire rug slots, including their saved configurations and drafts. Copies are independent. Allow built-in rugs to be copied into the bundle as user-saved rug slots. Preserve the existing deduplication and name-conflict handling principles, adapting them to transfers between collections and appending from files.

File imports act exclusively on the bundle. Validate files before applying their contents. Make destructive collection-management operations undoable, and make transfers between collections atomic and undoable as single editing actions.

Integrate the bundle into the existing rug selection, component copying, edit history, generation histories, persistence, and responsive UI specifications. Resolve any resulting inconsistencies, particularly around slot identities, built-in rug handling, and selection state.

These changes naturally mean the user cannot replace the workspace anymore. Also get rid of the "Reset workspace" action; if the user wants to clean up the workspace, they have to go to the multi-select menu and select all user-saved rugs in the workspace and delete them, which remains an undoable action.

Revise the relevant sections in place so that the documents describe a coherent design, rather than presenting the bundle mechanism as an amendment to the previous proposal.
```

---

About "Moving a duplicate": "Suppose the bundle contains a slot that would be skipped according to the deduplication rule.": In this case, still remove the slot from the bundle. No information is lost anyway, so I think it's better to be on the side that cleans up more.

Just curious, do we want to save rug slot IDs in the save files, and keep them as the same when importing?

Answers to your questions:

1. No.
2. Yes.
3. Yes.
4. Yes.
5. Yes.

~~If nothing else, make a new PR to incorporate this into the v2 spec.~~

---

(Note, I probably have to create a fork in the ongoing v2 design chat because I realized I wasn't 100% sure about the two-collection save design, so I'd rather get the other misc changes in first before getting the two-collection change in. The misc changes prompts continue below.)

---

I want to implement these samplers only:

- The established uniform odd post-powers only no-pre-op XOR post-polynomials (I believe this is when the post-polynomials are restricted to have odd-sum coefficients).
- The established uniform even post-powers only no-pre-op XOR post-polynomials (I believe this is when the post-polynomials are restricted to have odd-sum coefficients), with the set of powers in the terms being of the same valuation class.
- Head/tail samplers using the simple and lightning-fast uniform pre-functions with IID levels, at least as it was intended, not necessarily as it is currently implemented if there could potentially be a bug.
- Symmetric polynomials, either centered at 0 or -1/2, sampled using the simple and lightning-fast uniform operand functions with IID levels, fixed at family minimum pre-modulus with no extra pre-bits. At least as it was intended, not necessarily as it is currently implemented if there could potentially be a bug.
  - I also want separate families for the square shaped tile producing conditional samplers and the diamond shaped ones. As I understand, the diamond shaped ones only include just XOR with center -1/2.

Is there a problem due to errors in the research?

---

I forgot to say, I only want integer coefficient polynomials for the symmetric polynomials.

---

Some more misc changes or double-check requests to the spec:

- Don't forget to have clamped border or guard sizes be marked in UI.
- Allow user to negate a channel (i.e. reverse the values) in the advanced customization.
- ~~Allow users to reroll just one channel?~~ No, but at least make each channel's pattern generation be governed by a seed, so the future can potentially support individual channel generation easily.
- Have the UI make it clear which sample channel goes to which color channel (use the actual color channel name).
- Limit the max aspect ratio to the field being 4 times longer than its width, and limit the max field side length in cells to be 4096, at least for the first working v2 version.
- The original code from which the legacy app was based on calculates the color channel values in a funny way: it takes the next float down from 1 in some places. Don't do that. Just do something like `round(255 * x)`, and I think that covers all the cases.
- Don't forget to turn off combiner selection for checkerboard opposite tail, as it's redundant.

Anything not clear?

---

Yes, negate before applying phase. But wait, I just realized, negating the channel values is awkward if the anchor input value to be fixed at output 0 is not 0. Is this a problem?

Wait, I don't like this: `Math.min(n - 1, Math.floor(n * x)) / (n - 1)`. There's a teeny asymmetry biased towards the `x=0` end. Any way around that?

---

Let's just keep the quantization the same for simplicity; just to expand on that, it's not mostly the dyadic values that contribute to landing on the boundaries, because we add a random phase; rather it's select mappings to the color channel's space, e.g. the sinusoidal, that does it.

---

Let's make minimum field dimensions have shorter side 2 cells. Actually, can you tell me how this will interact with logically possible border and guard sizes?

Add a small clarification in the "Channel assignment" item that the color channel mapping follows after the transformations listed above.

"Apply color-level quantization before range mapping and the remaining color adjustments." Doesn't this actually dissolve my concern about the asymmetry between 0 and 1 for the quantization? The values before "range mapping" (I guess that means the map to the color channel's numerical range) are all circular, having canonical range [0, 1), so 1 can always be treated as 0 (not just for hue).

Reading the internals doc, you are still making the mistake of reiterating behavioral expectation in the internals doc, which is supposed to only cover under-the-hood design choices.

"Use the field shape choices and dimension limits in the app spec." What's the point of this sentence in the internals doc? Similarly you say ", with both dimensions at most 4096 cells." in the next sentence, which just repeats the app spec.

Similarly, is this sentence "Derive the clamping indicator and intended and actual cell widths from the stored ratios and resolved geometry." necessary in the internals doc?

Is "The stored combiner set is retained but inapplicable when the effective group set contains only `tail`." necessary in the internals doc?

Also "After applying channel negation, phase, and assignment, use the normalized coordinate ranges, sinusoidal mapping, color-level quantization, and RGB byte rounding specified in the app's color style section. Hue remains circular; the non-circular mapped coordinates and normalized RGB coordinates have inclusive endpoints. Version the conversion pipeline as part of `renderVersion`.".

Is "The channel seeds are stable across changes to draw descriptors or channel assignment." necessary?

Also review Copilot's comments on the PR.

Discuss.

---

Ok just keep minimum short-side field dimension at 8 because it makes selecting aspect ratio easier. But allow border width to go down to 1; this shouldn't cause any (new) problems right?

I'm not sure I understand why it's not good if we bring quantization before color mapping. Can you explain what happens? But otherwise I do like the separate treatment for hue.

---

Let's edit the app v2 spec to include what I want for the pattern families.

I want a separate option for each of these families:

1. The established uniform odd post-powers only no-pre-op XOR post-polynomials (when the post-polynomials are restricted to have odd-sum coefficients). Suggest name for the family; "Opposite-parity XOR (odd)"?
    - Use the same family-specific options as currently specified.
2. The established uniform even post-powers only no-pre-op XOR post-polynomials (when the post-polynomials are restricted to have odd-sum coefficients), with the set of powers in the terms being of the same valuation class. Suggest name for the family; "Opposite-parity XOR (even)"?
    - Use the same family-specific options as currently specified.
3. Head/tail samplers using the simple and lightning-fast uniform pre-functions with IID levels. Suggest name for the family; "Even-pre-power opposite parity"?
    - Use the same family-specific options as currently specified.
4. Symmetric integer-coefficients-only polynomials centered at 0, sampled using the simple and lightning-fast uniform operand functions with IID levels, fixed at family minimum pre-modulus with no extra pre-bits. Suggest name for this family; "Symmetric 0-centered polynomial (square)"?
    - Use similar family-specific combiners selector as the head/tail family (but there are more combiners here).
5. Symmetric integer-coefficients-only polynomials centered at -1/2, sampled using the simple and lightning-fast uniform operand functions with IID levels, fixed at family minimum pre-modulus with no extra pre-bits. But exclude the XOR combiner. Suggest name for this family; "Symmetric -1/2-centered polynomial (square)"?
    - Use similar combiners selector as centered-at-0 family.
6. Same as above but with only XOR combiner, because XOR combiner is special in that its tile shape is diamond instead of square. Suggest name for this family; "Symmetric -1/2-centered polynomial (diamond)"?
    - Do not include a combiner selector.

Add a "Share base pattern" checkbox (default unchecked) in all the families. For the no-pre-op XOR families, this locks each channel to use the same polynomial, but with independently randomly drawn odd multipliers on the whole polynomial. For the other families, which are all equality class samplers, this locks each channel to the same function that generates the equality classes, offering variety between the channels only by independently choosing equality class levels.

We need to specify how the pattern orientations work. Instead of "Diagonal", rename it to something like "Full" (other suggestions?). The reason is for most of the symmetric polynomials, the full orientation has square tiles. For the symmetric polynomials the doubled-full resamplings correspond to the doubled orientation options.

For sticking with the same pattern across different orientations of the tiling, anchor on the number of cells in the full pattern (which doesn't have to be a perfect square). Display it to the user as e.g. $1024^2/2$. Please provide feedback on how this affects UX of knowing exactly what size the reoriented tile takes.

Make the UI show distinction between square and diamond tiles (after considering orientation). I am thinking of using symbols to represent the fundamental tile shape alongside a label of "Tile shape".

- Perfectly symmetric diamond: just a square rotated to make a diamond.
- Perfectly symmetric square (centered at either 0 or -1/2): just a square.
- Horizontally doubled versions: put a horizontal line segment in the middle of the shape, but don't make it reach the edges, just keep it floating in the middle.
- Vertically doubled versions: same as horizontal but with a vertical line segment.
- Square but with rectangle symmetry (just odd-powered no-pre-op XOR): not sure; suggestions?

Lastly, for small tile sizes, the research lab already includes down to 2x2 sizes (which may break the claimed family tile shape, but the "Tile shape" label should flexibly reflect the actual tile shape given the specific degenerate size). Also allow down to 1x1 size. 1x1 size will just have a random phase in each channel.

Discuss these changes.

---

Instead of "Actual dimensions", let's do something like "Bounding square".

"When switching between families with incompatible Full cell counts, the spec selects the nearest supported size, preferring the smaller one on a tie while remembering the intended size." To keep the size the same if we switch and then come back, we'll have to prefer the smaller one one way and the bigger one the other way.

I would prefer a separate shared seed to generate the base pattern for the "Share base pattern".

Discuss, don't edit.

---

~~Are differences between shared-base channels generated by channel seeds? They should be.~~

When citing research lab code, include the commit, because code is subject to change.

"For a head group, choose a pre-power and an applicable checked combiner independently and uniformly": I think choosing the pre-power should be specified to be choosing an applicable checked pre-power.

'''"Symmetric 0-centered polynomial (square)". Sample a shared symmetric integer-coefficient operand polynomial centered at 0, uniformly over distinct modular operand functions of exact period $N$ at the family minimum pre-modulus with zero extra pre-bits. Choose a checked combiner uniformly and condition the proposal on a square tile.''': The symmetric polynomial is not shared if the sharing base pattern is not checked. Also there is no conditioning the proposal on a square tile, because theoretically it's always square for the chosen options in nontrivial sizes, right? Clarify this with me.

Allow stretch multipliers only up to 4096 and allow max full tile cell count to be only 4096^2. So appearances of "16384" should become "4096" in general.

"Where the base pattern is uniquely determined, the shared and independent options have the same mathematical base." I think you can just make the shared base pattern checkbox inapplicable in this case right?

"- For the no-pre-operation XOR families,": in this section about the "Full" orientation, it's only the even-power XOR family, so it's confusing when you use the word "families" here.

`Follow the existing [ruglab small-domain behavior](../research/interactive/tests/test_workbench.py) and [direct function sampler checks](../research/interactive/tests/test_function_samplers.py).` Is really the best reference for this in test code? It's ok if it is, but I just want to make sure.

Reading the internals doc, you are still making the mistake of reiterating behavioral expectation in the internals doc, which is supposed to only cover under-the-hood design choices. Note this separation of concerns down in the internals doc.

In the internals, let's represent the `tileSize` with more details, e.g. adding in addition the intended shape (square or diamond). This is to guard against possible future additions of other tile shapes, which can use the same `fullCellCount` but represent a different shape. Or maybe not. I'm open to possible alternate representations to defend against possible extensions.

"Resolve the intended Full count or the ratio times the square of the resolved reference dimension to the nearest supported Full size on the power-of-two scale." I'm not sure what the point of the paragraph starting with this sentence is in the internals doc.

"For the opposite-parity even pre-powers family, the sampler contract derives the available head groups and tail from the reference side, including the small-domain cases." is this sentence necessary in the internals doc?

"When base sharing is effective, the complete set of explicit and seed-derived channel mappings must respect the shared-base relationship." What does this mean?

"When the base is shared, sample an odd multiplier uniformly for each channel modulo the post-modulus and multiply the anchored polynomial values by it modulo that modulus. At reference side one and for the constant reference-side-two cases, use a zero unphased mapping with no multiplier or level draw." Isn't this just repeating what's in the app spec again?

Discuss.

---

"Reference behavioral requirements in the app spec." Does this mean define behavioral requirements in the app spec, or make references to the app spec when mentioning behavioral requirements?

I think we can skip the `referenceShape`. It's redundant for now, and only begs the question of what happens when it conflicts with the cell count.

"Explicit mappings and sharing" I think it's fine to make base sharing be functionally enforced when checked, and also not become unchecked without the user explicitly unchecking it. So.. I guess the phrasing is fine? I'm not sure. I also didn't think through all the details of overridden explicit pattern specifications.

Review the Copilot comments.

---

"When switching between families with Full square and diamond tiles, preserve the Full reference side by mapping $N^2$ to $N^2/2$ or the reverse. For either sizing mode, resolve the intended Full cell count by choosing the available power of two with the nearest exponent. Break a tie toward the smaller exponent for a Full diamond family and toward the larger exponent for a Full square family." The last two sentences seem like just a more confusing way to say the first sentence. Can you make this clearer?

"""Applying an explicit override preserves the stored "Share base pattern" setting.""" Do we even define what override is referring to? I got confused because I thought it might mean when you copy a pattern from another component. I'm also a little perplexed because I thought I also specified that the app should be able to import some hard coded pattern setting that doesn't come from a seed (is this even recorded here?), and this may or may conflict with the base sharing option. The newest Copilot comments also address this.

Discuss only.

---

**Tile size**. Problem is, $N^2$ square tile, when doubled, takes up bounding square of size $(2N)^2$. So referring to a reference size of $N$ may be confusing. We may need to do something about this in other places. But regarding the original paragraph in question, I like the way the existing first sentence puts it, personally.

The resolution to shared base issue sounds good.

---

I don't like "Full bounding side" either. The side length is not unambiguously defined when the shape is a Full diamond. Can we get away with not using a concept like this one?

---

I'm not sure about "Full" as the term for the undoubled orientation. At least, it may confuse the implementer due to being the same word as the "full" sampling method.

`$1,4,16,\ldots,4096^2$" and "$1,2,8,\ldots,4096^2/2$`: please put the numbers also in factored form, e.g. 1 should be $1^2$ and 2 should be $2^2/2$. Same with the other numbers in this section. But wait. We may not keep these at all. We use the full cell count form in the spec and suggest using it for the user facing interface too, but I think it's probably more confusing than using 1 dimensional sizes. I'm thinking maybe we put a disclaimer early on that we just use the reference side length $N$ to mean the bounding side length at Full orientation, and perhaps spell out exactly what that implies just to avoid any confusion. Then we can just use $N$ directly throughout the rest of the doc. Whereas the user sees the more verbosely communicated characteristics of the tile shape. What do you think?

"For an independent pattern, supply the three channel mappings." What's an "independent pattern"? It's a vague term to use here I think.

"Reject an incompatible imported record with an explanation. Retain the user's chosen sharing setting." What exactly is the sharing setting being retained here?

Also review the Copilot comment(s).
