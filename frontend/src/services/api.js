const baseUrl = (import.meta.env.VITE_API_BASE_URL || (import.meta.env.DEV ? 'http://127.0.0.1:8000/api' : '/api')).replace(/\/+$/, '')

export async function getApiJson(path, { signal } = {}) {
  const response = await fetch(baseUrl + '/' + path.replace(/^\/+/, ''), {
    headers: { Accept: 'application/json' },
    signal,
  })
  if (!response.ok) throw new Error('API request failed (HTTP ' + response.status + ').')
  return response.json()
}

export const getHealth = options => getApiJson('health', options)
