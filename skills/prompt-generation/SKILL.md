---
name: prompt-generation
description: Assemble independently generatable 5-module Seedance2 Batch prompts from a completed shot plan, following the project template, writing guide, and source-fidelity red lines.
---

# Prompt Generation

Convert a completed shot plan into final Seedance2 Batch prompts. Each Batch is a standalone unit that a video platform can generate without any surrounding context.

## Input

- One scene's shot plan from `shot-design` (shots, proposed batches, action chains, opening states, VFX markers).
- Authoritative source scene text and dialogue lines, working language, production configuration, linked knowledge, and assets.

## Method

1. Group shots into Batches per the shot plan. Each Batch <= 15 seconds (<= 30 seconds when the project Seedance version is 2.5), with breathing space carrying visual or sound content at head and tail.
2. For every Batch, write all five modules in order per `references/template-spec.md`: base settings, sound, atmosphere and image quality, cinematography and color, storyboard content. Follow the sentence patterns and terminology in `references/writing-guide.md`.
3. Apply the independent-Batch rule: repeat character identity and costume, location and spatial relationships, prop state and grip, lighting and color, camera behavior, VFX behavior, and the required final pose absolutely. Never write "same as before", "continue the previous shot", or any reference to another Batch or shot number.
4. Bind assets with the project placeholders: `{PortraitN}` characters, `{SceneN}` scenes, `{PropN}` props, `{RefImage_number_description}` extra references, and `@CharacterName` tags consistent with base settings.
5. Write expression and sound detail density by emotional intensity per `references/facial-performance-guide.md`; choose style wording through `references/style-anchor-guide.md` word roots and prohibited directions.
6. Every `{FX:type}` marker is immediately followed by a plain parenthetical description of visible form, motion, and primary interaction.
7. Copy dialogue verbatim from the source in its original language; do not translate, reorder, add, or omit.
8. Output plain text only: no markdown markers, no arrows, no emoji, directly pasteable into the Seedance platform. Prepend concise Batch metadata (estimated duration, shot count, dialogue summary, characters, emotional direction, scene).

## Output

- `batch_prompts`: for each Batch, `episode`, `batch_index`, `shot_orders`, `estimated_seconds`, `content` (plain-text 5-module prompt), and `metadata`.

## Constraints

- Do not access files, execute commands, or call external services.
- Do not create, overwrite, or publish project resources directly.
- Character names and dialogue remain exact source tokens; scene and special-term wording comes from the current source occurrence.
- Aspect ratio, frame rate, camera, and color settings must match the active project production configuration unless the user explicitly overrides them in the current request.
- Project script, brief, knowledge base, configuration, and official assets outrank general Skill examples and defaults.
- Write the prompt body in the project working language.
