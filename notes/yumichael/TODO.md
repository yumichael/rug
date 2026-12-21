# TODO

## Hygiene

- [ ] Review GitHub actions linting

## App

- [x] Get rid of "it would be nice".
- [x] Include icon specifications. Or not.
- [x] Component history identifiers.
- [x] Unified components editor.
- [x] ~~Default settings.~~
- [x] Review save file structure.
- [x] Review RNG mechanics.
- [ ] Don't forget to have clamped border or guard sizes be marked in UI.
- [ ] Put patterns same between channels.
- [ ] Allow user to negate a channel.
- [ ] Allow users to reroll just one channel?
- [ ] At least make each channel's pattern generation be governed by a seed, so the future can support individual channel generation easily.
- [ ] Have the UI make it clear which sample channel goes to which color channel (use the actual color channel name abbreviation).
- [ ] How to make the default tile size the next power-of-two up from the long side for field?
- [ ] Next float down only for RGB.
- [ ] Turn off combiner selection for checkerboard opposite tail.
- [ ] Two stages for saved rugs, workspace and bundle.
- [ ] Use the simple uniform pre-functions IID levels generation for head/tail and uniform operand functions IID levels generation for symmetric polynomials.
- [ ] Distinguish diamond vs square tiles; for sticking with the same pattern across different resamplings of the tiling (i.e. doubling horizontally or vertically), anchor on the number of cells in the non-doubled pattern (which doesn't have to be a perfect square). Get feedback on how this affects UX of knowing exactly what size the resampled tile takes.
- [ ] Limit max base pattern cell count to $4096^2$ for now.
- [x] ...
- [ ] Small tile size math.
  - Don't forget to link back research in the spec.
  - Look at the v2 app spec. There is research work needed to be done for small domain size pattern sampling. Can you do the research? Don't forget to link back the research in the spec.
- [ ] Large tile size optimizations.
  - Don't forget to link back research in the spec.
- [ ] Oxford comma.
- [ ] Preview looks bad on web app. Compare with Preview or preview via Google Drive on web or iOS app.
