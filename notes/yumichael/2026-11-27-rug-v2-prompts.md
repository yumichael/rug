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
