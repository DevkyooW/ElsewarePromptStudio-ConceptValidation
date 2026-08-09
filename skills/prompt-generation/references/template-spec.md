# Seedance2 Prompt Template Specification

## Output Format Rules

Generated prompts must be in plain text format, directly copyable and pasteable into the Seedance platform without any format parsing.

### Prohibited Format Elements

- No markdown syntax: Do not write **bold**, *italic*, # headings, - lists, | tables |, ```code blocks```, [links](url), or any markdown markers
- No arrow symbols: Do not write →, ←, ↑, ↓, ➜, ➤ or any directional symbols; when expressing action continuation or emotion changes, use commas, periods, or connecting words like "then", "next", "followed by", "settling into"
- No emoji or special symbols: Do not write any emoticons, decorative symbols, or mathematical symbols
- No markdown placeholder markers: Do not write bold asterisks, list dashes, or other format markers

### Prohibited Referential Terms

Each Batch's prompt must be independently complete, usable when copied alone, and must not contain any abbreviation or reference that requires consulting other Batches to understand:

- Do not write "same as above", "same as before", "same as after", "as previously", "as above", "same as last batch", "see above", "see before", "see after", "omitted", "abbreviated" or other referential terms
- Do not write "character description same as Batch 1", "scene same as above", "atmosphere same as above", "cinematography same as before", "color same as above", "sound same as before" or other cross-batch references
- Do not use "..." to omit any part of character descriptions, scene descriptions, or prop descriptions
- Do not use "remaining characters same as above" to merge or omit character entries in base settings
- Each character must have complete identity, appearance, costume, and material written in each Batch's base settings
- Each scene must have complete color tone, style, space, light source, and atmosphere written in each Batch's base settings
- Each prop must have complete material, color, details, and state written in each Batch's base settings

### Preserved Special Markers

The following markers are platform-required placeholders and must retain their original format:

- Image placeholders: {Portrait1}, {Scene1}, {Prop1}, {RefImage_number_description}
- Character tags: @CharacterName
- VFX markers: {FX:type}

Every VFX marker in the final deliverable must be followed immediately by a concise parenthetical plain-language description of its visible form, motion behavior, and primary interaction. The tag supports indexing; the parenthetical text makes the Batch independently generatable. Bare VFX tags are insufficient.

### Output Self-Check Items

After generating prompts each time, confirm item by item:

- Are there any markdown markers (asterisks, hashtags, dash lists, table lines, backticks)?
- Are there any arrow symbols (→, ←, ↑, ↓)?
- Are there any emoji or decorative symbols?
- Are there any referential terms like "same as above", "same as before", "as previously"?
- Can each Batch's five modules be independently copied and used without referencing other Batches?
- Does every `{FX:type}` marker immediately include its visible form, motion behavior, and primary interaction in parentheses?

## Complete Template Structure

```
[Base Settings]
Character A (@CharacterName): (reference image + identity + appearance + costume/material + expression rules)
——
Character reference image binding: (if protagonist is bound to image 1, state that protagonist's face, face shape, brow shape, eye shape, nose shape, mouth shape, facial proportions, and original amateur feel strictly reference {Portrait1}, throughout prohibiting celebrity faces, actor faces, idol faces, influencer faces, public figure faces, and templated refined features)
——
Character B (@CharacterName): (reference image + identity + appearance + special temperament/action characteristics)
——
Key props: (if this segment has important props, write them; if none, write "None")
——
Scene-SceneName: ({SceneN} + location + era style + spatial state + core contrast)
——

[Sound]
Sound design: (whether background music is needed; which diegetic sounds, ambient sounds, and special sounds to preserve)
——

[Atmosphere & Image Quality]
Style core: (medium type + style anchor + scene/era temperament + emotional atmosphere; do not write only a single style label, do not use image quality terms as style)
——
Realism requirements: (credible textures within the current style; live-action writes skin, fabric, metal, rain, and physical lighting; anime writes line stability, clean color blocks, shadow layering, and consistent character proportions; 3D writes model stability, material consistency, and credible lighting; hand-drawn writes brushstrokes, paper, and paint texture consistency)
——
Prohibited directions: (select short words/phrases based on current medium type and visual content; live-action, anime, 3D, and hand-drawn must not cross-apply negative terms; add corresponding constraints based on character, multi-person, reference image, and one-take/POV conditions)
——

[Cinematography & Color]
Aspect ratio/Camera (visual baseline): (aspect ratio + camera/equivalent lens language + lens texture + depth of field + motion blur/visual motion quality; do not write specific shot-by-shot camera movements)
——
Color & tone: (primary color + secondary color + light source + light-dark relationship + saturation/contrast + film/anime/3D texture)
——
Reference style: (maximum 3 references, specifying whether referencing light-color, composition, medium texture, or emotion; do not replicate character faces or specific IP settings)
——

[Storyboard Content]
Shot count: (total number of shots in this segment)
——
Shot 1:
Shot size: (medium shot/wide shot/close-up/over-the-shoulder, etc.)
——
Composition: (subject position + foreground/background relationship)
——
Camera movement: (fixed shots, slow push-in, pull-back, tracking, etc. are allowed as concise terms, but must supplement with movement type + subject anchor + spatial anchor + movement path/fixed method + speed curve + shot endpoint; complex movements write clear stage actions)
——
Visual content: (write according to shot type; single shot/one-take/long take writes continuous perspective + continuous action chain + final visual endpoint, without mechanically marking start/process/result; POV must specify first-person perspective owner; multi-shot writes character/subject position, visible actions, gaze direction, body center of gravity, hand/prop interaction, spatial/lighting changes, action cutoff point, and visual endpoint; very short shots, close-ups, reaction shots, and transition shots may only write key actions or key visual states)
——
Expression/Sound: (first judge emotion intensity, then write emotion change chain; based on shot needs, select key details from gaze, eyelids/pupils, mouth corners/lips, facial muscles, breathing/swallowing/voice, head micro-movements, and final emotional endpoint; not required to write every item)
——
```

## Field Writing Rules

### Base Settings
- Multiple main characters follow the order Character A (@Name):, Character B (@Name):, Character C (@Name):, Character D (@Name):, Character E (@Name):; beyond five continue alphabetically, each as a separate entry
- Character reference image binding is written only once per Batch, placed after the protagonist entry
- Scene descriptions follow: color tone/style → spatial type → structure → light source → atmosphere
- Key props only list props that appear in the current segment and affect the narrative

### Prohibited Directions
- Base items (always written): visual corruption, low resolution blur, subject disappearance, composition chaos, overexposure, underexposure, noise, compression artifacts
- With characters add: limb deformity, extra limbs, finger anomalies, facial feature misalignment, body proportion imbalance, face change, ID drift; with protagonist or character reference images add celebrity face, influencer face, template face, excessive beautification, face shape change, facial proportion change
- With multiple people add: character identity confusion, face swap, costume swap, character relationship misalignment
- With reference image placeholders add: reference image drift, hairstyle drift, costume drift, feature drift
- With one-take/POV add: unjustified cuts, perspective jumps, character position teleportation, spatial structure discontinuity

### Cinematography & Color
- Aspect ratio/Camera (visual baseline) writes the unified visual baseline for the entire piece, including aspect ratio, camera or equivalent lens language, lens texture, depth of field, motion blur, and visual motion quality; do not write specific shot-by-shot push-in, orbit, or tracking — specific camera movements go in the storyboard's camera movement field
- Live-action may write 2.39:1 Cinemascope, ARRI Alexa 35/65, ARRI Signature Prime/Prime DNA, etc.; anime, 3D, and hand-drawn may write equivalent lens language, not requiring live-action cameras
- Color & tone includes: primary color, secondary color, light source, light-dark relationship, saturation/contrast, film/anime/3D texture; it only handles the specific light-color system, does not redefine style core
- Reference style limited to 3 maximum, specifying whether referencing light-color, composition, medium texture, or emotion; do not list work names bare, do not replicate character faces or specific IP settings

### Storyboard Content
- Each shot contains 5 fields: shot size, composition, camera movement, visual content, expression/sound
- Shot size uses: extreme wide/wide/medium/close-up/extreme close-up/over-the-shoulder/POV, etc.
- Camera movement priority judgment: user explicit request > storyboard script specification > shot task > subject action > emotional rhythm > narrative intent > scene spatial constraints > style atmosphere > stability constraints; do not mechanically apply a movement just because it looks advanced
- When user has not specified camera movement, select movement energy level based on shot task, subject action, emotional rhythm, and spatial relationships; when there is no clear shot task, use fixed position, slight slow push-in, or slight pan as fallback movements, but must supplement with subject anchor, spatial anchor, path/fixed method, speed curve, and shot endpoint
- Complex movements are not automatically downgraded; when user explicitly requests high-risk/complex movements, prioritize preserving creative intent, and supplement with subject anchor, spatial anchor, stage actions, speed curve, and final endpoint
- Optical/VFX content is only used as shot effects or special visual supplements, not as default camera movements, and must not be mixed or stacked with normal movements
- Visual content writing by shot type: single shot/one-take/long take writes continuous perspective, continuous action chain, and final visual endpoint, without mechanically marking "start/process/result"; POV must specify whose first-person perspective, may write perspective height, breathing-style slight shake, hand/sleeve/body edge and gaze direction, and must not describe seeing one's own complete front face or complete body without basis, unless there is a mirror, screen, reflective material, or explicit third-person perspective switch; multi-shot writes character/subject position, visible actions, gaze direction, body center of gravity, hand/prop interaction, spatial/lighting changes, action cutoff point, and visual endpoint; very short shots, close-ups, reaction shots, and transition shots may only write key actions or key visual states
- Visual content final output must not write "this shot is responsible for", "used to express", "let the audience discover", "express character's inner feelings" or other analytical sentences; these can only serve as internal judgment, not entering the prompt text
- Camera movement and visual content must share the same subject anchor, spatial direction, rhythm, and final endpoint; camera movement writes how the camera sees, visual content writes how people, objects, space, and lighting are staged within the frame
- Protagonist must maintain facial structure and identifying features consistent with {Portrait1} after turning head, side face, looking down, looking up, walking, speaking, and shot switches; face change, ID drift, facial proportion change, or face shape change are not allowed
- Expression/Sound: first judge emotion intensity, then write emotion change chain; based on shot needs, select key details from gaze, eyelids/pupils, mouth corners/lips, facial muscles, breathing/swallowing/voice, head micro-movements, and final emotional endpoint; not required to write every item

## Reference Case Summary

The reference case summary illustrates a narrative arc from a realistic office scene to a surreal space, containing:
- 6 shots of complete development
- Character @YangJianshen's multi-scene costume consistency
- Scene progression from minimalist office → white corridor → mysterious space
- Sound layering from City Pop → heartbeat → voice
- Color transition from cold tone → warm golden light
- Camera movements from slow push-in → low-angle → close-up pan → over-shoulder tracking → fixed close-up → subjective POV

## Image Reference Placeholder Rules

- Character asset images: {Portrait1}, {Portrait2}...
- Scene asset images: {Scene1}, {Scene2}...
- Prop asset images: {Prop1}, {Prop2}...
- Reference images (user-provided additional): {RefImage_number_description}, e.g. {RefImage_Image1_KaleidoscopeAbyss}
- Do not write scene asset images as {PortraitN}; do not write character images as {SceneN}; do not write core prop asset images as generic reference images
- If the current model cannot read images, preserve placeholders and describe visual features in text
