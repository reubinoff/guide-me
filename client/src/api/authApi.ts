import type { User } from '../types'
import { API_CONFIG } from './config'

const ACCESS_TOKEN_KEY = 'guide-me-access-token'
const REFRESH_TOKEN_KEY = 'guide-me-refresh-token'
// Legacy key for migration
const LEGACY_TOKEN_KEY = 'guide-me-auth-token'
// Placeholder value to indicate cookie-based authentication
// Exported so other modules can check for it
export const COOKIE_AUTH_PLACEHOLDER = 'cookie-auth'

// Token pair response from backend
export interface TokenPair {
  access_token: string
  refresh_token: string
  token_type: string
  expires_in: number
}

/**
 * Check if user is authenticated via HTTP-only cookies.
 * This calls the backend to verify the auth cookies are valid.
 * Returns user info if authenticated, null if not.
 */
export async function checkAuthStatus(): Promise<User | null> {
  try {
    const response = await fetch(`${API_CONFIG.baseUrl}/users/get-user-info`, {
      method: 'GET',
      credentials: 'include', // Send HTTP-only cookies
      headers: {
        'Content-Type': 'application/json',
      },
    })

    if (!response.ok) {
      // Not authenticated or token expired
      return null
    }

    const data = await response.json()
    return {
      email: data.email,
      name: data.name,
      google_id: data.google_id,
      picture: data.picture,
      preferred_language: data.preferred_language,
    }
  } catch (error) {
    console.error('[authApi] Error checking auth status:', error)
    return null
  }
}

/**
 * Get the URL for initiating Google OAuth login
 */
export function getAuthUrl(): string {
  return `${API_CONFIG.baseUrl}/auth/login`
}

/**
 * Get stored access token from localStorage
 */
export function getStoredToken(): string | null {
  try {
    // Try new key first, then fall back to legacy key
    let token = localStorage.getItem(ACCESS_TOKEN_KEY)
    if (!token) {
      token = localStorage.getItem(LEGACY_TOKEN_KEY)
      if (token) {
        // Migrate to new key
        localStorage.setItem(ACCESS_TOKEN_KEY, token)
        localStorage.removeItem(LEGACY_TOKEN_KEY)
      }
    }
    return token
  } catch (error) {
    console.error('[authApi] Error getting stored token:', error)
    return null
  }
}

/**
 * Get stored refresh token from localStorage
 */
export function getStoredRefreshToken(): string | null {
  try {
    return localStorage.getItem(REFRESH_TOKEN_KEY)
  } catch (error) {
    console.error('[authApi] Error getting stored refresh token:', error)
    return null
  }
}

/**
 * Store access token in localStorage
 */
export function setStoredToken(token: string): void {
  try {
    localStorage.setItem(ACCESS_TOKEN_KEY, token)
  } catch (error) {
    console.error('[authApi] Failed to store access token:', error)
  }
}

/**
 * Store refresh token in localStorage
 */
export function setStoredRefreshToken(token: string): void {
  try {
    localStorage.setItem(REFRESH_TOKEN_KEY, token)
  } catch (error) {
    console.error('[authApi] Failed to store refresh token:', error)
  }
}

/**
 * Store both tokens
 */
export function storeTokenPair(accessToken: string, refreshToken: string): void {
  setStoredToken(accessToken)
  setStoredRefreshToken(refreshToken)
}

/**
 * Clear all authentication tokens from localStorage
 */
export function clearStoredToken(): void {
  try {
    localStorage.removeItem(ACCESS_TOKEN_KEY)
    localStorage.removeItem(REFRESH_TOKEN_KEY)
    localStorage.removeItem(LEGACY_TOKEN_KEY)
  } catch (error) {
    console.error('Failed to clear auth tokens:', error)
  }
}

/**
 * Decode JWT token to extract user information
 * Note: This does NOT verify the token signature, just decodes the payload
 * Token verification happens on the backend
 */
export function decodeToken(token: string): User | null {
  try {
    // JWT format: header.payload.signature
    const parts = token.split('.')
    if (parts.length !== 3) {
      console.error('Invalid token format')
      return null
    }

    // Decode the payload (second part)
    const payload = JSON.parse(atob(parts[1]))

    // Extract user info from JWT claims
    return {
      email: payload.email,
      name: payload.name,
      google_id: payload.google_id,
    }
  } catch (error) {
    console.error('Failed to decode token:', error)
    return null
  }
}

/**
 * Check if token is expired
 */
export function isTokenExpired(token: string): boolean {
  try {
    const parts = token.split('.')
    if (parts.length !== 3) {
      return true
    }

    const payload = JSON.parse(atob(parts[1]))
    const exp = payload.exp

    if (!exp) {
      return true
    }

    // exp is in seconds, Date.now() is in milliseconds
    return Date.now() >= exp * 1000
  } catch {
    return true
  }
}

/**
 * Handle authentication callback from backend
 * Now handles both access_token and refresh_token from URL params
 */
export function handleAuthCallback(
  accessToken: string,
  refreshToken: string | null
): User | null {
  if (!accessToken) {
    console.error('No access token provided in callback')
    return null
  }

  // Check if token is expired
  if (isTokenExpired(accessToken)) {
    console.error('Token is expired')
    return null
  }

  // Store the tokens
  setStoredToken(accessToken)
  if (refreshToken) {
    setStoredRefreshToken(refreshToken)
  }

  // Decode and return user info
  return decodeToken(accessToken)
}

/**
 * Refresh access token using HTTP-only cookie or provided refresh token.
 * The backend will read the refresh token from the cookie.
 * Returns new token pair if successful.
 */
export async function refreshAccessToken(
  refreshToken?: string
): Promise<TokenPair> {
  const response = await fetch(`${API_CONFIG.baseUrl}/auth/refresh`, {
    method: 'POST',
    credentials: 'include', // Send HTTP-only cookies
    headers: {
      'Content-Type': 'application/json',
    },
    // Include refresh_token in body for backward compatibility
    // Backend will prefer cookie if available
    body: JSON.stringify({ refresh_token: refreshToken || '' }),
  })

  if (!response.ok) {
    const error = await response.json().catch(() => ({}))
    throw new Error(error.detail || 'Failed to refresh token')
  }

  const tokenPair: TokenPair = await response.json()

  // Store the new tokens in localStorage (as backup for non-cookie scenarios)
  storeTokenPair(tokenPair.access_token, tokenPair.refresh_token)

  return tokenPair
}

/**
 * Logout user by revoking tokens on the backend and clearing local storage.
 * Uses HTTP-only cookies for authentication.
 */
export async function logout(
  accessToken: string | null,
  refreshToken: string | null,
  allDevices: boolean = false
): Promise<void> {
  // Always clear local storage
  clearStoredToken()

  // Try to revoke tokens on the backend using cookies
  try {
    const headers: HeadersInit = {
      'Content-Type': 'application/json',
    }

    // Add Authorization header if we have an access token and it's not a placeholder (backward compatibility)
    if (accessToken && accessToken !== COOKIE_AUTH_PLACEHOLDER) {
      headers['Authorization'] = `Bearer ${accessToken}`
    }

    await fetch(`${API_CONFIG.baseUrl}/auth/logout`, {
      method: 'POST',
      credentials: 'include', // Send HTTP-only cookies
      headers,
      body: JSON.stringify({
        refresh_token: refreshToken || '',
        all_devices: allDevices,
      }),
    })
  } catch (error) {
    // Ignore logout errors - tokens are already cleared locally
    console.warn('Failed to logout on server:', error)
  }
}

/**
 * Get remaining time until token expires (in seconds)
 * Returns 0 if token is expired or invalid
 */
export function getTokenExpirationSeconds(token: string): number {
  try {
    const parts = token.split('.')
    if (parts.length !== 3) return 0

    const payload = JSON.parse(atob(parts[1]))
    const exp = payload.exp
    if (!exp) return 0

    const expiresAt = exp * 1000 // Convert to milliseconds
    const remainingMs = expiresAt - Date.now()

    return Math.max(0, Math.floor(remainingMs / 1000))
  } catch {
    return 0
  }
}

/**
 * Check if token is about to expire (within buffer time)
 * Default buffer is 5 minutes (300 seconds)
 */
export function isTokenExpiringSoon(
  token: string,
  bufferSeconds: number = 300
): boolean {
  const remaining = getTokenExpirationSeconds(token)
  return remaining <= bufferSeconds
}

/**
 * Fetch user info from the backend.
 * Uses HTTP-only cookies for authentication.
 * @param token Optional Bearer token for backward compatibility
 */
export async function getUserInfo(token?: string): Promise<User> {
  const headers: HeadersInit = {
    'Content-Type': 'application/json',
  }

  // Add Authorization header if token provided and not a placeholder (backward compatibility)
  if (token && token !== COOKIE_AUTH_PLACEHOLDER) {
    headers['Authorization'] = `Bearer ${token}`
  }

  const response = await fetch(`${API_CONFIG.baseUrl}/users/get-user-info`, {
    method: 'GET',
    credentials: 'include', // Send HTTP-only cookies
    headers,
  })

  if (!response.ok) {
    throw new Error('Failed to fetch user info')
  }

  const data = await response.json()
  return {
    email: data.email,
    name: data.name,
    google_id: data.google_id,
    picture: data.picture,
    preferred_language: data.preferred_language,
  }
}

/**
 * Update user's preferred language on the backend.
 * Uses HTTP-only cookies for authentication.
 * @param token Optional Bearer token for backward compatibility
 */
export async function updateUserLanguage(token: string | undefined, language: string): Promise<User> {
  const headers: HeadersInit = {
    'Content-Type': 'application/json',
  }

  // Add Authorization header if token provided and not a placeholder (backward compatibility)
  if (token && token !== COOKIE_AUTH_PLACEHOLDER) {
    headers['Authorization'] = `Bearer ${token}`
  }

  const response = await fetch(`${API_CONFIG.baseUrl}/users/update-preferred-language`, {
    method: 'PUT',
    credentials: 'include', // Send HTTP-only cookies
    headers,
    body: JSON.stringify(language),
  })

  if (!response.ok) {
    const error = await response.json().catch(() => ({}))
    throw new Error(error.detail || 'Failed to update language preference')
  }

  const data = await response.json()
  return {
    email: data.email,
    name: data.name,
    google_id: data.google_id,
    picture: data.picture,
    preferred_language: data.preferred_language,
  }
}
