// API configuration
const getBaseUrl = () => {
  // In development mode, use relative URLs (requests go through Vite proxy)
  if (import.meta.env.MODE === 'development') {
    return '';
  }
  // In test mode, use localhost:8000 directly
  // if (import.meta.env.MODE === 'test') {
  //   return 'http://localhost:8000';
  // }
  // Otherwise use the environment variable or default production URL
  return import.meta.env.VITE_API_BASE_URL || 'https://api.guide-me.reubinoff.com';
};

export const API_CONFIG = {
  baseUrl: getBaseUrl(),
  useMock: import.meta.env.VITE_USE_MOCK === 'true',
} as const
