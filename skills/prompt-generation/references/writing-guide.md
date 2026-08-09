# Seedance2 Prompt Writing Guide

## Output Format General Rules

All templates, examples, and vocabulary in this file are for internal reference and judgment only. The final generated prompt text must follow plain text output rules:

- No markdown syntax (bold asterisks, italic markers, heading hashtags, list dashes, table lines, code blocks)
- No arrow symbols (→, ←, ↑, ↓); use commas, periods, or connecting words like "then", "next", "followed by", "settling into"
- No emoji or decorative symbols
- No referential terms like "same as above", "same as before", "as previously", "omitted"
- Each Batch's five modules must be independently complete, usable when copied alone
- Detailed rules in `references/template-spec.md` "Output Format Rules" section

## Character Description Writing

**Format Template:**
```
Character A (@CharacterName): {PortraitN} [age] [gender], [hairstyle description], [facial description], [gaze/temperament description].
Wearing [inner garment + material], [outer garment + material], lower body [bottoms + material], [accessories], [footwear].
Overall presenting [style summary].
```

**Key Principles:**
- Describe costumes from inner to outer, top to bottom in layers
- Mark material for each garment (cotton/knit/silk/washed denim/leather, etc.)
- Describe colors precisely (write "deep blue/grey-blue" not just "blue")
- Temperament description is the finishing touch, determining performance tone in subsequent storyboards
- Multiple main characters follow `Character A (@Name):`, `Character B (@Name):`, `Character C (@Name):`, `Character D (@Name):`, `Character E (@Name):` in sequence; beyond five continue alphabetically, each as a separate entry

## Face Reference Image Binding & Stability

When the user specifies image 1 as the protagonist's sole character reference, handle with highest priority:

- Protagonist can only reference `{Portrait1}`, must not mix in other character images or auto-replace with templated aesthetics
- Must preserve `{Portrait1}`'s facial features, face shape, brow shape, eye shape, nose shape, mouth shape, facial proportions, and original temperament
- Must preserve original amateur feel; prohibit writing as celebrity face, actor face, idol face, influencer face, public figure face
- Prohibit auto-beautification to idol feel, celebrity feel, high-fashion face, Korean template face, influencer template face
- Prohibit unified refined features, curved brows, elongated face, exaggerated high nose bridge, overly perfect skin, strong celebrity resemblance
- Throughout all shots, maintain facial stability and consistency; turning head, side face, looking down, looking up, walking, speaking must not cause face change, ID drift, face shape change, or facial proportion change
- Explicitly state in generation constraints: character is an original fictional character, can only reference `{Portrait1}`, must not lean toward any real famous person

## Scene Description Writing

**Format Template:**
```
Scene-SceneName: {SceneN} [color tone/style] [space type].
[Spatial structure and layout details].
[Light source description].
[Atmosphere keywords], [atmosphere description].
```

**Key Principles:**
- From overall to local: color tone → space type → structure → light source → atmosphere
- Light source must be specific (cold white light/warm golden/natural scattered light/cone beam)
- Atmosphere uses multiple keywords + summary sentence as double insurance
- Core contrast is the soul of the scene — e.g. "restraint vs indulgence", "order vs chaos"

## Non-Realistic Scene Description

When the scene is surreal/psychedelic/sci-fi space, follow these rules:

- **Geometric structure:** Use terms like "non-Euclidean geometry", "Escher-style impossible perspective", "folding", "twisting"
- **Color description:** Use specific color names — neon purple, electric blue, fluorescent pink, sulfur yellow (not "vivid colors")
- **Light behavior:** Describe how light is twisted/refracted/bent — "light twisted into flowing colored bands", "gravitational lensing effect"
- **Spatial scale:** Mark the scale relationship between character and space — "character tiny as dust", "massive dome pressing down"
- **Material metaphors:** Use concrete metaphors — "like melted glass", "like melted wax", "infinitely refracting like a kaleidoscope"

## Style Atmosphere Word Source & Confirmation

- Style atmosphere words are not applied arbitrarily; source priority: user explicit request > project/asset library settings > scene asset images > storyboard script > reference images > style knowledge base word roots
- During human review stage, first output `[Style & Atmosphere Prompt]` draft for user to confirm style core, realism requirements, color & tone, reference style, and prohibited direction short words
- `[Style & Atmosphere Prompt]` must clearly state the basis for style selection, not just give conclusions
- Before user confirmation, do not expand the style atmosphere draft into complete five modules; when user feedback says style doesn't match, only modify style atmosphere related fields
- After user confirmation, final `[Atmosphere & Image Quality]` and `[Cinematography & Color]` must follow the confirmed style direction, must not arbitrarily switch to other tones or reference styles

## Atmosphere & Image Quality / Cinematography & Color Field Division

- `Style core` is the upper-level aesthetic direction, written as "medium type + style anchor + scene/era temperament + emotional atmosphere"; do not write only a single style label, do not use "hyper-realistic", "cinematic feel" or other image quality terms as style
- `Realism requirements` are credible texture and stability standards within the current style; they must follow the style core and do not default to live action.
- Live-action style realism requirements write skin, fabric, metal, rain, and physical lighting; anime style writes line stability, clean color blocks, shadow layering, and consistent character proportions; 3D writes model stability, material consistency, and credible lighting; hand-drawn writes brushstrokes, paper, and paint texture consistency
- `Prohibited directions` select short words/phrases based on current medium type and visual content; live-action, anime, 3D, and hand-drawn must not cross-apply negative terms; add corresponding constraints based on character, multi-person, reference image, and one-take/POV conditions

## Camera Movement Terminology

When selecting camera movements, supplementing complex movements, or handling high-risk movements, read `references/camera-movement-guide.md`.

| Type | Terminology | Notes |
|------|-------------|-------|
| Basic movement | Fixed position, Push-in (Dolly In), Pull-back (Dolly Out), Pan, Tilt, Boom/Pedestal | Stable, common, low ambiguity |
| Tracking | Over-the-shoulder tracking, Side tracking, Steadicam side tracking, Front backward tracking, Close tracking | Must mark subject anchor and tracking distance |
| Orbit | Slow orbit rotation, Arc orbit | Must mark direction |
| Subjective | POV, Handheld shake, Breathing-style micro-shake | POV must mark perspective owner |
| Special movement | Fast tracking, Extreme pull-back, Throw/spin, Slow-motion tracking | Must mark speed curve, subject anchor, and final endpoint |
| Lens effects/optical | Fisheye micro-distortion, Wide-angle distortion, Barrel distortion, Shallow DOF bokeh, High-speed shutter freeze | Not default camera movement, only use when style, action, or surreal scene explicitly requires |
| Special visual | Speed lines, Gravitational lensing effect, Z-axis float | Not camera movement, only as special visual supplement |

## Camera Movement Decision & Complex Movements

- Camera movement judgment priority: user explicit request > storyboard script specification > shot task > subject action > emotional rhythm > narrative intent > scene spatial constraints > style atmosphere > stability constraints
- `references/camera-movement-guide.md` is not a movement menu, but judgment material for "shot task + emotional rhythm + narrative intent"; do not mechanically apply a movement just because it looks good
- Fixed shots, slow push-in, pull-back, tracking and other concise movement terms are allowed, but must supplement with movement type, subject anchor, spatial anchor, movement path/fixed method, speed curve, and shot endpoint
- Movement energy levels are divided into: fixed shot, micro-movement, normal movement, rhythmic movement, and complex movement; when user has not specified movement, select based on shot task, subject action, emotional rhythm, and spatial relationships; do not default to all slow push-in, and do not apply complex movements for a sense of advancement
- When user has specified movement, prioritize preserving it, and supplement with subject anchor, spatial anchor, stage actions, speed curve, and final endpoint
- When user has not specified movement, select based on shot task; when there is no clear shot task, use fixed position, slight slow push-in, or slight pan as fallback movements
- Complex movements are not automatically downgraded; when user explicitly requests high-risk/complex movements, prioritize preserving creative intent, only correct when there is physical contradiction, perspective contradiction, identity confusion, spatial discontinuity, or conflict with confirmed content
- Complex movement writing: main movement + auxiliary movement + subject anchor + spatial anchor + stage actions + speed curve + final endpoint
- Normal shots allow at most one main movement and one auxiliary movement per stage; one-take and long takes may divide into stages, but each stage must have anchors and endpoints
- Optical/VFX content must not be mixed with normal movements as same-level actions, must not be stacked by default; only use when shot task, style, or surreal visual explicitly requires

## Knowledge Base Update Rules

- `SKILL.md` remains stable, only containing workflow, priorities, human review, and final output format
- Growable content goes in `references/`: style anchors in `style-anchor-guide.md`, camera movement decisions in `camera-movement-guide.md`, character facial performance in `facial-performance-guide.md`, basic writing rules and basic terminology in this file
- Only universal, reusable, multi-validated effective experience enters the knowledge base; single project settings, character settings, scene assets, and temporary preferences do not enter the universal knowledge base
- New camera movement entries must include: name, applicable scenarios, narrative intent, stable writing, risk level, prohibited misuse
- Any knowledge base update must bump version, repackage, and re-upload to WorkBuddy; old versions retained for rollback

## Sound Design Vocabulary

**Ambient sounds:** Spatial reverb, AC hum, wind howling, keyboard typing, footsteps, fabric rustling

**Effect sounds:** Doppler shift, vacuum suction, vacuum tear, low-frequency gravitational wave pulse, glass shattering high-frequency impact

**Voice processing:** Stretched pitch shift, deep reverb, echo diffusion, underwater transmission effect

**Music terminology:** Psych-Electronic, Ambient Techno, low pulse rhythm, abrupt stop

**Special sound effects:** Heartbeat (low-frequency heavy hit + chest cavity resonance), Breathing (shallow fast/staccato, close-recorded texture)

## Reference Film/TV Library

| Style | Reference Works |
|-------|----------------|
| Cold realism | The Boys, Ex Machina, Blade Runner 2049 |
| Psychological thriller | The Witch, Black Swan, Shutter Island |
| Minimalist aesthetics | Titans, Her, The Lobster |
| Surreal/psychedelic | Doctor Strange (Mirror Dimension), Annihilation, 2001: A Space Odyssey (Stargate) |
| Slow-motion aesthetics | Zack Snyder works (300, Watchmen) |

## Film Stock Texture Description

| Film Stock | Effect |
|------------|--------|
| Kodak 5219 Tungsten Negative | Blue-cold tone, deep shadows, high contrast |
| Kodak Ektachrome Reversal | High saturation, high contrast, fine grain |
| Kodak 35mm Tungsten Negative | Subtle film grain, soft highlights, rich shadow detail, atmospheric haze |
