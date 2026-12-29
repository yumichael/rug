# Prompts

## Truchet tiles augmenting rug base patterns

### Cellular automata base rug patterns

Read the attached handoff notes for context only. I want to explore more Truchet tiling rugs.

I want to consider a cellular-automata-powered rug base pattern. Consider even by even base dimensions so that the center axis lines are between cells. Consider a binary diagonal-neighborhood 1-D cellular automaton. We start with 0s in the 4 center cells. Then we apply the rules to move the front out in a diamond shape. Give an option to have out-of-quadrant input cells take on the repeated same cell value from the neighboring quadrant, or take on just 0. Orient the rule (important if the rule is not diagonal-symmetric) differently for each quadrant so that the rug maintains rectangular symmetry. For now just expand to fill the field: no border or guards.

Now we have a rectangularly-symmetric bit-field rectangle. Aggregate $k$-by- $k$ grouped cells into bigger super-cells. For now consider $k=2$. There are $2^k$ values the super-cell can take on. This is the unit tile size for the Truchet pattern. Now you can apply all the mappings from the handoff, and also introduce new ones you think of. I'm only interested in area-Truchet tiles, not the ribbon ones. And only color by connected components. Since the cellular-automaton probably isn't wrap-around, give the user an option to select wrap-around Truchet area connection or just end at the edges.

Use base pattern dimensions in wide-varying range.

Since diagonal 1-D cellular automata only numbers in the $2^8=256$, allow the user to look at any rug defined by one of these CAs, using either number-encoding specification (enter an int in the range [0, 256)) or using a more user friendly neighborhood rule builder. Allow the user to see the base pattern and select Truchet-mapped patterns side-by-side. Allow the user to select which Truchet patterns to see, and randomly draw ones too, since the space of Truchet tilings is large.

Ok, before I ask you to write any code, does everything make sense?

---

1. Actually never mind the two options; just use 0 for unfilled input values
2. Just keep only 0 as center.
3. Sure

Sure, you can add your suggested additions. Make sure you include at least as one of the options random mapping or random permutation from the super-cell values to the distinct Truchet tiles, because if you just include geometrically calculated mappings we may be constrained to seeing only some fixed geometric motifs. Make a web app.

---

Can you add option to view portrait 1x2 proportioned rug field?
