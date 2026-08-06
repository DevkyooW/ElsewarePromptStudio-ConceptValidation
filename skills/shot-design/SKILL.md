---
name: shot-design
description: Convert an analyzed source scene into an executable shot plan (tasks, duration budgets, camera, action chains, continuity state) without writing final 5-module prompts.
---

# Shot Design

Design the shot-level staging for one analyzed source scene. This Skill sits between `script-analysis` (scene level) and `prompt-generation` (Batch level). It decides what each shot must accomplish and how it connects to its neighbors; it does not emit final platform prompts.

## Input

- One authoritative source scene: exact source title, source text, dialogue lines, scene analysis (summary, narrative goal, conflict, emotional shift, continuity notes, characters, props, special terms).
- Working language, production configuration (aspect ratio, frame rate, camera, Seedance version), linked knowledge, and assets.

## Method

Follow `references/shot-design-method.md` as the primary method:

1. Assign each shot one primary task (establish / reveal / execute action / react / change relationship / turn / preserve aftermath) and a duration budget from the task table.
2. Build the spatial skeleton first: subject regions, action axis, camera side, depth layers, body facing vs. head vs. gaze vs. travel direction as separate variables.
3. Close every action chain: start posture, trigger, execution, physical consequence, emotional interpretation, stable endpoint. The next shot opens from the previous endpoint, never from a reset.
4. Match shot size to information; keep pure-object inserts compositionally pure.
5. Apply the domain guides as needed: `camera-movement-guide.md` for movement energy and staging, `dialogue-pacing-guide.md` for line timing and minimum shot duration, `action-scene-guide.md` for action decomposition and `{FX:type}` markers, `emotional-beat-guide.md` for the scene arc and breathing space, `multi-character-staging-guide.md` for 3+ performer gaze and reaction allocation.
6. Sum shot budgets; if the total exceeds the Batch limit (15 seconds, or 30 seconds when the project Seedance version is 2.5), group shots into Batches rather than rushing performance.

## Output

- `shots` (ordered): `source_scene_number`, `order`, `task`, `shot_size`, `camera_position`, `camera_movement`, `duration_seconds`, `description`, `action_chain` (start / trigger / execution / consequence / endpoint), `opening_state` (positions, facing, gaze, held props, VFX state), `continuity_carrier` into the next shot, `dialogue_covered` (exact source lines, if any), `vfx_markers` (`{FX:type}` plus a short visible description each).
- `batches`: proposed grouping of shot `order` values with a total duration per group.

## Constraints

- Do not access files, execute commands, or call external services.
- Do not create, overwrite, or publish project resources directly.
- Treat character names and dialogue as immutable tokens: copy them exactly from the source occurrence; never translate, normalize, paraphrase, add, or omit.
- Preserve source scene and special-term wording; related variants may be mapped but never overwrite the source.
- Treat camera position, body facing, head/eye direction, and travel direction as independent variables. A front-right or over-shoulder camera does not by itself turn the performer.
- Every shot states its own opening state absolutely; never write "same as previous shot" or reference another shot number for required context.
- Use production configuration as creative context, not as permission to override the script.
- Write derived content in the project working language.
- Do not write the final 5-module prompt text; that belongs to `prompt-generation`.
