interface ApiResponse<T> {
  code: number
  message: string
  success: boolean
  data: T
}

export function resolveApiUrl(path: string): string {
  if (!path) {
    return ''
  }
  if (/^https?:\/\//i.test(path)) {
    return path
  }
  return path.startsWith('/') ? path : `/${path}`
}

export async function requestJson<T>(url: string, options?: RequestInit): Promise<T> {
  const response = await fetch(resolveApiUrl(url), options)
  const text = await response.text()
  const payload = text ? JSON.parse(text) as ApiResponse<T> : null

  if (!response.ok || !payload?.success || payload.code !== 0) {
    const message = payload?.message || `Request failed: ${response.status}`
    throw new Error(message)
  }

  return payload.data
}
