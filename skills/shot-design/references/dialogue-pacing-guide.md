# Dialogue Pacing & Shot Duration Specification

## Usage Principles

- This file is used for dialogue-shot duration estimation, minimum shot duration judgment, and pause point identification.
- Dialogue pacing is a core constraint of storyboard design; **dialogue completeness must not be sacrificed for shot cuts**.
- Shot duration estimation must be based on normal film/TV dialogue delivery rhythm, not arbitrarily set.

## Speech Rate Reference Table

| Language | Speed | Conversion | Notes |
|----------|-------|------------|-------|
| **English (American accent)** | ~150 words/min | **~2.5 words/sec** | Natural conversation speed, not deliberately slow |
| **Chinese (Mandarin)** | ~240-360 chars/min | **~4-6 chars/sec** | Natural conversation speed |
| **English (emphatic/slow)** | ~100-120 words/min | ~1.7-2 words/sec | Emotional emphasis, threat, whisper |
| **English (fast/agitated)** | ~180-200 words/min | ~3-3.3 words/sec | Argument, excitement, tension |

## Dialogue-Shot Matching Algorithm

### Basic Formula

```
Estimated dialogue duration = word count / speech rate (words/sec)
Minimum shot duration = max(dialogue duration + 0.5s start-stop buffer, 2s floor)
```

### Matching Quick Reference (English)

| Word count | Estimated duration | Suggested shot arrangement |
|------------|-------------------|---------------------------|
| 1-5 words | 1-2 sec | 1 close-up/extreme close-up (>=2 sec) |
| 6-10 words | 2.5-4 sec | 1 medium/close shot |
| 11-15 words | 4-6 sec | 1 medium shot + 1 reaction shot, or split into 2 shots |
| 16-20 words | 6-8 sec | Must split: speaking shot + reaction/close-up + continue speaking |
| 20+ words | 8+ sec | Must cross batch or insert multiple reaction/close-up interruptions |

### Matching Quick Reference (Chinese)

| Character count | Estimated duration | Suggested shot arrangement |
|----------------|-------------------|---------------------------|
| 1-10 chars | 1-2.5 sec | 1 close-up/extreme close-up |
| 11-20 chars | 2.5-5 sec | 1 medium/close shot |
| 21-30 chars | 5-7.5 sec | Must split or insert reaction shots |
| 30+ chars | 7.5+ sec | Must cross batch or multiple reaction/close-up interruptions |

### Special Case Handling

1. **Dialogue + action parallel**: Shot duration = dialogue duration + action completion time (usually +0.5-1 sec)
2. **Dialogue interruption (being cut off)**: Calculate by actual words spoken, interruption point serves as shot cut point
3. **Silent dialogue (lip sync/murmur)**: Estimate at 80% of normal speech rate
4. **Multi-person relay dialogue**: When multiple people speak in same shot, accumulate word count for total duration
5. **VO (voiceover)**: VO dialogue does not occupy current shot's visual time, but listener reaction must be reflected in expression/sound

## Shot Duration Floor Rules

### Default floor: 2 seconds

**No shot may be shorter than 2 seconds**, unless meeting the following exception conditions.

### Allowed < 2-second Exception Scenarios

| Scenario type | Minimum duration | Applicable conditions | Typical value |
|--------------|-----------------|----------------------|---------------|
| **Emotional emphasis close-up** | 1 sec | Surprise, fear, shock expression moment | 1-1.5 sec |
| **Fast-paced action** | 1 sec | Key action execution/impact moment | 1-1.5 sec |
| **Face-slap/revelation moment** | 1 sec | Identity reveal, truth exposure "strike" shot | 1-2 sec |
| **Extreme push-in reaction** | 1 sec | Crisis arrival, emotion instantly focusing | 1-1.5 sec |
| **Micro-expression capture** | 1 sec | Mouth corner twitch, pupil contraction, extremely subtle changes | 1-1.5 sec |
| **Prop/hand close-up** | 1.5 sec | Ring glowing, hand movements, details | 1.5-2 sec |

### Violation Warning Rules

When shot duration < 2 seconds and **does not belong to the above exception scenarios**:
1. Must annotate reasoning in that shot's notation
2. Add check item in self-check list: "Are there unnecessary <2-second shots?"
3. Prioritize merging into adjacent shot or extending to 2 seconds

## Pause Point Identification Rules

### Natural Pause Points (suitable for shot cuts/breathing space)

| Type | Example | Notes |
|------|---------|-------|
| **Period** | "I see." | Complete sentence end, natural cut point |
| **Comma (long pause)** | "Well, ..." | Breath before transition |
| **Transition word** | "but", "however", "although" | Semantic transition, suitable for cutting to reaction |
| **After emphasis** | "...your GRANDFATHER." | Pause after stress |
| **Question end** | "Are you sure?" | Gap waiting for answer |
| **Sigh/breath** | *sigh* / *breath* | Physiological pause |
| **Emotional turning point** | Calm -> anger threshold | "Buildup" before emotion change |

### Non-Pause Points (not suitable for shot cuts)

| Type | Example | Notes |
|------|---------|-------|
| **Mid-sentence pause** | "I... I don't know." | Hesitation/stutter, part of performance |
| **During enumeration** | "A, B, C, and D." | Enumeration incomplete |
| **Mid-clause** | "Although he was tired, ..." | Clause not finished |
| **During emotional buildup** | Gradually rising anger | Cutting here breaks emotional tension |

## Breathing Space Design Rules

### Breathing Space Definition

Breathing space = **natural action entry/emotional pause** time at shot start/end, not blank space.

### Breathing Space Duration

| Position | Suggested duration | Content |
|----------|-------------------|---------|
| **Batch opening** | 1-2 sec | Character natural entry (sitting down, turning head, putting down cup), environment establishment |
| **Batch ending** | 1-2 sec | Emotional afterglow (silence, gaze shift, action completion), natural transition |
| **Shot opening** | 0.5-1 sec | Character action preparation, gaze shift beginning |
| **Shot ending** | 0.5-1 sec | Action completion, emotion settling, breath recovery |

### Breathing Space Content Examples

- **Entry breathing space**: @CharacterA enters frame from right and sits, @CharacterB picks up wine glass, @CharacterC adjusts napkin
- **Closing breathing space**: @CharacterA silently gazes at item in hand, @CharacterB gaze drops, ambient light flickers
- **Emotional breathing space**: A deep breath between dialogue, gaze briefly avoiding then re-locking

## Self-Check Checklist Supplement

- [ ] Is each shot's dialogue duration correctly estimated by speech rate?
- [ ] Is dialogue fully presented within the shot (not broken by shot cuts)?
- [ ] Are there unnecessary <2-second shots (non-exception scenarios)?
- [ ] Are <2-second shots annotated with reasoning?
- [ ] Do Batch start/end have 1-2 second breathing space?
- [ ] Are long dialogues (>5 sec) interrupted with reaction/close-up inserts?
- [ ] Are pause point selections reasonable (cutting at natural pauses)?
