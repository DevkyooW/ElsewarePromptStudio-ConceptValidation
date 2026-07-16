import { api } from './client'

export interface OnboardStep {
  id: string
  title: string
  description: string
  required: boolean
}

export interface OnboardStatus {
  completed: boolean
  completed_at: string | null
  completed_steps: string[]
  current_step: string | null
  steps: OnboardStep[]
}

export interface PreflightResult {
  database: boolean
  redis: boolean
  ai_api: boolean
  storage: boolean
  errors: string[]
  all_passed: boolean
}

// Check if onboarding is needed
export async function checkOnboardNeeded(): Promise<{ onboarded: boolean }> {
  const response = await api.get('/api/onboard/check')
  return response.data
}

// Get onboarding status
export async function getOnboardStatus(): Promise<OnboardStatus> {
  const response = await api.get('/api/onboard/status')
  return response.data
}

// Get all steps
export async function getOnboardSteps(): Promise<{
  steps: OnboardStep[]
  completed_steps: string[]
  current_step: string | null
}> {
  const response = await api.get('/api/onboard/steps')
  return response.data
}

// Complete a step
export async function completeStep(
  stepId: string,
  data: Record<string, unknown> = {}
): Promise<{
  status: string
  step_id: string
  next_step: string | null
  completed_steps: string[]
}> {
  const response = await api.post(`/api/onboard/step/${stepId}`, { data })
  return response.data
}

// Run preflight checks
export async function runPreflight(): Promise<PreflightResult> {
  const response = await api.post('/api/onboard/preflight')
  return response.data
}

// Create admin account
export async function createAdmin(
  email: string,
  password: string,
  name: string = 'Admin'
): Promise<void> {
  await api.post('/api/onboard/admin', { email, password, name })
}

// Complete onboarding
export async function completeOnboard(): Promise<void> {
  await api.post('/api/onboard/complete')
}

// Reset onboarding
export async function resetOnboard(): Promise<void> {
  await api.post('/api/onboard/reset')
}
