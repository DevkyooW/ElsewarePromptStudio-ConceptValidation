# Integrated Shot Design Method

## Purpose

Use this document to design, audit, and revise narrative, action, ensemble, moving-platform, giant-scale, and VFX shots. The objective is executable staging: every shot needs a clear task, causal action, spatial logic, visual priority, and final state.

Related references:

- `camera-movement-guide.md` selects and structures camera movement.
- `action-scene-guide.md` covers action decomposition, coverage, reactions, and VFX markers.
- `emotional-beat-guide.md` covers emotional curves and breathing space.
- `multi-character-staging-guide.md` covers staging, gaze, and reaction allocation for three or more performers.
- This document combines those rules into a scene-to-shot and shot-to-Batch method.

## 1. Define the Shot Task First

Assign one primary narrative task and, only when necessary, one secondary task:

- establish space, direction, scale, or relationships;
- deliver information or reveal a target;
- complete preparation, execution, or result of an action;
- capture interpretation or reaction;
- change distance, intimacy, hierarchy, or opposition;
- create a turn through sound, gaze, light, prop, or movement;
- preserve aftermath through breath, residual motion, or environment.

Write the task internally in one sentence before choosing shot size or movement. If the task cannot be stated clearly, split or restage the shot. Do not include analytical phrases such as “this shot expresses” in the final prompt.

### Duration Budget

| Task | Typical duration | Requirement |
|---|---:|---|
| Dialogue and relationship performance | 3-5 sec | Complete line, pause, and listener behavior |
| Reaction or emotional turn | 2-3 sec | Visible change, not a static emotion label |
| Blocking or action transition | 2-3 sec | Clear start, path, and endpoint |
| Visual information or insert | 2-3 sec | End after the information becomes readable |
| Action execution | 1.5-2.5 sec | Link to preparation and result coverage |

Add the shot budgets before finalizing a Batch. If the total exceeds the configured Batch limit, split the Batch or remove duplicated information; do not unnaturally accelerate dialogue or performance.

## 2. Build the Scene Skeleton

### Spatial Skeleton

Before designing shots, define:

- the region or platform occupied by each subject;
- the camera side and current action axis;
- foreground, middle ground, background, and screen-left/right content;
- actual body facing, head direction, gaze target, and travel direction;
- force direction, prop orientation, entrances, exits, and off-screen presence;
- relationships that must remain stable across later shots.

For vehicles, vessels, airborne platforms, or unstable ground, separate active camera movement from passive platform motion. A camera fixed to a moving platform has no active move, but the image still rolls, pitches, rises, falls, or vibrates with that platform.

### Batch State Block

Each Batch must independently state:

- actual positions and depth layers of all important subjects;
- body facing, face direction, gaze target, and movement direction;
- relationships to architecture, terrain, props, vehicles, and other performers;
- held objects, grip, costume, damage, posture, and VFX state at the opening;
- whether absent characters remain off screen or are fully excluded;
- final positions, pose endpoints, prop orientation, gaze, and residual motion.

Cross-Batch continuity is created by restating the resulting state, never by assuming that a generator remembers the previous Batch.

### Emotional Skeleton

Use a four-stage curve when appropriate:

1. stable, ordinary, or suppressed state;
2. anomaly entering or pressure accumulating;
3. event, revelation, or emotional release;
4. reaction, relationship change, or aftermath.

Shot size and camera energy follow the curve. Establish order with wider and calmer shots, accumulate pressure through gaze, sound, partial reveals, or restrained pushes, use decisive movement at the turn, and let the final action genuinely settle before ending.

### Information Order

A reliable discovery chain is:

sound arrives, performer notices, gaze changes, camera follows, target is revealed, result is confirmed.

Do not reveal the answer before the performer notices unless the story intentionally gives the audience prior knowledge.

## 3. Close Every Action Chain

### Within One Shot

A continuous shot should define:

1. starting posture, gaze, held objects, and force state;
2. trigger from sound, another action, light, external force, or decision;
3. ordered execution and force transfer;
4. physical consequence for body, prop, and environment;
5. emotional interpretation or confirmation;
6. final framing and stable endpoint.

### Across Cuts

Large actions normally use preparation, execution, result, and reaction coverage. Preserve continuity with at least one carrier: motion direction, sound peak, force vector, gaze, occlusion, light pulse, or spatial anchor. The next shot begins from the state produced by the previous shot, not from a reset.

### Force and Recovery

Define where force begins, how it moves through body or object, who loses balance first, how the environment responds with delay, and what recoil or residual motion remains. Weight comes from preparation, acceleration, contact, delay, deformation, and recovery—not from indiscriminate camera shake.

Track active hand, grip, wrist and shoulder orientation, weapon direction, secondary prop, recoil, return path, costume response, and VFX intensity. A weapon lowered or extended in one shot must recover from that actual endpoint in the next.

## 4. Write Complex Camera Moves in Stages

Each stage should contain one primary camera move and at most one supporting move. State:

- subject anchor;
- spatial anchor;
- camera path;
- start, acceleration, deceleration, and stop;
- reason and moment for transferring attention;
- final shot size, angle, pose, gaze, and spatial relationship.

Camera movement must be triggered by performance, sound, force, gaze, or a narrative task. “More cinematic” is not a sufficient motive.

For rapid tracking, whip pans, lateral moves, or impact pullbacks, keep a visible action anchor, readable direction, and explicit endpoint. Impact shake is short, directional, and followed by restabilization.

## 5. Match Shot Size to Information

- Wide and full shots establish location, scale, blocking, preparation, and group relationships.
- Medium and medium-close shots carry sustained performance, dialogue, and relationship change.
- Close-ups capture judgment, emotional transition, and reaction.
- Extreme close-ups isolate one decisive detail and its direct interaction.

Do not force several extreme shot-size changes into one move without a narrative bridge. Prefer staged transitions or cuts at action peaks, occlusion, sound peaks, direction matches, or light changes.

### Pure-Object Inserts

When the task is pure sky, pure weapon, pure hand, pure eye, or pure contact point, exclude unrelated bodies, characters, and props. The insert may establish movement direction, sound, or an impending tilt, but cut before leaving the pure composition. Continue the same direction, sound peak, or light event in the next local close-up.

At local impact, stabilize on the detail, allow a short directional shake at contact, then restabilize. Do not make one continuous pan perform environment establishment, reveal, contact, and reaction unless continuous viewpoint is itself the task.

## 6. Separate Camera Angle from Performer Orientation

Always treat these as distinct variables:

- camera placement: front, front-left, front-right, profile, rear, high angle, low angle, or over-shoulder;
- body facing and foot placement;
- head orientation and eye target;
- travel direction and screen entry or exit.

A front-right camera does not make the performer turn right. If a turn occurs, describe its trigger and the sequence through eyes, head, shoulders, torso, hips, and feet, then restate the final orientation and screen projection.

For multiple performers, lock their actual positions and the action axis before calculating screen-left/right projection. Moving the camera to the opposite side may reverse screen projection but must not exchange real positions.

### Intentional Axis Crossing and Full Orbits

An explicitly requested full orbit may cross the 180-degree axis if the process remains continuous and traceable:

- lock one stable subject or action anchor;
- preserve camera direction and background parallax;
- name the starting side, path stages, axis-crossing moment, speed curve, and ending side;
- after the orbit, restate actual positions, screen projection, prop direction, and gaze target;
- do not fake a complete orbit with unrelated hard cuts or swap real positions.

## 7. Design Sustainable Performance

Do not stop at an emotion label. For medium, close, and reaction shots, provide a short performance chain:

1. initial emotional and bodily state;
2. information that triggers change;
3. first response through gaze, breath, mouth, hand, or weight shift;
4. attempt to suppress, test, hide, or confirm;
5. final emotion and gaze endpoint.

A performer should be able to sustain the described behavior for the shot duration. Split the shot if it contains several competing emotions or actions.

## 8. Moving Platforms

State the camera-platform relationship:

- fixed mount: camera moves with the platform and does not actively compensate;
- handheld: platform motion plus delayed human correction;
- stabilized follow: low-frequency platform motion remains while high-frequency shake is reduced.

Performers respond through knees, hips, balance, hand support, delayed gestures, and secondary costume or hair movement. State the source, amplitude, frequency, and subject response rather than writing only “camera shakes.”

## 9. Giants, Dense Media, and VFX

### Scale Evidence

Use measurable relationships: body part versus person, vehicle, architecture, terrain, or frame; time required for a body section to cross the image; deliberate off-frame cropping; environmental displacement; low-frequency sound delay; and depth-layer comparison. Do not shrink a giant merely to display the entire body.

### Dense-Medium Occlusion

A body embedded in cloud, fog, smoke, water, dust, snow, or terrain is hidden through physical volume, overlap, and light blocking. Do not feather, fade, dissolve, or make the lower body transparent unless dematerialization is intended. Large movement may reshape the medium without making it transparent.

### Environment as Force Evidence

Cloud, water, fog, dust, cloth, vegetation, and debris respond after force reaches them. Define direction, delay, deformation, scattering, density, and residual motion. Lightning inside cloud should illuminate cloud volume and interact with its depth rather than appearing as a flat overlay.

### VFX Causality

Every effect defines trigger, initial form, propagation, contact, secondary feedback, camera response, sound, and dissipation or stable end state. Every `{FX:type}` marker is immediately followed by a concise parenthetical description of visible form, motion, and primary interaction.

## 10. Dialogue Inside Action

Continuous speaker audio may cut to listener reaction, grip, weapon detail, environment response, or another causal insert, then return on a meaningful phrase. Keep an insert inside one numbered shot when audio and dramatic unit remain continuous.

When a dismissive response provokes violence, show the conversion from disbelief or humiliation into anger, then transfer tension into grip, posture, weapon, or force release.

## 11. Independent-Batch Rule

Every Batch must work without surrounding context. Repeat all information that changes generation:

- character identity, appearance, costume, and performance rules;
- location, time, weather, spatial relationships, and environmental medium;
- prop state, active hand, grip, weapon direction, and opening pose;
- lighting, color, camera system, movement behavior, and sound rules;
- VFX behavior, reference paths, and what each reference is allowed to control;
- final pose, endpoint, and residual state required for continuity.

Top-level project settings do not replace Batch-local declarations when the platform generates Batches independently. Never write “same as before,” “continue the previous shot,” “keep the earlier pose,” or references to another Batch or shot number. Rewrite continuity as an absolute state.

## 12. Revision Priority and Self-Check

Revise in this order:

1. preserve the user's latest explicit intent;
2. repair spatial and action continuity;
3. repair character, prop, and asset consistency;
4. repair shot duration and Batch limits;
5. clarify shot task and attention transfer;
6. refine movement, atmosphere, and decorative detail;
7. synchronize numbering, metadata, VFX tags, and asset references.

Checklist:

- [ ] Does every shot have one clear primary task?
- [ ] Are start, trigger, execution, physical result, emotional result, and endpoint complete?
- [ ] Does the previous endpoint directly cause the next opening state?
- [ ] Are camera angle, body facing, gaze, and travel direction stated separately?
- [ ] Does every active move have an anchor, path, speed curve, motive, and endpoint?
- [ ] Are pure-object inserts compositionally pure?
- [ ] Are intentional orbits traceable and spatially re-established at the end?
- [ ] Is weight supported by mechanics and environmental feedback?
- [ ] Are giant scale and dense-medium occlusion physically evidenced?
- [ ] Does every VFX have a complete causal chain and self-describing marker?
- [ ] Is every Batch complete, absolute, independently copyable, and free of cross-Batch references?
