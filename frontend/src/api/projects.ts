import { api } from './client'

export interface ProjectMember {
  user_id: string
  role: 'owner' | 'editor' | 'viewer'
  added_at: string
}

export interface Project {
  project_id: string
  name: string
  project_type: string
  description: string
  owner_id: string
  members: Record<string, ProjectMember>
  config: Record<string, unknown>
  created_at: string
  updated_at: string
}

export async function listProjects(): Promise<Project[]> {
  const response = await api.get('/api/projects/')
  return response.data.projects
}

export async function createProject(data: {
  name: string
  project_type: string
  description: string
}): Promise<Project> {
  const response = await api.post('/api/projects/', data)
  return response.data.project
}

export async function addProjectMember(
  projectId: string,
  email: string,
  role: 'editor' | 'viewer',
): Promise<Project> {
  const response = await api.post(`/api/projects/${projectId}/members`, { email, role })
  return response.data.project
}
