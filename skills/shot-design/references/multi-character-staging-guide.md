# Multi-Character Scene Staging Specification

## Usage Principles

- This file is used for shot staging, gaze management, and spatial layer design in scenes with 3 or more characters.
- Core challenge of multi-character scenes: Making it clear to the audience "who is looking at whom", "who is saying what", and "what is the spatial relationship".
- Seating layout is the foundation of staging; all shots must be consistent with the layout.
- Camera-side labels do not change blocking: “front-right/front-left/profile/over-shoulder” define camera placement, while each character's torso facing, head turn, eye line, and movement must be stated separately. A camera change may alter screen-left/screen-right projection without swapping the characters' actual positions.

## Ensemble Shot Staging Templates

### 3-Character Scene

**Standard staging pattern:**
```
A speaks -> B reacts -> C observes -> AB two-shot relationship -> AC two-shot relationship -> Wide establishing
```

**Shot sequence example (dialogue scene):**
```
Shot 1: Medium · A speaks (3 sec)
Shot 2: Close · B listens + reacts (2.5 sec)
Shot 3: Close · C observes + micro-expression (2 sec)
Shot 4: Over-shoulder · A -> B (3 sec) -> A continues
Shot 5: Over-shoulder · B -> A (2.5 sec) -> B responds
Shot 6: Medium · ABC three-shot (3 sec) -> breathing space
```

**Staging key points:**
- Each person has at least 1 independent reaction shot
- Speaker's shots do not exceed 2 consecutive, must cut to reaction in between
- Wide shots used to "reset" spatial relationships

### 4-Character Scene

**Standard staging pattern:**
```
A speaks -> B reacts -> C speaks -> D reacts -> AB relationship -> CD relationship -> Wide
```

**Shot sequence example (dinner table dialogue):**
```
Shot 1: Medium · A speaks (3 sec)
Shot 2: Close · B reacts (2 sec)
Shot 3: Medium · C takes over (3 sec)
Shot 4: Close · D reacts (2 sec)
Shot 5: Over-shoulder · A -> C (2.5 sec) -> dialogue continues
Shot 6: Over-shoulder · C -> A (2.5 sec)
Shot 7: Wide · Four-person table (3 sec) -> breathing space
```

**Staging key points:**
- Prioritize showing **conversing parties**' shot-reverse-shot
- Non-conversing parties' reaction shots use **close-ups** (short duration, 1.5-2 sec)
- Wide shots appear every 2-3 batches to reset space

### 5+ Character Scene

**Standard staging pattern:**
```
Speaker -> Opposite/adjacent reactor -> Bystander reaction -> Relationship shot -> Wide establishing
```

**Shot sequence example (5-person table):**
```
Shot 1: Medium · (1) Protagonist speaks (3 sec)
Shot 2: Close · (5) Opposite character reacts (2 sec) -> opposite seat
Shot 3: Close · (2) Same-side character observes (2 sec) -> same-side adjacent
Shot 4: Over-shoulder · (1) -> (5) (2.5 sec) -> dialogue line
Shot 5: Close-up · (3) Far-end character micro-expression (1.5 sec) -> far-end observation
Shot 6: Medium · (4) Another character interjects (2.5 sec)
Shot 7: Wide · Five-person table (3 sec) -> breathing space
```

**Staging key points:**
- **Dialogue line priority**: Whoever is talking to whom, prioritize showing that pair's shot-reverse-shot
- **Same-side handling**: Same-side adjacent characters (e.g. (1)(2)(3)) use side/slightly turned angles, avoid shooting as facing each other
- **Far-end characters**: Far-end characters use close-ups or included in wide shots, not over-shoulder
- **Wide shot frequency**: At least 1 wide shot every 2 batches to ensure spatial relationships don't become confused

## Gaze Direction Rules

### Basic Principle

**Every gaze must have a clear target.** The audience must be able to determine "who is looking at whom" from the character's eye direction.

### Gaze Target Annotation

In visual content, gaze direction must be clearly annotated:
```
@CharacterA gaze sharp looking toward (5) direction (@CharacterE)
@CharacterB gaze dropped, staring at table surface
@CharacterC gaze sweeps toward (1) direction (@CharacterA), with scrutiny
```

### Gaze Consistency Rules

| Scenario | Gaze rule | Notes |
|----------|-----------|-------|
| **A speaks to B** | A looks at B, B looks at A (or B looks down/away) | Gaze must match during shot-reverse-shot |
| **A speaks to group** | A gaze sweeps through group | Gaze can move from B to C to D |
| **B listening** | B looks at A (attentive) or B looks down/away (avoidant) | Listener's gaze reflects attitude |
| **C observing** | C looks at A or B (following dialogue) or C looks at table/window (detached) | Observer's gaze reflects stance |
| **Over-shoulder shot** | Foreground character back of head, background character face clear | Background character's gaze must point toward foreground character direction |

### Gaze Direction & Emotion

| Emotion | Gaze characteristic | Example |
|---------|-------------------|---------|
| **Pressure/scrutiny** | Direct stare, not looking away | @CharacterA stares at @CharacterB, unblinking |
| **Guilty/avoidant** | Gaze shifts away, drops | @CharacterB gaze moves away from @CharacterA's face |
| **Angry/confrontational** | Direct stare, pupils contracted | @CharacterA glares at @CharacterB |
| **Sad/lost** | Gaze dropped or unfocused | @CharacterA eyes empty looking at table |
| **Contemptuous/disdainful** | Gaze sweeps from above downward | @CharacterC glances at @CharacterA from corner of eye |

## Spatial Layer Rules

### Foreground/Midground/Background Distribution

In multi-character scenes, the frame typically has 3 spatial layers:

| Layer | Content | Purpose |
|-------|---------|---------|
| **Foreground** | Nearest character or prop | Over-shoulder "shoulder", obstruction |
| **Midground** | Main conversing parties/action subject | Core narrative space |
| **Background** | Other characters/environment | Spatial establishment, atmosphere |

### Spatial Layer Examples

**Over-shoulder shot spatial layers:**
```
Foreground: @CharacterC shoulder (blurred) -> spatial anchor
Midground: @CharacterB body slightly leaning forward (semi-clear) -> transition
Background: @CharacterA face clear (focus) -> narrative subject
```

**Wide shot spatial layers:**
```
Foreground: Table props, decorations (clear) -> spatial anchor
Midground: Characters seated on both sides (clear) -> narrative subject
Background: Spatial environment (blurred) -> atmosphere
```

### Same-Side Character Spatial Handling

**Problem:** Same-side adjacent characters using standard over-shoulder will be shot as 90-degree facing.

**Solutions:**

1. **Slight angle turn**: Same-side characters slightly turn (about 60-70 degrees), not 90-degree straight sitting
2. **Side profile**: Same-side characters shot from side angle, showing side profile
3. **Cross-position over-shoulder**: Shoot same-side character from behind opposite character's shoulder
4. **High angle/oblique**: Shoot from high angle obliquely, avoiding same-side character overlap

**Writing example:**
```
Shot: Over-shoulder · (5) -> (1)
Composition: Over-shoulder from @CharacterE(5) right shoulder, foreground CharacterE shoulder blurred,
      far-end @CharacterA(1) clear; camera slightly high crossing over (4) shoulder,
      (1) CharacterA slightly turns right (about 60 degrees facing (5) direction)
```

## Over-Shoulder Shot Direction Consistency

### Direction Rules

| Dialogue relationship | Over-shoulder direction | Notes |
|----------------------|------------------------|-------|
| (1) -> (5) | Over-shoulder from (1) left shoulder shooting (5) | Left shoulder -> opposite right side |
| (5) -> (1) | Over-shoulder from (5) right shoulder shooting (1) | Right shoulder -> opposite left side |
| (2) -> (4) | Over-shoulder from (2) left shoulder shooting (4) | Left shoulder -> opposite right side |
| (4) -> (2) | Over-shoulder from (4) right shoulder shooting (2) | Right shoulder -> opposite left side |

### Consistency Check

- Same pair's shot-reverse-shot over-shoulder direction **must not swap** ((1)->(5) always from (1) left shoulder, (5)->(1) always from (5) right shoulder)
- If a batch uses (1)->(5) from left shoulder over-shoulder, subsequent batches must not suddenly change to right shoulder
- Over-shoulder shot's **gaze direction** must be consistent with seating layout ((1) looking at (5) = looking from left to right)

## Ensemble Shot-Reverse-Shot Staging Strategies

### Strategy 1: Main Line Shot-Reverse-Shot

Most common dialogue scene staging:
```
Speaker A (close) -> Listener B (close) -> A continues -> B responds
```
Applicable to: Dialogue led by two performers while others observe

### Strategy 2: Triangle Shot-Reverse-Shot

Three-person dialogue scene:
```
A speaks -> B reacts -> C reacts -> A->B over-shoulder -> B->C over-shoulder -> Wide
```
Applicable to: Three-person power play, family argument

### Strategy 3: Ensemble Rotation

Multi-character scene, camera rotates among multiple people:
```
A speaks -> B reacts -> C interjects -> D reacts -> A responds -> Wide
```
Applicable to: Dinner table scenes, meeting scenes, ensemble scenes

### Strategy 4: Power Shots

Use shot allocation to reflect power relationships:
- **Higher power position**: More frontal close/close-up, longer screen time
- **Lower power position**: More side/over-shoulder/reaction shots, shorter screen time
- **Bystanders**: Included in wide shots or occasional close-ups

## Self-Check Checklist Supplement

- [ ] Does each person in 3+ character scenes have an independent reaction shot?
- [ ] Are camera position, torso facing, head/eye direction, and movement direction unambiguous and mutually compatible?
- [ ] Is gaze direction clearly annotated (looking at whom/what)?
- [ ] Do same-side characters use correct spatial handling (slight turn/cross-position over-shoulder)?
- [ ] Is over-shoulder shot direction consistent with seating layout?
- [ ] Is shot-reverse-shot direction consistent across batches?
- [ ] Do wide shots appear every 2-3 batches?
- [ ] Does ensemble staging reflect power relationship shot allocation?
- [ ] Are far-end characters included in narrative through close-ups or wide shots?
