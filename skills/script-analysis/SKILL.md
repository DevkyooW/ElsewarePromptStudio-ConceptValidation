---
name: script-analysis
description: Break down a project script at scene level and create reusable knowledge without performing shot design.
---

# Script Analysis

Analyze a project script into production-oriented scenes and reusable knowledge. Shot design is a separate downstream Skill.

## Input

- Project script, numbered authoritative source-scene map, working language, production configuration, linked knowledge, and assets.

## Output

- `scenes`: source scene number, exact source title, resolved scene title, continuation link, summary, narrative goal, conflict, emotional shift, continuity notes, characters, props, and special terms.
- `knowledge`: characters, settings, props, visual continuity, or story rules explicitly supported by the script.
- `entity_mapping_proposals`: review-only proposals that group exact scene or special-term variants without replacing any source occurrence.

## Constraints

- Do not access files, execute commands, or call external services.
- Do not create, overwrite, or publish project resources directly.
- Keep uncertain details explicit rather than inventing them.
- Write derived content in the project working language.
- Do not produce shots, camera plans, focal lengths, or shot durations.
- When a scene title says or implies “接上文”, “同上”, “续上”, “continuous”, or an equivalent continuation, preserve that exact source title and look up the preceding source scene to populate the resolved scene title and continuation link.
- Treat character names and dialogue as immutable tokens. Copy them exactly from their source occurrence; never translate, normalize, paraphrase, or use synonyms.
- Preserve every original scene heading/description and story-specific or special-term occurrence. Different source variants may refer to the same entity; propose mappings explicitly, retain all variants, and never rewrite source wording into a canonical label.
- Keep each output scene bound to its `source_scene_number`. You may explain likely continuity between differently worded scene variants, but do not overwrite, reorder, or rename the source occurrences.
- Use production configuration as creative context, not as permission to override the script.
