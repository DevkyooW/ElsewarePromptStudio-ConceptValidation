# Camera Movement Decision & Stable Execution Library

## Usage Principles

- This file is a camera movement decision rule library, not a showcase menu.
- Treat camera angle, performer body facing, head/eye direction, and travel direction as separate variables. Terms such as front-right, front-left, profile, rear, high angle, low angle, and over-shoulder describe camera placement unless the prompt separately states that the performer turns. These variables may change together when motivated by story action, but each change must be written explicitly. See `shot-design-method.md`, section “Separate Camera Angle from Performer Orientation.”
- Camera movement judgment priority: user explicit request > storyboard script specification > shot task > subject action > emotional rhythm > narrative intent > scene spatial constraints > style atmosphere > stability constraints.
- When selecting camera movements, always consider shot task, emotional rhythm, and narrative intent together; do not mechanically apply an entry just because it looks advanced.
- Fixed shots, slow push-in, pull-back, tracking, and other concise movement terms are allowed, but must supplement with movement type, subject anchor, spatial anchor, movement path/fixed method, speed curve, and shot endpoint.
- When user has not specified movement, first judge movement energy level; do not default to all slow push-in, and do not apply complex movements for a sense of advancement.
- When user explicitly requests complex/high-risk movements, prioritize preserving creative intent; do not automatically convert to conservative movements.
- Only correct when there is physical contradiction, perspective contradiction, identity confusion, spatial discontinuity, or conflict with confirmed content.
- Complex movements must be written as: main movement + auxiliary movement + subject anchor + spatial anchor + stage actions + speed curve + final endpoint.
- Normal shots allow at most one main movement and one auxiliary movement per stage; one-take and long takes may divide into stages, but each stage must have anchors and endpoints.
- Optical/VFX content is only used as shot effects or special visual supplements, not as default camera movements.

## Movement Energy Levels

### Fixed Shot
Applicable scenarios: Performance, reaction, silent confrontation, quiet oppression, key details, information waiting.
Stable writing: State which shot size or composition the camera is fixed at, who or what the subject anchor is, what the spatial anchor is, no camera movement, only let character actions, lighting, or sound changes drive the frame, finally state the shot endpoint clearly.
Prohibited misuse: Do not only write "fixed shot"; do not write camera movement in visual content.

### Micro-Movement
Applicable scenarios: Slight emotional approach, slight attention shift, slow spatial relationship change, subtle performance.
Stable writing: Use slight push-in, slight pull-back, slight pan, barely perceptible micro-movement, supplement with subject anchor, spatial anchor, speed from extremely slow to stop or maintaining uniform, finally state the shot endpoint clearly.
Prohibited misuse: Do not write micro-movement as obvious collision, fast push-in, or directionless drift.

### Normal Movement
Applicable scenarios: Character movement, spatial reveal, relationship staging, information subject introduction, normal action connection.
Stable writing: Select tracking, side shot, pull-back, pan, tilt, or boom based on subject action, maintain subject position traceable, spatial direction clear, finally land on new composition or information point.
Prohibited misuse: Do not let character direction and camera direction conflict; do not let space suddenly jump.

### Rhythmic Movement
Applicable scenarios: Crisis, action, alarm, turning point, music or action burst, sudden information intrusion.
Stable writing: Use fast push-in, whip pan, sudden stop, rhythmic burst, or fast tracking, but must have clear starting anchor, target anchor, speed change, and stopping point.
Prohibited misuse: Do not stack multiple fast actions consecutively; do not lose subject identification for impact.

### Complex Movement
Applicable scenarios: User explicit request, long take, one-take, complex relationship staging, strong visual style, or surreal shot task.
Stable writing: Divide into stage actions, each stage writes main movement, auxiliary movement, subject anchor, spatial anchor, speed curve, and final endpoint.
Prohibited misuse: Do not auto-downgrade due to complexity; only correct when there is physical contradiction, perspective contradiction, identity confusion, spatial discontinuity, or conflict with confirmed content.

## Spatial Establishment

### Pan Reveal
Name: Pan Reveal
Applicable scenarios: Slowly establishing horizontal space, character relationships, or environmental threats from a local view.
Stable writing: Camera starts from a clear foreground or subject, slowly pans horizontally, maintains horizon stability, finally lands on key character, prop, or spatial entrance.
Risk level: Low
Prohibited misuse: Do not pan back and forth without purpose; do not pan widely during dense subject action causing subject loss.

### Tilt Reveal
Name: Tilt Reveal
Applicable scenarios: Showing massive architecture, character vertical relationships, oppressive space, or character reveal from feet to face.
Stable writing: Camera starts from bottom anchor, slowly tilts up or down vertically, maintains subject on same axis, finally lands on face, landmark, or spatial top.
Risk level: Low
Prohibited misuse: Do not simultaneously stack extreme zoom and rotation; do not let character face be lost before the ending.

### Pull-Back Reveal
Name: Pull-Back Reveal
Applicable scenarios: Pulling back from character or prop close-up to reveal larger space, surrounding relationships, or dangerous environment.
Stable writing: Camera starts with close-up or close shot, slowly pulls back in a straight line, subject maintains frame center or rule-of-thirds position, finally lands on medium-wide shot where subject-environment relationship is clear.
Risk level: Medium
Prohibited misuse: Do not pull back too fast causing spatial jump; do not pass through walls without basis in narrow spaces.

### Boom Reveal
Name: Boom Reveal
Applicable scenarios: Rising from ground, tabletop, crowd, or behind obstacles to reveal hidden information or spatial layers.
Stable writing: Camera starts from low anchor, steadily rises or descends, maintains subject or spatial entrance in frame, finally lands on the revealed information or spatial overview.
Risk level: Medium
Prohibited misuse: Do not rise too fast losing subject; do not boom without spatial motivation.

## Character Tracking

### Over-Shoulder Tracking
Name: Over-Shoulder Tracking
Applicable scenarios: Following character movement, dialogue walking, spatial traversal.
Stable writing: Camera positioned behind character's shoulder, subject anchor is the character being followed, spatial anchor is the shoulder line, maintains consistent distance, speed matches character pace, finally lands on character stopping or arriving at destination.
Risk level: Medium
Prohibited misuse: Do not let foreground shoulder obscure the subject; do not let tracking distance suddenly change.

### Side Tracking
Name: Side Tracking
Applicable scenarios: Character walking, running, lateral movement, parallel action.
Stable writing: Camera moves parallel to character, subject anchor is character's side profile, spatial anchor is the ground/path, maintains consistent framing, speed matches character, finally lands on character stopping or turning.
Risk level: Low
Prohibited misuse: Do not let character walk out of frame; do not let background become the focus over the character.

### Front Backward Tracking
Name: Front Backward Tracking
Applicable scenarios: Character approaching camera, confrontation approach, emotional approach.
Stable writing: Camera faces character and moves backward, subject anchor is character's face, spatial anchor is the path behind camera, maintains consistent framing as character advances, speed matches character pace, finally lands on character arriving at endpoint.
Risk level: Medium
Prohibited misuse: Do not let camera movement speed mismatch character speed; do not lose focus on character's face.

## Relationship Staging

### Two-Subject Ferry
Name: Two-Subject Ferry
Applicable scenarios: Negotiation tension, emotional probing, interrogation, or repeated changes in a two-person power relationship.
Narrative intent: Through camera shuttling between two characters, express relationship tension and initiative transfer.
Stable writing: Camera short-distance lateral moves or arc ferries between @CharacterA and @CharacterB, maintains both characters' positions, gaze directions, and foreground/background relationships clear, finally lands on the dominant party or two-shot.
Risk level: Medium
Prohibited misuse: Do not let two characters' faces swap, costumes swap, or positions reverse; do not ferry too many times causing rhythm drag.

### Shot-Reverse-Shot Confrontation
Name: Shot-Reverse-Shot Confrontation
Applicable scenarios: Negotiation, interrogation, intense conflict, two-person frontal gaze confrontation.
Narrative intent: Through shot-reverse-shot rhythm gradually increasing pressure, making gaze direction and relationship tension clearly visible.
Stable writing: Camera switches between @CharacterA and @CharacterB's shot-reverse-shot or short-distance staging, maintains gaze direction, shoulder line, and position consistency, rhythm tightens progressively with dialogue or emotion, finally lands on the more dominant party's close-up.
Risk level: Medium
Prohibited misuse: Do not let two characters' gaze directions mismatch; do not let costumes, faces, or positions swap during shot-reverse-shot.

## Narrative Closure

### Empty Shot Afterglow
Name: Empty Shot Afterglow
Applicable scenarios: Character departure, after loss, ending reflection, emotional closure.
Narrative intent: Let the environment carry the emotion after a character leaves, preserving aftertaste and a sense of time.
Stable writing: After @CharacterName leaves frame, camera remains fixed or slightly pulls back, preserving tabletop, corridor, window light, residual props, or wind sound as spatial anchor, finally lands on empty environment shot without characters.
Risk level: Low
Prohibited misuse: Do not cut to empty shot too early when plot still needs character reaction; do not let empty shot become meaningless scenery.

## POV / One-Take

### Subjective Advance
Name: Subjective Advance
Applicable scenarios: First-person exploration, entering space, approaching target.
Stable writing: Clearly state whose POV, write perspective height, travel path, whether hand/sleeve/body edge enters frame, finally lands on seeing the target's visual state.
Risk level: Medium
Prohibited misuse: Do not suddenly see one's own complete front face or complete body, unless there is a mirror, screen, reflective material, or explicit third-person perspective switch.

### Gaze Turn
Name: Gaze Turn
Applicable scenarios: Discovering sound source in POV, target movement, environment change.
Stable writing: Camera turns based on character's gaze, has spatial anchors before and after turn, speed matches character reaction, finally lands on new target.
Risk level: Medium
Prohibited misuse: Do not cut to third-person without reason; do not let perspective height suddenly change.

### Breathing-Style Micro-Shake
Name: Breathing-Style Micro-Shake
Applicable scenarios: Tension, fatigue, stealth, first-person presence.
Stable writing: Camera preserves slight vertical undulation or subtle shake, subject target remains clearly traceable, finally lands on gaze stopping at target or action point.
Risk level: Low
Prohibited misuse: Do not write as violent shaking; do not let shake obscure the subject.

### Continuous Space Traversal
Name: Continuous Space Traversal
Applicable scenarios: One-take through doors, corridors, crowds, rooms, or surreal spaces.
Stable writing: Divide into stages, each stage writes path, subject anchor, spatial anchor, and stage endpoint, maintains directional continuity, finally lands on final target or new space core frame.
Risk level: High
Prohibited misuse: Do not cut without reason, character position teleport, or spatial structure discontinuity.

## Special Visual / Surreal

### Z-Axis Drift
Name: Z-Axis Drift
Applicable scenarios: Weightlessness, dreams, spatial alienation, character attracted by environment.
Stable writing: Camera slowly drifts along front-back depth, locks on character or spatial center, background produces slight depth change, finally lands on target deep in space or character reaction.
Risk level: High
Prohibited misuse: Do not drift without direction; do not let subject proportion become imbalanced.

### Mirror Traversal
Name: Mirror Traversal
Applicable scenarios: Mirrors, screens, reflective materials, reality-virtuality transition.
Stable writing: Camera first locks on reflective surface, clarifies reflection content and real spatial relationship, then traverses or approaches reflective surface, finally lands on in-mirror/out-mirror target.
Risk level: High
Prohibited misuse: Do not force traversal without reflective material; do not let character identity and spatial direction become confused.

### Spatial Folding Traversal
Name: Spatial Folding Traversal
Applicable scenarios: Surreal, psychedelic, non-Euclidean space, dream transitions.
Stable writing: First establish current spatial anchor, then describe walls, corridors, or light bands folding into new paths, subject moves along path, finally lands on new space's clear anchor.
Risk level: High
Prohibited misuse: Do not only stack "twisting, folding"; do not let the frame lose subject and endpoint.

### Fisheye Micro-Distortion
Name: Fisheye Micro-Distortion
Applicable scenarios: Oppression, psychedelic, narrow space, subjective instability.
Stable writing: Add it as a lens effect to an otherwise stable camera move; keep face and body proportions clear, bend only peripheral space slightly, and preserve the planned endpoint.
Risk level: Medium
Prohibited misuse: Do not use fisheye as a camera movement action; do not let character face severely deform.
