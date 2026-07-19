export type MediaType = '' | 'live_action' | 'animation' | '3d' | 'hand_drawn'

export interface ProductionConfig {
  preset_id: string
  genres: string[]
  seedance_version: string
  aspect_ratio: string
  frame_rate: string
  dialogue_language: string
  camera_body: string
  lens_package: string
  media_type: MediaType
  color_style: string
  tonal_style: string
  sound_direction: string
  reference_works: string[]
  negative_directions: string[]
}

export interface ProjectConfig {
  production?: Partial<ProductionConfig>
  [key: string]: unknown
}

export const GENRE_OPTIONS = [
  'fantasy', 'urban', 'family', 'palace', 'mythology', 'oddity',
  'historical', 'suspense', 'science_fiction', 'comedy',
] as const

export const emptyProductionConfig = (): ProductionConfig => ({
  preset_id: '',
  genres: [],
  seedance_version: '',
  aspect_ratio: '',
  frame_rate: '',
  dialogue_language: '',
  camera_body: '',
  lens_package: '',
  media_type: '',
  color_style: '',
  tonal_style: '',
  sound_direction: '',
  reference_works: [],
  negative_directions: [],
})

const SKILL_BASELINE: ProductionConfig = {
  ...emptyProductionConfig(),
  seedance_version: '2.0',
  frame_rate: '24fps',
  dialogue_language: 'English',
  camera_body: 'ARRI Alexa 35',
  lens_package: 'ARRI Signature Prime',
  media_type: 'live_action',
  color_style: 'Medium saturation',
  tonal_style: 'Medium contrast, natural tonal response',
  sound_direction: 'No background music',
  negative_directions: [
    'image collapse', 'low-resolution blur', 'subject disappearance',
    'chaotic composition', 'overexposure', 'underexposure', 'noise',
    'compression artifacts',
  ],
}

export const PROJECT_PRESETS: Record<string, ProductionConfig> = {
  vertical_drama: { ...SKILL_BASELINE, preset_id: 'seedance_vertical_drama', aspect_ratio: '9:16' },
  horizontal_drama: { ...SKILL_BASELINE, preset_id: 'seedance_horizontal_drama', aspect_ratio: '16:9' },
  film: { ...SKILL_BASELINE, preset_id: 'cinematic_film', aspect_ratio: '2.39:1' },
  short: { ...SKILL_BASELINE, preset_id: 'cinematic_short', aspect_ratio: '16:9' },
}

export function projectPreset(projectType: string, preserve?: ProductionConfig): ProductionConfig {
  const source = PROJECT_PRESETS[projectType] || PROJECT_PRESETS.vertical_drama
  return {
    ...source,
    genres: preserve ? [...preserve.genres] : [...source.genres],
    reference_works: preserve ? [...preserve.reference_works] : [...source.reference_works],
    negative_directions: [...source.negative_directions],
  }
}

export function productionConfigFrom(value: Record<string, unknown> | undefined, projectType?: string): ProductionConfig {
  const source = ((value as ProjectConfig | undefined)?.production || {}) as Partial<ProductionConfig>
  return {
    ...(projectType ? projectPreset(projectType) : emptyProductionConfig()),
    ...source,
    genres: Array.isArray(source.genres) ? source.genres : [],
    reference_works: Array.isArray(source.reference_works) ? source.reference_works : [],
    negative_directions: Array.isArray(source.negative_directions) ? source.negative_directions : [],
  }
}

export function compactProjectConfig(existing: Record<string, unknown> | undefined, production: ProductionConfig): ProjectConfig {
  const base = { ...(existing || {}) }
  return {
    ...base,
    production: {
      ...production,
      genres: [...production.genres],
      reference_works: [...production.reference_works],
      negative_directions: [...production.negative_directions],
    },
  }
}
