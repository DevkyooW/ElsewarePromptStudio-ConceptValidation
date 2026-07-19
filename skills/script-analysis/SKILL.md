---
name: script-analysis
description: Break down a project script into production scenes, cinematic shots, and a reusable knowledge base while obeying project language, production configuration, and verbatim source-term fidelity.
---

# Script Analysis

Analyze a project script into production-oriented scenes, shots, and reusable knowledge.

## Input

- Project script, numbered authoritative source-scene map, working language, production configuration, linked knowledge, and assets.

## Output

- `scenes`: `source_scene_number`, exact source scene title, concise summary, and one or more visual shots.
- `knowledge`: characters, settings, props, visual continuity, or story rules explicitly supported by the script.
- `entity_mapping_proposals`: review-only proposals that group exact scene or special-term variants without replacing any source occurrence.

## Constraints

- Do not access files, execute commands, or call external services.
- Do not create, overwrite, or publish project resources directly.
- Keep uncertain details explicit rather than inventing them.
- Write derived content in the project working language.
- Treat character names and dialogue as immutable tokens. Copy them exactly from their source occurrence; never translate, normalize, paraphrase, or use synonyms.
- Preserve every original scene heading/description and story-specific or special-term occurrence. Different source variants may refer to the same entity; propose mappings explicitly, retain all variants, and never rewrite source wording into a canonical label.
- Keep each output scene bound to its `source_scene_number`. You may explain likely continuity between differently worded scene variants, but do not overwrite, reorder, or rename the source occurrences.
- Use production configuration as creative context, not as permission to override the script.
