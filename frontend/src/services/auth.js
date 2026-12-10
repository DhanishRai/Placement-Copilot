// Replace these adapters with backend calls when authentication is connected.
async function unavailable() {
  throw new Error('Authentication is not connected yet.')
}

export const authService = {
  login: unavailable,       // { email, password, remember }
  signup: unavailable,      // { fullName, email, password }
  resetPassword: unavailable, // { email }
}
