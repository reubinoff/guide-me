import type { User } from '../types'
import { API_CONFIG } from './config'

const TOKEN_KEY = 'guide-me-auth-token'

/**
 * Get the URL for initiating Google OAuth login
 */
export function getAuthUrl(): string {
  return `${API_CONFIG.baseUrl}/auth/login`
}

/**
 * Get stored authentication token from localStorage
 */
export function getStoredToken(): string | null {
  try {
    const token = localStorage.getItem(TOKEN_KEY)
    console.log('[authApi] getStoredToken:', token ? token.substring(0, 20) + '...' : 'null')
    return token
  } catch (error) {
    console.error('[authApi] Error getting stored token:', error)
    return null
  }
}

/**
 * Store authentication token in localStorage
 */
export function setStoredToken(token: string): void {
  try {
    console.log('[authApi] setStoredToken called, token length:', token.length)
    localStorage.setItem(TOKEN_KEY, token)
    console.log('[authApi] Token stored successfully in localStorage')
    // Verify it was stored
    const stored = localStorage.getItem(TOKEN_KEY)
    console.log('[authApi] Verification - token in localStorage:', stored ? 'YES' : 'NO')
  } catch (error) {
    console.error('[authApi] Failed to store auth token:', error)
  }
}

/**
 * Clear authentication token from localStorage
 */
export function clearStoredToken(): void {
  try {
    localStorage.removeItem(TOKEN_KEY)
  } catch (error) {
    console.error('Failed to clear auth token:', error)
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
 */
export function handleAuthCallback(token: string): User | null {
  if (!token) {
    console.error('No token provided in callback')
    return null
  }

  // Check if token is expired
  if (isTokenExpired(token)) {
    console.error('Token is expired')
    return null
  }

  // Store the token
  setStoredToken(token)

  // Decode and return user info
  return decodeToken(token)
}

/**
 * Logout user by clearing stored token
 */
export function logout(): void {
  clearStoredToken()
}

/**
 * Fetch user info from the backend
 */
export async function getUserInfo(token: string): Promise<User> {
  const response = await fetch(`${API_CONFIG.baseUrl}/users/get-user-info`, {
    method: 'GET',
    headers: {
      'Content-Type': 'application/json',
      'Authorization': `Bearer ${token}`,
    },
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
  }
}
