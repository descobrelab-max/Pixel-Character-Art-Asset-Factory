# Regenerating art

This guide is about the one decision that comes up most often when a
character does not look right: **patch the delivered files, or go back
and regenerate the source art?**

The short answer: regenerate. The rest of this guide explains why, and
gives a repeatable flow for doing it well.

## When this guide applies

- A desk/scene state has the wrong layout: the desk line, monitor, or
  objects sit at the wrong height or in the wrong place.
- A walking direction has the wrong identity, direction, or proportions.
- A state looks right at a glance but wrong next to the other states of
  the same character, or next to the rest of the library.
- A fix was already attempted by editing, cropping, or masking the
  delivered files, and the result still does not match the standard.

The tool itself never regenerates art — generation is layer 1, outside
this package (see [architecture.md](architecture.md)). This guide is
about how to use the pipeline's measurement and comparison tools to
make regeneration converge instead of drifting.

## 1. Never use the defective version as the generation reference

### Why

An image generator anchors on what you show it. If you feed it the
defective version as the reference image and ask for "the same, but
with the desk fixed", the generator treats the defective layout as
part of the identity to preserve. The desk line, the monitor position,
the wrong proportions — all of it comes back, because the model
cannot tell which pixels are the character and which pixels are the
mistake. Each round of "fix it" on top of the broken version entrenches
the error further, and the result drifts away from the library
standard instead of toward it.

### Do this instead

- **Reference a known-good version, never the broken one.** Use a
  character (or a state) that already matches the standard as the
  visual reference — or describe the scene from scratch with the
  standard's geometry in the prompt.
- **Reference the standard, not the defect.** If the library has a
  reference character whose desk matches the standard, point the
  generator at that desk. State the measurements in the brief
  (desk-line height, monitor top, object positions) instead of
  saying "like this image, but fixed".
- **Keep the defective version out of the reference set.** Do not
  include it in a multi-image prompt, a style reference, or a
  mood board for the regeneration. It is evidence of what went
  wrong, not a starting point.
- **Reuse a good scene directly when you can.** If another
  character's scenery layer is already correct, set
  `scenario_source` in the scene config (see below) and reuse that
  layer instead of generating a new scene at all.

## 2. A local edit is a whole-character change: revalidate every state

### Why

The four scene states share one fixed scenery layer, one geometry,
and one set of measurements. A snapshot edit — cropping one state,
moving one object, patching one corner — changes the relationship
between that state and the other three. The edited state may look
fixed on its own while the desk line, monitor edge, or hand position
no longer agrees with its siblings. The pipeline's stability checks
exist precisely because states drift against each other; an edit that
touches one state without re-measuring the rest hides that drift
instead of fixing it.

### Do this instead

- **After any edit, revalidate all states, not just the edited one.**
  Run `paf validate --character <name>` and read the full
  `validation.json`, including the scene fixed-region stability and
  the monitor top-edge position per state.
- **Measure, don't eyeball, the agreement between states.** Use
  `paf measure --character <name>` to compare the geometry
  landmarks (head top, monitor top, desk line, hand positions)
  across states, and `paf measure --character <name> --reference
  <good-character>` to compare against a character that already
  meets the standard.
- **Treat a single-state fix that breaks another state as a failed
  fix.** If the numbers disagree, the edit is not done — even if the
  edited state looks right in isolation.

## 3. Automated approval is not visual approval

### Why

Automated validation measures dimensions, transparency, frame
distinctness, anchors, and stability. It cannot tell whether a desk
looks right, whether an accessory belongs to the character, or
whether a state matches the library standard. A green validation
report means "the files are technically consistent", not "the art is
correct". The shipped demo character proves the point: one of its
walk sheets passes every automated check while containing a visible
defect in the source art (see [limitations.md](limitations.md) §13).
Every correction round that skips the visual check risks shipping a
technically valid, visibly wrong character.

### Do this instead

- **Inspect every corrected character visually, at real scale and
  enlarged.** Enlarged views expose fringes and edges; real scale
  exposes proportion and layout errors that enlarged views hide.
  Check both — a defect that is invisible at one scale is often
  obvious at the other.
- **Compare before and after side by side.** Use
  `paf compare --character <name> --before <dir> --after <dir>
  --output <file.html>` to see the old and new versions next to
  each other, at enlarged resolution and at real scale, with a diff
  summary. Do not approve a correction from memory; approve it
  from the comparison.
- **Run the visual checklist in [limitations.md](limitations.md)
  §1 after every regeneration.** Automated validation passing is
  necessary but never sufficient — for a first delivery and for a
  correction alike.

## 4. When the generation is born wrong, regenerate — don't compensate with crops and masks

### Why

Cropping, masking, and transplanting pixels from one state into
another can hide a bad generation, but the result is assembled, not
drawn: edges that do not belong together, objects cut mid-shape,
hands floating over a background they were never drawn against,
rectangular seams where a crop ended. These defects are often
invisible in the state that was patched and obvious in the next one,
or invisible enlarged and obvious at real scale. Each compensating
edit adds another seam to maintain, and the next correction has to
work around the previous one's artefacts. The cost of one more
regeneration round is almost always lower than the cost of
maintaining a patched-together character.

### Do this instead

- **Regenerate the states that are wrong, from scratch, against a
  good reference** (see §1). A clean generation has no seams to
  explain and no artefacts to work around.
- **Regenerate all four states when the scene geometry is wrong,
  not just the worst one.** The states share a scene; if the desk
  line is wrong in one, the generation that produced it is suspect
  in all four. Regenerating the set together keeps the states
  consistent with each other.
- **Use cropping and masking only for what they are: a last resort
  for a defect confined to one small, well-bounded area** — and
  then revalidate every state (§2) and inspect the result visually
  (§3) before accepting it. If the patch needs a second patch, stop
  patching and regenerate.
- **Prefer reusing a good scene over patching a bad one.** The
  `scenario_source` scene option reuses the scenery layer
  (`<scene-name>-scenery.png` in `out/<reference>/`) of another
  character instead of building a new one, so a character with a
  good scene never needs a patched one:

```json
"scene": {
  "profile": "desk-scene",
  "name": "desk",
  "file": "desk.png",
  "scenario_source": "reference-character",
  "states": ["working", "thinking", "alert", "celebrating"],
  "cell": [660, 864],
  "sheet_size": [2640, 864],
  "geometry": { "...": "..." }
}
```

The scenery still has to match the character's own geometry —
reusing a scene does not excuse skipping validation and the
visual check.

## Recommended flow

Use this order for every correction, and do not skip a step because
the previous round "looked fine":

```
1. Generate    Regenerate the wrong states from scratch, using a
               known-good character (or state) as the reference —
               never the defective version. State the standard's
               measurements in the brief.
2. Process     paf process --character <name> --validate
3. Validate    paf validate --character <name>
               Read validation.json in full. Trapped transparency
               (holes/gaps inside the scene) is a failure, not a
               cosmetic issue.
4. Measure     paf measure --character <name>
               paf measure --character <name> --reference <good-character>
               Compare the geometry landmarks across states and
               against the standard. Numbers first, eyes second.
5. Inspect     Visual checklist (limitations.md §1), at real scale
               AND enlarged. Automated validation passing is
               necessary, never sufficient.
6. Compare     paf compare --character <name> --before <old-dir> \
                   --after <new-dir> --output <file.html>
               Side by side, enlarged and at real scale, with the
               diff summary. Approve the correction from the
               comparison, not from memory.
7. Deliver     Only now: paf deliverables --character <name>
               and paf overviews. A correction is not delivered
               until steps 3–6 all pass.
```

If any step fails, go back to step 1 — regenerate — rather than
patching the delivered files to make the step pass. A validation
failure fixed by hand-editing a delivered file is a failure hidden,
not a failure fixed; the next run will surface it again.

## Holes and gaps

Transparency trapped inside the scene — a hole or gap where the
background shows through a region that should be solid — is a
validation failure in `validate` and `validate-library`. It is the
kind of defect that patching usually creates (a mask that cut too
deep, a transplant that left a seam) and that regeneration usually
avoids. If validation reports trapped transparency, treat it as
evidence that the scene needs regenerating, not as a prompt to paint
over the hole.
