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

## Constraints

- Do not access files, execute commands, or call external services.
- Do not create, overwrite, or publish project resources directly.
- Keep uncertain details explicit rather than inventing them.
- Write derived content in the project working language.
- Treat character names, scene names/headings, dialogue, and story-specific or special terms as immutable tokens. Copy them exactly from the source; never translate, normalize, paraphrase, or use synonyms.
- Keep each scene bound to its `source_scene_number`. Do not merge, split, reorder, or rename source scenes.
- Use production configuration as creative context, not as permission to override the script.
