import { api } from './client'

export interface SystemResourceStatus {
  status: 'ready' | 'performance_limited'
  limited_resources: string[]
  sampled_at: string
  resources: {
    cpu_percent: number
    memory_percent: number
    memory_used_bytes: number
    memory_total_bytes: number
    disk_percent: number
    disk_used_bytes: number
    disk_total_bytes: number
    disk_read_bytes_per_second: number
    disk_write_bytes_per_second: number
    disk_io_busy_percent: number
  }
  thresholds: {
    cpu_percent: number
    memory_percent: number
    disk_percent: number
    disk_io_busy_percent: number
  }
}

export async function getSystemResourceStatus(): Promise<SystemResourceStatus> {
  const response = await api.get('/api/system/resources')
  return response.data
}

export async function getSystemInfo(): Promise<{ name: string; version: string }> {
  const response = await api.get('/api/system/info')
  return response.data
}
