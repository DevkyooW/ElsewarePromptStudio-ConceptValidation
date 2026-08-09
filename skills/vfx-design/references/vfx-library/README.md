# VFX Reference Library

This directory is an optional, independent image knowledge base. The Seedance2 drama-prompt skill may use it for VFX-related work, but the skill must remain functional when the directory is absent.

## Conditional Discovery

1. For a VFX classification, design, revision, or reference-selection task, check whether `references/vfx-library/` exists relative to the active skill root.
2. If it exists, read this file and `vfx-shot-design-principles.md`, then inspect only the candidate images relevant to the requested effect.
3. If it does not exist, skip library lookup without warning or failure and continue from script, project assets, physical causality, and general VFX rules.
4. Never assume an image is available merely because an index entry names it; verify the file before binding it in a prompt.

## Reference Boundary

- Extract reusable motion, silhouette, material, light, particle, scale, occlusion, and environment-interaction properties.
- Do not copy source characters, creatures, costumes, locations, framing, colors, or narrative identity unless independently required.
- Official project assets and confirmed spatial relationships override every library image.
- Context frames are composition or interaction references, not model sheets.
- Black-background assets are extraction references; their black background must not remain in the final shot.

## Catalog

### Core effect forms

| Asset | Suggested FX family | Reusable properties | Exclude |
|---|---|---|---|
| `assets/core/fx-energy-burst-blue.png` | `{FX:energy-burst}` | bright core, radial streaks, expanding translucent pressure shell | HUD, butterflies, game architecture |
| `assets/core/fx-water-pressure-pattern.png` | `{FX:water-pressure}` | pressure front, compressed water, directional foam network | rulers, analysis overlay |
| `assets/core/fx-hemisphere-barrier-cyan.png` | `{FX:magic-barrier}` | translucent dome, energy veins, refraction, localized impact ripples | digital grid, futuristic platform |
| `assets/core/dark-dragon-purple-fog.png` | `{FX:hostile-fog-aura}` | near-black silhouette, purple backscatter, fog wrapping a large form | source creature identity and anatomy |
| `assets/core/fx-golden-energy-trail.jpg` | `{FX:energy-trail}` | thin filaments, looping residual path, sparkling breakup | logo-like loops, uniform glitter |
| `assets/core/fx-golden-energy-trail-highres.png` | `{FX:energy-trail}` | higher-resolution filament density, black-background extraction | background, fixed symbol, full-frame bloom |
| `assets/core/fx-golden-cloud-lightning-v1.png` | `{FX:intra-cloud-lightning}` | localized cloud illumination, irregular branching, brief afterglow | full-sky exposure and laser-straight bolts |
| `assets/core/fx-golden-dragon-wake-v1.png` | `{FX:high-speed-particle-wake}` | directional sparks, needle filaments, bright-to-dark taper, heat distortion | source creature, flame plume, uniform glitter |

### Teleport and spatial displacement

| Asset | Suggested FX family | Reusable properties | Exclude |
|---|---|---|---|
| `assets/teleport/fx_inplace_lightning_snap_black_v2.png` | `{FX:inplace-lightning-snap}` | compact non-humanoid electrical crease, instantaneous local disappearance | travel path, portal, human silhouette |
| `assets/teleport/fx_dual_speed_lightning_teleport_black_v1.png` | `{FX:speed-lightning-teleport}` | directional high-speed electrical trail and staggered discharge | identity, destination composition |
| `assets/teleport/fx_dual_person_inward_teleport_black_v2.png` | `{FX:inward-teleport}` | inward contraction, paired timing, black-background extraction | fixed body identity and costume |
| `assets/teleport/fx_dual_person_inward_teleport_v1.png` | `{FX:inward-teleport}` | contextual person-to-effect proportion and contraction staging | source characters and setting |

### Atmospheric motion and large-subject interaction

The eight images in `assets/atmosphere-motion/` are contextual references for formation scale, cloud opening or vortex behavior, high-speed dives, water interaction, landing pressure, and subject-to-vehicle scale. Use only the named behavior indicated by each filename. Do not copy creature models, ships, riders, or full compositions.

### Scale and composition

| Asset | Primary use | Reusable properties |
|---|---|---|
| `assets/scale-composition/giant-double-cloud-occlusion.png` | giant embedded in a dense medium | lower-body physical occlusion, two cloud layers, oppressive upper cloud ceiling |
| `assets/scale-composition/giant-energy-standoff-close.png` | close standoff | energy contrast, low-angle scale, foreground/background power relation |
| `assets/scale-composition/giant-energy-standoff-medium.png` | medium standoff | readable attacker-to-giant separation and cloud depth |
| `assets/scale-composition/giant-energy-standoff-scale.png` | extreme size contrast | tiny airborne figure versus giant, scale evidence through negative space |
| `assets/scale-composition/giant-standoff-ultrawide.png` | ultrawide relationship frame | cloud-field depth, off-center confrontation, large empty approach space |

### Materialization texture

| Asset | Suggested FX family | Reusable properties | Exclude |
|---|---|---|---|
| `assets/materialization/lightning-materialization-pattern.png` | `{FX:weapon-materialization}` | contour topology, branching lines, erosion-front reveal, progressive density | source background color, flat printed surface, source composition |

## Selection Output

When reporting or encoding a selected reference, include:

- category and proposed FX tag;
- exact relative asset path;
- usable visual properties;
- elements that must not transfer;
- trigger, propagation, contact, secondary feedback, camera response, sound, and dissipation;
- prompt-ready wording with the `{FX:type}` marker immediately followed by its parenthetical visible description.
