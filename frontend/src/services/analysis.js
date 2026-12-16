// Implement this adapter with the authenticated student's latest analysis when the API is available.
// A successful empty response should use status "empty". A failed request should reject.
export const analysisService = {
  async getOverview() {
    return { status: 'unavailable' }
  },
}
