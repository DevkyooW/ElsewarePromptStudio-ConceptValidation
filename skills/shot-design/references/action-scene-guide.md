# Action Scene Storyboard Specification

## Usage Principles

- This file is used for action scene, VFX scene, and physical conflict scene storyboard design.
- Action scene shot rhythm is faster than dialogue scenes, but each shot still requires >= 1.5 seconds (action scene special floor).
- Action scenes also require momentum continuity; the previous action drives the next action.

## Action Decomposition Rules

### Large Action Splitting Principle

A complete physical action is split into 2-3 shots:

| Phase | Shot size | Duration | Notes |
|-------|-----------|----------|-------|
| **Preparation** | Medium/Wide | 1.5-2.5 sec | Action preparation, buildup, intent display |
| **Execution** | Close-up/Extreme close-up | 1-2 sec | Key moment of action execution |
| **Result** | Medium/Close/Reaction | 2-3 sec | Action effect, hit party reaction, bystander reaction |

### Action Splitting Examples

**Example: Table slam**
```
Shot 1 (Preparation): Medium · @CharacterB right hand lifts from table, arm slightly bent building force (1.5 sec)
Shot 2 (Execution): Close-up · Palm slams table, plates vibrate, wine glass wobbles (1 sec)
Shot 3 (Result): Close shot · @CharacterA shoulders shrink, gaze avoids (2 sec)
```

**Example: Divine power blast**
```
Shot 1 (Preparation): Close shot · @CharacterA right hand raises, palm glows with light (1.5 sec)
Shot 2 (Execution): Medium · Light shoots from palm, hits @CharacterB chest (1.5 sec)
Shot 3 (Result): Wide · @CharacterB body launches backward, crashes through wall (2 sec)
Shot 4 (Reaction): Close shot · @CharacterC terrified mouth open, pupils dilated (1.5 sec)
```

### Simple Actions (no splitting needed)

The following actions usually require only 1 shot:
- Turning head, nodding, shaking head
- Picking up cup, putting down cup, picking up food
- Sighing, deep breathing
- Finger tapping table, rotating ring
- Blinking, mouth corner changes

## Slow-Motion Usage Rules

### Applicable Scenarios

| Scenario | Slow-motion multiplier | Notes |
|----------|----------------------|-------|
| **Key action climax** | 2-4x | Fist impact moment, bullet flying past |
| **Emotional burst moment** | 2-3x | Tear sliding, wine glass shattering |
| **Divine power release** | 2-4x | Lightning striking, divine glow expanding |
| **Face-slap revelation** | 2-3x | Identity proof display, key character entrance |
| **Transition bridge** | 2x | Prop glowing, light pillar appearing |

### Slow-Motion Shot Writing Rules

Slow-motion shots must be annotated in camera movement:
- Explicitly write "slow motion" or "slow-motion"
- Annotate slow-motion multiplier (e.g. "2x slow motion")
- Slow-motion shot's normal duration / multiplier = actual screen duration
  - Example: 3-second shot at 2x slow motion, actual filming time is 1.5 seconds

### Slow-Motion Prohibited Zones

- Do not apply slow motion to entire batch, only to single shot or action moment
- Do not apply slow motion to static dialogue
- Do not apply slow motion to environment empty shots
- Slow-motion shots must not exceed 5 seconds (even after slow motion, screen duration must not exceed 5 seconds)

## Action-Reaction Pairing Rules

### Basic Pairing Pattern

```
Action shot (A applies force) -> Result shot (B receives force) -> Reaction shot (bystander)
```

### Pairing Duration Reference

| Action type | Action shot | Result shot | Reaction shot | Total duration |
|-------------|-------------|-------------|---------------|----------------|
| **Light action** (push, shoulder tap) | 1.5-2 sec | 1.5-2 sec | 2 sec | 5-6 sec |
| **Medium action** (table slam, cup throw) | 1-1.5 sec | 1.5-2 sec | 2-3 sec | 4.5-6.5 sec |
| **Heavy action** (slap, push down) | 1-1.5 sec | 1.5-2 sec | 2-3 sec | 4.5-6.5 sec |
| **Supernatural action** (divine power, lightning) | 1.5-2 sec | 2-3 sec | 2-3 sec | 5.5-8 sec |

### Reaction Shot Priority

1. **Direct receiver**'s reaction (mandatory)
2. **Closest relationship**'s reaction (e.g. mother seeing son hit)
3. **Higher power position**'s reaction (e.g. clan leader seeing conflict)
4. **Bystander group**'s wide reaction (if needed)

## VFX Shot Annotation Rules

### VFX Elements Requiring Annotation

| VFX type | Annotation method | Example |
|----------|-------------------|---------|
| **Lightning** | `{FX:lightning}` | Lightning strikes from sky `{FX:lightning}` |
| **Divine glow** | `{FX:divine-glow}` | Palm glows with golden light `{FX:divine-glow}` |
| **Light pillar/beam** | `{FX:light-beam}` | Light pillar descends from sky `{FX:light-beam}` |
| **Hologram** | `{FX:hologram}` | Prop projects holographic image `{FX:hologram}` |
| **Time freeze** | `{FX:time-freeze}` | Raindrops frozen in mid-air `{FX:time-freeze}` |
| **Bullet float** | `{FX:bullet-float}` | Bullet stops in mid-air `{FX:bullet-float}` |
| **Disintegration** | `{FX:disintegration}` | Person turns to ash `{FX:disintegration}` |
| **Shockwave** | `{FX:shockwave}` | Person blasted into wall `{FX:shockwave}` |

### Annotation Position

- VFX elements annotated with `{FX:type}` in **visual content**
- Annotate VFX impact on camera movement in **camera movement** (e.g. "camera slightly shakes when lightning strikes")
- Annotate VFX accompanying sound effects in **expression/sound** (e.g. "low-frequency thunder")

## Action Scene Shot Rhythm

### Rhythm Reference Table

| Scene type | Average shot duration | Shot cut frequency | Movement energy level |
|------------|----------------------|-------------------|----------------------|
| **Dialogue scene** | 3-4 sec | Medium | Micro-movement primary |
| **Tense confrontation** | 2.5-3.5 sec | Medium-fast | Micro-movement + normal movement |
| **Physical conflict** | 1.5-2.5 sec | Fast | Normal movement + rhythmic movement |
| **Supernatural combat** | 2-3 sec | Medium-fast | Rhythmic movement + complex movement |
| **Chase scene** | 1.5-2.5 sec | Fast | Fast tracking + rhythmic movement |

### Action Scene Momentum Chain

Action scene momentum chains are tighter than dialogue scenes:

```
Dialogue scene: A action ends -> (pause) -> B action begins
Action scene: A action ends -> B action immediately begins (tighter causality)
```

- In action scenes, the **last frame** of the previous shot must have causal relationship with the **first frame** of the next shot
- Example: Fist swing last frame -> Face being hit first frame

## High-Energy Action Coverage

### Coverage Ladder

For fast combat, supernatural attacks, weapon reveals, and finishing moves, select shots from this ladder according to dramatic weight:

1. **Relationship shot:** establish attacker, receiver, distance, scale, attack axis, and environmental medium.
2. **Intent close-up:** show the decision through eyes, breath, mouth, posture, or an emotional turn.
3. **Force-source close-up:** isolate fingers, grip, wrist, foot, shoulder, weapon mechanism, or energy origin.
4. **Force-transfer close-up:** show force passing through wrist, elbow, shoulder, torso, weapon, chain, or another linked structure.
5. **Trajectory shot:** make the travel direction of the body, weapon, projectile, or energy unmistakable.
6. **Contact extreme close-up:** show compression, deformation, sparks, cracks, fluid displacement, or material failure.
7. **Result wide shot:** reveal displacement, scale, debris, environmental response, and the final endpoint.
8. **Reaction close-up:** show the receiver or observer recognizing the changed power relationship.

Not every action needs all eight levels. A medium supernatural attack should normally include source, trajectory, contact, and result. A finishing move should normally include relationship, intent, contact, result, and reaction.

### Fast Camera Coupling

- Rapid tracking, whip pans, lateral moves, weapon-axis moves, and impact pullbacks require a visible action anchor. Name the anchor, path, speed curve, and endpoint.
- Across cuts, transfer at least one continuity carrier: motion direction, sound peak, force vector, gaze, or environmental response.
- Even at high speed, preserve readable identity, grip, silhouette, contact point, and final pose.
- Camera shake must come from impact, pressure, platform motion, or energy discharge. Use a short directional shake at the event, then visibly restabilize.

### Body-to-Weapon Force Chain

- Describe how force travels through fingers, wrist, elbow, shoulder, torso, stance, and weapon rather than writing only the weapon action.
- Recovery must begin from the actual endpoint. A lowered or extended weapon must pull back, recoil, rotate, or re-grip; it must not reset between cuts.
- Track the active hand, grip, weapon orientation, recoil or return path, secondary weapon, and current VFX state across shots.

### Staged Weapon Summoning and Materialization

Build a summoned weapon through readable stages:

1. Gesture and clearly empty or relaxed hand.
2. Remote source response in sky, ground, environment, or surrounding energy.
3. A visible connection between source and hand.
4. A complete energy skeleton that establishes the weapon's full proportions.
5. A directional materialization boundary that converts the energy form into solid material.
6. Grip closure plus a believable arm, wrist, cloth, and posture response to weight.
7. Optional flourish that proves control without obscuring weapon identity.
8. Final pose, target direction, and stable VFX residue.

When a texture image guides materialization, borrow only transferable properties such as topology, branching, erosion fronts, edge behavior, and density. Do not inherit irrelevant background color, flat print appearance, or source composition.

### Environment as Force Evidence

- Wind, cloud, water, dust, smoke, cloth, vegetation, and loose debris should respond after the force reaches them, with plausible delay, direction, deformation, and residual motion.
- Large motion may reshape or scatter a medium without making it transparent. Preserve density and light blocking when the medium remains physically present.
- A body embedded in cloud, dust, water, smoke, or terrain must be hidden by physical overlap, volume, and occlusion. Do not use feathering, fading, or dissolving unless dematerialization is the intended event.

### Dialogue Within Action

- Continuous dialogue audio may cut to a listener reaction, grip, weapon detail, or environmental consequence, then return to the speaker on a meaningful phrase.
- An insert may remain inside one numbered dialogue shot when the narrative unit and audio are continuous.
- When a dismissive reaction provokes violence, show the emotional conversion from disbelief or humiliation into anger, then transfer that tension into grip, posture, weapon, or force release.

### Self-Describing VFX Labels

- Every `{FX:type}` marker must be followed immediately by a concise parenthetical description of its visible form, motion behavior, and primary interaction.
- The visual-content field must still describe the complete trigger, propagation, contact, feedback, and dissipation chain.
- A bare VFX tag is insufficient for a standalone Batch.

## Self-Check Checklist Supplement

- [ ] Are large actions split into preparation -> execution -> result?
- [ ] Is slow motion only used for key action climax moments?
- [ ] Are slow-motion shots annotated with multiplier?
- [ ] Are action-reaction pairs complete (apply force -> receive force -> bystander)?
- [ ] Are VFX elements annotated with `{FX:type}`?
- [ ] Does every VFX marker immediately explain visible form, motion, and interaction in parentheses?
- [ ] Does a major action use enough coverage levels to show source, trajectory, contact, result, and reaction as needed?
- [ ] Do rapid camera moves have a visible action anchor, speed curve, endpoint, and motivated stabilization?
- [ ] Does weapon recovery begin from the previous shot's actual endpoint?
- [ ] Does a staged materialization establish full proportions before solidification and weight response?
- [ ] Does the environment provide directional, delayed evidence of force without unintended transparency or fading?
- [ ] Do action scene shot durations match the rhythm reference table?
- [ ] Is the action scene momentum chain tighter than dialogue scenes?
