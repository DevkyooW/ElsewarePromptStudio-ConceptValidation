# VFX Shot Design Principles

## Purpose and Priority

Use this document to convert VFX references into executable shot behavior. It does not replace official model sheets, project settings, or confirmed staging.

Resolve conflicts in this order:

1. the user's latest explicit instruction;
2. current project settings and official character, creature, prop, costume, and scene assets;
3. confirmed scale and spatial relationships;
4. physical causality;
5. shot task and performer behavior;
6. reusable behavior from a VFX reference;
7. decorative color, particles, and surface detail.

A reference must never change identity, anatomy, costume, position, scale, action direction, weather continuity, or project style merely to match its source image.

## VFX Shot Tasks

Assign one primary task:

- foreshadow through sound, cloud illumination, particles, or environmental anomaly;
- reveal a subject, scale relationship, or magical state;
- apply force through energy, pressure, impact, heat, wind, or displacement;
- show the physical and emotional result;
- create a transition through flash, occlusion, spray, smoke, or speed trail;
- preserve aftermath through residual particles, refraction, echo, turbulence, or recovery.

Split the shot or define staged attention transfer if it attempts to foreshadow, reveal, strike, and capture reaction simultaneously.

## Complete Causality Chain

Every effect must define:

1. **Trigger:** gesture, impact, discharge, wing or limb motion, environmental change, or spatial event.
2. **Initial form:** origin, size, brightness, material, and first readable silhouette.
3. **Propagation:** direction, surface, volume, speed curve, branching, expansion, or contraction.
4. **Contact:** target, compression, refraction, cracking, displacement, penetration, or deflection.
5. **Secondary feedback:** mist, debris, cloth, hair, reflected light, platform motion, and performer reaction.
6. **Camera response:** exposure change, tracking, focus transfer, short directional shake, or no response at long distance.
7. **Sound:** source character, distance, transient, low-frequency body, delay, reflection, and decay.
8. **Dissipation or end state:** fade in intensity, particle death, settling material, persistent residue, or stable energized state.

Do not use unsupported phrases such as “powerful glow” or “huge shockwave” without origin, direction, interaction, and endpoint.

## Separate Physical, Magical, and Natural-Light Layers

### Physical layer

Wind pressure, water displacement, foam, dust, cloud deformation, heat haze, rain, cloth response, debris, platform motion, and low-frequency pressure.

### Magical layer

Energy discharge, teleportation, spatial folding, barriers, spell impacts, supernatural aura, abnormal emission, and persistent particles.

### Natural-light layer

Sunlight, skylight, cloud gaps, reflections, rim light, ambient diffusion, and exposure changes caused by the environment.

These layers may coexist but must remain distinguishable. Natural sunlight near a magical subject is not automatically magical emission; physical water or cloud displacement should not be labeled entirely as magic.

## Reference Decomposition

Extract only the necessary dimensions:

- motion: expansion, contraction, wrap, trail, rebound, pressure, or dissipation;
- silhouette: sphere, dome, fracture, filament, cloud mass, or pressure front;
- material: arc, fog, water, spark, refraction, volumetric light, or energy membrane;
- light: hue, brightness range, edge falloff, duration, and environmental reflection;
- particles: source, size variation, density, direction, speed, depth, and lifetime;
- scale and occlusion: proportion, cropping, depth layers, and medium overlap;
- environmental response: water, cloud, cloth, debris, architecture, and camera.

Explicitly reject source characters, creatures, locations, costumes, full-frame composition, HUD, rulers, game interfaces, futuristic grids, logos, text, watermarks, and incompatible period or style details.

State whether a reference controls behavior, material, lighting, scale, occlusion, or composition. Never write only “refer to this image.”

## Scale and Environmental Feedback

Establish large scale through measurable comparison, deliberate cropping, time required to cross frame, depth separation, environmental displacement, and sound delay. Do not shrink a giant subject to fit the full body.

Environmental feedback follows force with plausible delay:

- pressure first compresses or smooths a surface, then produces turbulent edges;
- impact first displaces volume, then creates spray, debris, rebound, and settling;
- an approaching mass changes wind, pressure, cloth, structures, and camera stability in stages;
- moving curved surfaces carry highlights with them rather than displaying fixed texture.

Dense cloud, fog, smoke, water, or dust hides a body through physical overlap and light blocking, not feathering or transparency. Motion may reshape the medium without making it optically thin.

## Camera Response

Camera behavior follows distance and force:

- distant lightning changes illumination and produces delayed sound, not a near-impact jolt;
- nearby pressure produces one readable low-frequency displacement or short shake;
- platform motion and active camera movement are described separately;
- high-speed tracking preserves the key silhouette while blur follows velocity;
- a passing shockwave becomes visible in air, water, dust, or cloth before the camera reacts.

Continuous random shake does not create weight. Use trigger, acceleration, contact, delay, recoil, and restabilization.

## Light, Material, and Particle Layers

### Light

- Identify source position, affected range, duration, and falloff.
- Preserve internal highlight detail and avoid full-frame clipping.
- Maintain the project's established time, weather, and ambient color.
- Separate stable environmental light from moving material or energy highlights.

### Material

- Electrical arcs have irregular branching, a bright core, and short lifetime.
- Energy membranes have thickness, transparency, edge refraction, and local contact response.
- Water has volume, weight, foam, displacement, and delayed return.
- Fog follows wind, body surfaces, turbulence, and temperature differences.

### Particles

- Define emission source and primary direction.
- Vary size, depth, velocity, density, and lifetime.
- Keep particles denser and brighter near the source, then sparser and dimmer with distance.
- Avoid uniform full-frame glitter.

## Pure-Effect Assets

When generating an effect for later compositing:

- use black or white background and state the intended extraction method;
- exclude people, creatures, vehicles, environments, and humanoid negative space;
- keep the full effect silhouette inside frame;
- define center, direction, edge falloff, and particle lifetime;
- express one primary effect per asset.

Black backgrounds suit Screen or Add workflows; white backgrounds suit luminance extraction or shape study. The source background must not remain in the final shot.

## Independent-Batch Application

Every Batch independently repeats:

- current project style, scene, time, weather, medium, and spatial relationship;
- subject and prop identity, position, pose, grip, and direction;
- verified reference path and the exact dimensions it controls;
- trigger, propagation, contact, feedback, camera response, sound, and end state;
- negative constraints required to prevent identity, scale, style, and composition drift.

Place information in the correct module:

- base settings: project assets, reference binding, weather, palette, and global effect rules;
- composition: effect position, size, depth, occlusion, and subject relationship;
- camera movement: how the camera observes or physically responds;
- visual content: full causal chain with `{FX:type}` followed immediately by a parenthetical visible description;
- expression/sound: performer reaction, transient, pressure, thunder, friction, impact, and audio bridges.

Never rely on another Batch, shot number, or external appendix as required generation context.

## Revision Checklist

- [ ] Does the VFX shot have one primary task?
- [ ] Are trigger, initial form, propagation, contact, feedback, camera response, sound, and end state defined?
- [ ] Does the reference control only stated reusable dimensions?
- [ ] Do official project assets and settings override the reference image?
- [ ] Is scale evidenced through comparison, cropping, depth, environment, and sound?
- [ ] Does camera response match distance and force?
- [ ] Are physical, magical, and natural-light layers distinct?
- [ ] Are light source, range, duration, material, and particle behavior explicit?
- [ ] Do cloud, water, fog, cloth, debris, and camera share one force direction?
- [ ] Is a pure-effect asset free of scene content and background contamination?
- [ ] Is every FX marker self-describing?
- [ ] Can the Batch generate independently while following current project settings?
