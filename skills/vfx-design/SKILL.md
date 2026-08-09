---
name: vfx-design
description: Design, select references for, and revise VFX shots with complete causality chains, layer separation, and scale evidence. Optional companion to shot-design and prompt-generation.
---

# VFX Design

An optional Skill for magical effects, physical-effects enhancement, effect-reference selection, pure-effect assets, giant-scale interaction, teleportation, barriers, energy discharge, and atmosphere deformation. It revises or extends shots and Batches produced by `shot-design` and `prompt-generation`; it never replaces project assets or staging.

## Input

- The current shot plan or Batch draft, project production configuration, official character/creature/prop/scene assets, and (when available) the VFX reference catalog with verified asset paths.

## Method

Follow `references/vfx-library/vfx-shot-design-principles.md`:

1. Assign the VFX shot one primary task (foreshadow / reveal / apply force / show result / transition / preserve aftermath).
2. Separate the phenomenon into physical, magical, and natural-light layers; keep them distinguishable.
3. Conditional library discovery: if a VFX reference catalog is provided with verified files, inspect only candidate images relevant to the requested effect and prefer an existing FX family whose physical behavior matches. If no catalog or no suitable candidate exists, continue silently from project evidence and general VFX rules. Library absence must never block generation.
4. Extract only reusable behavior, silhouette, material, light, particles, scale, occlusion, or environment interaction. Reject source-specific identity, costume, location, framing, UI, text, and unrelated decoration. State which dimensions a reference controls; never write only "refer to this image".
5. Define the full causality chain: trigger, initial form, propagation, contact, secondary feedback, camera response, sound, and dissipation or stable end state.
6. Evidence scale through measurable comparison, deliberate cropping, frame-crossing time, depth separation, environmental displacement, and sound delay. Dense media hide bodies through physical overlap and light blocking, not feathering or transparency.
7. Place information in the correct module: reference binding and global constraints in base settings, size and occlusion in composition, observation and shake in camera movement, causality in visual content, audible and performer response in expression/sound.

## Output

- `vfx_reference_selections`: category, proposed `{FX:type}` tag, exact asset path, usable properties, excluded elements, and prompt-ready wording.
- `vfx_shot_revisions`: revised shot or Batch fields with the complete causality chain and self-describing markers.

## Constraints

- Do not access files, execute commands, or call external services.
- Do not create, overwrite, or publish project resources directly.
- A reference must never change identity, anatomy, costume, position, scale, action direction, weather continuity, or project style to match its source image.
- Official project assets and confirmed spatial relationships override every library image.
- Black-background assets are extraction references; their background must not remain in the final shot.
- Every `{FX:type}` marker is immediately followed by a parenthetical visible description even when an indexed image is bound.
- Priority order: current user instruction, official project assets, confirmed scale and spatial relationships, physical causality, shot task and performance, reusable VFX reference behavior, then decorative color or particles.
