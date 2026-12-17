// Replace these adapters with backend calls when authentication is connected.
async function unavailable() {
  throw new Error('Authentication is not connected yet.')
}

export const authService = {
  // The backend adapter must return a server-verified user, or null for a guest.
  async getCurrentUser() { return null },
  logout: unavailable,
  login: unavailable,       // { email, password, remember }
  signup: unavailable,      // { fullName, email, password }
  resetPassword: unavailable, // { email }
}
