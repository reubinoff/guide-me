// API configuration
export const API_CONFIG = {
  baseUrl: import.meta.env.VITE_API_BASE_URL || 'https://example.com',
  useMock: import.meta.env.VITE_USE_MOCK === 'true' || import.meta.env.DEV,
} as const




