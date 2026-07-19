export type MediaType = '' | 'live_action' | 'animation' | '3d' | 'hand_drawn'
export type ProjectWorkingLanguage = 'zh-CN' | 'en'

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
  working_language?: ProjectWorkingLanguage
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

const SKILL_BASELINE_EN: ProductionConfig = {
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

const SKILL_BASELINE_ZH: ProductionConfig = {
  ...SKILL_BASELINE_EN,
  dialogue_language: '英语',
  color_style: '中等饱和度',
  tonal_style: '中等对比度，自然影调响应',
  sound_direction: '无背景音乐',
  negative_directions: [
    '画面崩坏', '低清晰度模糊', '主体消失', '构图混乱',
    '过度曝光', '曝光不足', '噪点', '压缩伪影',
  ],
}

const PROJECT_PRESET_VALUES: Record<string, Pick<ProductionConfig, 'preset_id' | 'aspect_ratio'>> = {
  vertical_drama: { preset_id: 'seedance_vertical_drama', aspect_ratio: '9:16' },
  horizontal_drama: { preset_id: 'seedance_horizontal_drama', aspect_ratio: '16:9' },
  film: { preset_id: 'cinematic_film', aspect_ratio: '2.39:1' },
  short: { preset_id: 'cinematic_short', aspect_ratio: '16:9' },
}

export function projectPreset(projectType: string, language: ProjectWorkingLanguage = 'en', preserve?: ProductionConfig): ProductionConfig {
  const source = {
    ...(language === 'zh-CN' ? SKILL_BASELINE_ZH : SKILL_BASELINE_EN),
    ...(PROJECT_PRESET_VALUES[projectType] || PROJECT_PRESET_VALUES.vertical_drama),
  }
  return {
    ...source,
    genres: preserve ? [...preserve.genres] : [...source.genres],
    reference_works: preserve ? [...preserve.reference_works] : [...source.reference_works],
    negative_directions: [...source.negative_directions],
  }
}

export function productionConfigFrom(value: Record<string, unknown> | undefined, projectType?: string): ProductionConfig {
  const source = ((value as ProjectConfig | undefined)?.production || {}) as Partial<ProductionConfig>
  const language = projectWorkingLanguage(value)
  return {
    ...(projectType ? projectPreset(projectType, language) : emptyProductionConfig()),
    ...source,
    genres: Array.isArray(source.genres) ? source.genres : [],
    reference_works: Array.isArray(source.reference_works) ? source.reference_works : [],
    negative_directions: Array.isArray(source.negative_directions) ? source.negative_directions : [],
  }
}

export function projectWorkingLanguage(value: Record<string, unknown> | undefined, fallback: ProjectWorkingLanguage = 'en'): ProjectWorkingLanguage {
  return (value as ProjectConfig | undefined)?.working_language === 'zh-CN' ? 'zh-CN'
    : (value as ProjectConfig | undefined)?.working_language === 'en' ? 'en' : fallback
}

export function compactProjectConfig(existing: Record<string, unknown> | undefined, production: ProductionConfig, workingLanguage: ProjectWorkingLanguage): ProjectConfig {
  const base = { ...(existing || {}) }
  return {
    ...base,
    working_language: workingLanguage,
    production: {
      ...production,
      genres: [...production.genres],
      reference_works: [...production.reference_works],
      negative_directions: [...production.negative_directions],
    },
  }
}
