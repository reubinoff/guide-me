// API configuration
const getBaseUrl = () => {
  // In development or test mode, use localhost:8000 directly
  // (cookies with SameSite=none allow cross-origin requests)
  if (import.meta.env.MODE === 'development' || import.meta.env.MODE === 'test') {
    return 'http://localhost:8000';
  }
  // Otherwise use the environment variable or default production URL
  return import.meta.env.VITE_API_BASE_URL || 'https://api.guide-me.reubinoff.com';
};

export const API_CONFIG = {
  baseUrl: getBaseUrl(),
  useMock: import.meta.env.VITE_USE_MOCK === 'true',
} as const
