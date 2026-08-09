# Character Facial Performance & Emotion Change Chain Reference

This file assists writing the `Expression/Sound` field. It is not a fixed expression menu, nor does it require applying every item; it only provides the organizational method for Seedance2 character facial performance prompts.

## Core Principles

- Prioritize writing "emotion change chains", not just static emotion words.
- Translate abstract emotions into visible, audible, filmable details.
- Each shot only selects the most critical details; do not pile in all facial dimensions.
- Expressions must serve the plot, character relationships, shot size, and current emotional turning point.
- Even high-intensity expressions must maintain facial structure stability; do not write extreme words that induce face change or feature collapse.

## Emotion Intensity Judgment

Judgment priority: user explicit description > plot event intensity > shot size > emotional turning amplitude > character personality/relationship state.

- Low intensity: Restrained, slight, hidden emotion. Usually from normal dialogue, medium/wide shots, no strong conflict, character endurance or calm. Write 2-3 key details.
- Medium intensity: Obvious change or emotional turning point. Usually from questioning, discovering clues, misunderstanding, hesitation, being touched, close-up/extreme close-up. Write 3-5 key details.
- High intensity: Outburst, breakdown, terror, severance, corruption, wailing, etc. Usually from betrayal, life-death crisis, major truth, intense conflict, extreme close-up, or user explicit request. Write at most 5-6 key details, and must have a final emotional endpoint.
- If user has not specified emotion intensity and there is no strong plot evidence, default to low-medium intensity; do not proactively write breakdown, manic laughter, feature distortion, or facial spasm.

## Emotion Change Chain Structure

Optional structure: Initial state -> Gaze change -> Eyelid/pupil change -> Mouth corner/lip change -> Facial muscles -> Breathing/swallowing/voice -> Head micro-movement -> Final emotional endpoint.

Not required to write all eight items for every shot. Based on shot size and emotion intensity, prioritize selecting 3-5 most critical visible/audible details.

## Available Detail Dimensions

- Gaze: Unfocused, focused, avoiding eye contact, re-locking target, eyes turning cold, gaze softening.
- Eyelids/Pupils: Lower eyelid slight tremor, eyelid briefly still, pupils slightly contracting, pupils slightly dilating.
- Mouth corners/Lips: Mouth corner slightly pressed, mouth corner extremely slowly rising, lips tightly pressed, lower lip slight tremor, lip line flattened.
- Facial muscles: Brow center slightly gathered, jaw muscle tensed, cheek slightly stiff, facial lines relaxing.
- Breathing/Swallowing/Voice: Breath pausing half a beat, short gasp, throat gently rolling, voice lowered, cold snort, sobbing suppressed.
- Head micro-movement: Slight head lowering, averting gaze, chin slightly raised, head briefly still, slowly turning back.
- Emotional endpoint: Settling into calm resolve, regaining restraint, smile not reaching the eyes, gaze sinking, avoiding eye contact.

## Example Writing

Low intensity:
`Expression/Sound: @CharacterA gaze briefly shifts away, mouth corner gently pressed, breath pauses half a beat then resumes steady.`

Medium intensity:
`Expression/Sound: @CharacterA gaze first stalls, then slowly focuses on the other's face, lower eyelid slightly trembles, mouth corner flattens, voice slightly lower than before.`

High intensity:
`Expression/Sound: @CharacterA pupils slightly contract, lower eyelid begins to tremble, mouth corner extremely slowly pulls to one side, but the smile does not reach the eyes; she takes a short gasp, throat gently rolls, finally gaze sinks, settling into a calm resolve.`

## Prohibited Misuse

- Do not write vague static sentences: She is sad, He is angry, She smirks, He is scared.
- Do not pile in all dimensions for the sake of subtlety.
- Do not write every shot as high-intensity performance.
- Do not overuse feature distortion, facial spasm, eyeball protrusion, extreme deformation, or other high-risk words.
- Do not let expression actions break `{PortraitN}`'s facial structure, facial proportions, or character identity consistency.
