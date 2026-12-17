import { requestJson } from './api'

function publicUser(data) {
  if (!data?.id || typeof data.full_name !== 'string' || !data.full_name ||
      typeof data.email !== 'string' || data.is_active !== true) {
    throw new Error('The service could not confirm an active account.')
  }
  return { id: data.id, fullName: data.full_name, email: data.email }
}

export const authService = {
  async signup({ fullName, email, password }, signal) {
    const data = await requestJson('auth/signup', {
      method: 'POST', body: { full_name: fullName, email, password }, expectedStatus: 201, signal,
    })
    return publicUser(data)
  },
  async login({ email, password }, signal) {
    const data = await requestJson('auth/login', {
      method: 'POST', body: { email, password }, expectedStatus: 200, signal,
    })
    if (data?.token_type !== 'bearer' || typeof data.access_token !== 'string' || !data.access_token ||
        !Number.isSafeInteger(data.expires_in) || data.expires_in <= 0) {
      throw new Error('The service could not confirm a login credential.')
    }
    return data
  },
  async getCurrentUser(token, signal) {
    return publicUser(await requestJson('auth/me', { token, signal, expectedStatus: 200 }))
  },
}
