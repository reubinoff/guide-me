// API configuration
export const API_CONFIG = {
  baseUrl: import.meta.env.VITE_API_BASE_URL || 'https://api.guide-me.reubinoff.com',
  useMock: import.meta.env.VITE_USE_MOCK === 'true',
} as const




