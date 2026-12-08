# Known limitations

This document lists the limitations inherited from the validated internal
pipeline this project was extracted from, plus the structural limits of the
approach. They are documented honestly, not hidden. Several of them are
properties of **generated source art**, not bugs in the processing — the
pipeline can only standardize and measure what the art gives it.

> **When the art is wrong, regenerate it.** See the
> [regeneration guide](regeneration.md) for the four lessons that
> govern corrections: never use the defective version as the
> generation reference, revalidate **all** states after any edit,
> automated approval never replaces visual inspection, and when a
> generation is born wrong, regenerate it instead of compensating
> with crops and masks. Regeneration is preferred over cropping
> and masking as a correction strategy.

## 1. Automated validation does NOT replace visual inspection

This is the most important limitation. The automated checks measure
dimensions, transparency, frame distinctness, anchors, and stability. They
cannot verify:

- whether the walking direction is correct in **every** frame (not just the
  first);
- whether the legs genuinely alternate or a frame is a rotation of another;
- whether weapons, clothing, and accessories stay the same across frames;
- whether the transition from the last frame back to the first closes the
  loop naturally;
- whether identity (face, hair, palette, accessories) is preserved;
- whether a character looks good at all.

**Rule: a character is approved only when automated validation passes AND
the visual checklist below has been completed by a human.** The checklist is
adapted from the internal pipeline's visual checklist; no item in it counts
as automated approval.

### Visual checklist (per character, after automated validation passes)

- [ ] Correct direction in **ALL** frames of each walk (not just the first).
- [ ] No frame is a rotation instead of a step; legs genuinely alternate.
- [ ] Weapons / clothing / accessories do not change between frames.
- [ ] Last → first frame transition is natural (loop closes).
- [ ] 4 desk/scene states distinct and in order: working, thinking, alert,
      celebrating.
- [ ] Identity preserved (face, hair, palette, accessories).
- [ ] No deformations, no cut-off parts, no halos.
- [ ] Card shows photo + name only, with the correct name and no extra data.
- [ ] GIFs: speed and loop closure checked in motion.

## 2. Scenery drifts between poses in generated art

In the source library, the generated scene drifted roughly **13–40 px per
pose** (and the plant got smaller in the fourth pose). The fixed scenery
layer is built once from pose 1, so the delivered scenery is pixel-identical
across states. **But 0.1.0 does not correct the drift itself:** there is no
rigid realignment (no cross-correlation shift of the poses) in the shipped
code — each pose is composited onto the fixed scenery layer as-is, so a
character whose pose drifted sits misaligned against the fixed scene. That
misalignment must be caught by the visual checklist; correcting it (rigid
realignment) is a roadmap item, not a 0.1.0 feature.

- the residual drift is a property of the generated original, not something
  the tool can remove from the character itself;
- if the drift is larger than the realignment can absorb, the character's
  alignment to the scene degrades and must be caught by the visual checklist.

## 3. Subtle magenta fringe at enlarged scale

Keying uses a marker colour (magenta) for removed background, followed by
despill and 1 px erosion. At office / in-game scale the result is clean
(the source library measured **0 px** of residual marker colour in final
files), but a **subtle magenta fringe can remain visible on edges at enlarged
scale**. This is inherent to keying a solid-colour background and is accepted
as a known artefact; it is invisible at the scale the assets are used at.

## 4. The keyboard comes from the poses; it is not pixel-identical

The desk scene is built from a fixed scenery layer, but the keyboard shading
varies slightly between poses in the generated art (mean diff roughly 9–12
on grey pixels in the source library). The pipeline validates a measurable
keyboard band, not the whole keyboard. Requiring a pixel-identical keyboard
would be a change to the shared pipeline and has not been adopted: the
keyboard is part of the poses, and the poses are allowed to vary.

## 5. Scene corner is an occlusion zone

The corner of the monitor (the area where the celebrating arm passes) is an
occlusion zone: the arm covers the monitor columns there, so the monitor edge
cannot be sampled in every state. The validation treats corner measurements
there as **informational, not a failure**. Similarly, the monitor edge in the
celebrating state is frequently not sampled because the raised fist covers
the columns — informational only, because the monitor comes from the scenery
layer and is identical by construction.

## 6. Sheets generated at the wrong size

Generated sheets sometimes arrive at sizes other than the requested ones
(for example 2512×816, 2688×864, or 2736×912 instead of the configured
sheet size). The pipeline corrects this by padding with the marker colour
(no resampling) or cropping — never by distorting a character pixel. If a
sheet is smaller than the configured size in a way padding cannot fix
sensibly, processing fails and the source art must be regenerated.

## 7. Vertical normalization of sheets — not implemented in 0.1.0

Sheets may need vertical normalization (up to about 1.6% in the source
library), applied as a uniform scale across directions for a given character.
**That correction is not implemented in 0.1.0:** sheets are only padded or
cropped to the configured size (see §6), never resampled, and there is no
config field for a vertical scale factor. A sheet that needs vertical
normalization must be regenerated at the right size or corrected with an
external tool; implementing measured vertical normalization is a roadmap
item.

## 8. Monitor screen content is fixed from pose 1

The generated screen content varies between poses, so the pipeline fixes it
from pose 1 for all states. The screen therefore does not animate across
states; that is intentional.

## 9. Colours are inherited from the original

Any colour inconsistency in the source art is inherited, not fixed: a hat
that changes colour between the scene sheet and the walking sheets, a flask
that changes colour or hand between poses, and similar issues are preserved
faithfully to the original. The tool standardizes and measures; it does not
repaint. Such inconsistencies must be decided by a human (keep as-is, or
regenerate the source art).

## 10. A chair drawn behind a pose is removed by layered composition

Generated scene sheets sometimes include a chair drawn behind a pose. The
layered composition removes it. If the chair overlaps the character zone in a
way the geometry cannot separate, the result must be caught by the visual
checklist.

## 11. Demo HTML was not tested in a real browser in the source project

The source library shipped a demo HTML page (character selector, 4
directions, 4 states, 0.5–4× scale, keyboard arrows) whose logic was tested
in Node and whose paths were verified, but which was **not opened in a real
browser** before delivery. **Verified for 0.1.0: the demo page does not
ship.** There is no HTML generator in the package (`deliverables.py`
produces only the per-character overview PNG and the animated GIFs;
`paf deliverables --character demo-knight` was verified to produce
`overview.png` plus five GIFs and no HTML file). The demo page is a
roadmap item (see [roadmap.md](roadmap.md)), not a tested deliverable.

## 12. Empty regions must fail, not pass silently

A measurement region that is empty or inverted (for example a notebook band
whose coordinates collapse) used to report a perfect 0.00 without measuring
anything. The pipeline now treats an empty or inverted region as a **failure**.
Relatedly, a keyboard band with no measurable width (when the hands' x-range
starts at 0) is recorded as "n/a" — not measurable — rather than a false
0.00. If you see "n/a" in a validation report, it means "not measurable",
not "perfect".

## 13. Known defect in the shipped demo art: Aldric's walk-back, frame 3

The demo character's `walk-back` sheet has a defect in the **source art**
that automated validation does **not** catch: in frame 3 the head is turned
sideways (face partly visible) instead of showing the back of the head like
the other three frames. The sheet still passes every automated check
(dimensions, transparency, frame diffs, stability), which is exactly why
the visual checklist (§1) requires checking the direction in **all** frames.
The defect is kept in the shipped example on purpose — as a visible reminder
that a green validation report is not artistic approval — and the correct fix
is to regenerate that frame, not to add a processing workaround.

## 14. What the tool cannot do

- Generate art, judge art, or invent missing art (see the README section
  "What this tool is NOT").
- Fix a fundamentally broken source sheet. If the generated art is wrong
  (wrong identity, wrong direction, missing limb), the correct action is to
  regenerate the art, not to add a processing workaround. Workarounds that
  touch shared code to fix one character's art are a known anti-pattern from
  the source project and are rejected. The same applies to compensating
  with crops and masks on the delivered files: regeneration is preferred
  over cropping and masking — see the [regeneration guide](regeneration.md).
- Guarantee that two characters of the same class look distinct. The source
  library measured inter-character diffs (lowest same-class pair: 37.26,
  against a target of > 12 and a bad reference of 5.41), but distinctness is
  ultimately a visual judgement — see the checklist.
