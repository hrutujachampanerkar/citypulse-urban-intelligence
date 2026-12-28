const API_BASE = import.meta.env.VITE_API_BASE || '/api/v1'

async function request<T>(path: string, options?: RequestInit): Promise<T> {
  const res = await fetch(`${API_BASE}${path}`, {
    headers: { 'Content-Type': 'application/json', ...(options?.headers || {}) },
    ...options,
  })
  if (!res.ok) {
    const text = await res.text()
    throw new Error(`API ${res.status}: ${text || res.statusText}`)
  }
  return res.json()
}

export const api = {
  health: () => request<any>('/health'),
  overview: () => request<any>('/dashboard/overview'),
  locations: () => request<any>('/locations'),
  traffic: (zone?: string, condition?: string, hours = 24) => {
    const params = new URLSearchParams({ hours: String(hours) })
    if (zone && zone !== 'All') params.set('zone', zone)
    if (condition && condition !== 'All') params.set('condition', condition)
    return request<any>(`/traffic?${params.toString()}`)
  },
  environment: (hours = 24) => request<any>(`/environment?hours=${hours}`),
  mobility: (mode?: string) => {
    const params = new URLSearchParams()
    if (mode && mode !== 'All') params.set('mode', mode)
    return request<any>(`/mobility?${params.toString()}`)
  },
  alerts: (status?: string, severity?: string, category?: string) => {
    const params = new URLSearchParams()
    if (status && status !== 'All') params.set('status', status)
    if (severity && severity !== 'All') params.set('severity', severity)
    if (category && category !== 'All') params.set('category', category)
    return request<any>(`/alerts?${params.toString()}`)
  },
  updateAlert: (id: number, status: string, resolution_note?: string) =>
    request<any>(`/alerts/${id}`, {
      method: 'PATCH',
      body: JSON.stringify({ status, resolution_note }),
    }),
  analyticsOverview: (days = 7) => request<any>(`/analytics/overview?days=${days}`),
  historical: (days = 7) => request<any>(`/analytics/historical?days=${days}`),
  reportTypes: () => request<any>('/reports/types'),
  reportPreview: (reportType: string, days = 7) =>
    request<any>(`/reports/preview/${reportType}?days=${days}`),
  reportExportUrl: (reportType: string, format: string, days = 7) =>
    `${API_BASE}/reports/export/${reportType}?format=${format}&days=${days}`,
  sources: () => request<any>('/sources'),
  triggerIngestion: (source_key?: string) =>
    request<any>('/ingestion/run', {
      method: 'POST',
      body: JSON.stringify({ source_key: source_key || null }),
    }),
}
