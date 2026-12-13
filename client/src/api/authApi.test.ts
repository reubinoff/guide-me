import { describe, it, expect, beforeEach, afterEach, vi } from 'vitest'
import {
  getAuthUrl,
  getStoredToken,
  setStoredToken,
  clearStoredToken,
  decodeToken,
  isTokenExpired,
  handleAuthCallback,
  getUserInfo,
  updateUserLanguage,
} from './authApi'
import { API_CONFIG } from './config'
import type { User } from '../types'

describe('authApi', () => {
  beforeEach(() => {
    // Clear localStorage before each test
    localStorage.clear()
    // Clear all mocks
    vi.clearAllMocks()
  })

  afterEach(() => {
    localStorage.clear()
  })

  describe('getAuthUrl', () => {
    it('should return the correct OAuth login URL', () => {
      const url = getAuthUrl()
      expect(url).toBe(`${API_CONFIG.baseUrl}/auth/login`)
    })
  })

  describe('localStorage operations', () => {
    describe('setStoredToken', () => {
      it('should store token in localStorage', () => {
        const token = 'test-token-12345'
        setStoredToken(token)

        const stored = localStorage.getItem('guide-me-access-token')
        expect(stored).toBe(token)
      })

    })

    describe('getStoredToken', () => {
      it('should retrieve token from localStorage', () => {
        const token = 'stored-token-67890'
        localStorage.setItem('guide-me-access-token', token)

        const retrieved = getStoredToken()
        expect(retrieved).toBe(token)
      })

      it('should return null if no token exists', () => {
        const retrieved = getStoredToken()
        expect(retrieved).toBeNull()
      })

    })

    describe('clearStoredToken', () => {
      it('should remove token from localStorage', () => {
        localStorage.setItem('guide-me-access-token', 'token-to-clear')

        clearStoredToken()

        const retrieved = localStorage.getItem('guide-me-access-token')
        expect(retrieved).toBeNull()
      })

    })
  })

  describe('decodeToken', () => {
    it('should decode a valid JWT token', () => {
      // Create a mock JWT token
      const payload = {
        email: 'test@example.com',
        name: 'Test User',
        google_id: '123456789',
        exp: Math.floor(Date.now() / 1000) + 3600,
      }
      const header = btoa(JSON.stringify({ alg: 'HS256', typ: 'JWT' }))
      const body = btoa(JSON.stringify(payload))
      const signature = 'fake-signature'
      const token = `${header}.${body}.${signature}`

      const decoded = decodeToken(token)

      expect(decoded).toEqual({
        email: 'test@example.com',
        name: 'Test User',
        google_id: '123456789',
      })
    })

    it('should return null for invalid token format', () => {
      const invalidToken = 'not.a.valid.jwt.token'
      const decoded = decodeToken(invalidToken)
      expect(decoded).toBeNull()
    })

    it('should return null for token with invalid base64', () => {
      const invalidToken = 'header.!!!invalid-base64!!!.signature'
      const decoded = decodeToken(invalidToken)
      expect(decoded).toBeNull()
    })

    it('should return null for malformed token', () => {
      const malformedToken = 'only-one-part'
      const decoded = decodeToken(malformedToken)
      expect(decoded).toBeNull()
    })

    it('should handle decoding errors gracefully', () => {
      const consoleErrorSpy = vi.spyOn(console, 'error').mockImplementation(() => {})
      const invalidToken = 'header.body.signature'

      const decoded = decodeToken(invalidToken)

      expect(decoded).toBeNull()
      expect(consoleErrorSpy).toHaveBeenCalled()
      consoleErrorSpy.mockRestore()
    })
  })

  describe('isTokenExpired', () => {
    it('should return false for valid non-expired token', () => {
      const futureTime = Math.floor(Date.now() / 1000) + 3600 // 1 hour from now
      const payload = {
        email: 'test@example.com',
        name: 'Test User',
        google_id: '123456789',
        exp: futureTime,
      }
      const header = btoa(JSON.stringify({ alg: 'HS256', typ: 'JWT' }))
      const body = btoa(JSON.stringify(payload))
      const token = `${header}.${body}.signature`

      expect(isTokenExpired(token)).toBe(false)
    })

    it('should return true for expired token', () => {
      const pastTime = Math.floor(Date.now() / 1000) - 3600 // 1 hour ago
      const payload = {
        email: 'test@example.com',
        name: 'Test User',
        google_id: '123456789',
        exp: pastTime,
      }
      const header = btoa(JSON.stringify({ alg: 'HS256', typ: 'JWT' }))
      const body = btoa(JSON.stringify(payload))
      const token = `${header}.${body}.signature`

      expect(isTokenExpired(token)).toBe(true)
    })

    it('should return true for token without exp field', () => {
      const payload = {
        email: 'test@example.com',
        name: 'Test User',
        google_id: '123456789',
      }
      const header = btoa(JSON.stringify({ alg: 'HS256', typ: 'JWT' }))
      const body = btoa(JSON.stringify(payload))
      const token = `${header}.${body}.signature`

      expect(isTokenExpired(token)).toBe(true)
    })

    it('should return true for malformed token', () => {
      expect(isTokenExpired('invalid-token')).toBe(true)
      expect(isTokenExpired('not.valid')).toBe(true)
      expect(isTokenExpired('')).toBe(true)
    })
  })

  describe('handleAuthCallback', () => {
    it('should store token and return decoded user for valid token', () => {
      const futureTime = Math.floor(Date.now() / 1000) + 3600
      const payload = {
        email: 'callback@example.com',
        name: 'Callback User',
        google_id: '987654321',
        exp: futureTime,
      }
      const header = btoa(JSON.stringify({ alg: 'HS256', typ: 'JWT' }))
      const body = btoa(JSON.stringify(payload))
      const token = `${header}.${body}.signature`
      const refreshToken = 'refresh-token'

      const user = handleAuthCallback(token, refreshToken)

      expect(user).toEqual({
        email: 'callback@example.com',
        name: 'Callback User',
        google_id: '987654321',
      })
      expect(localStorage.getItem('guide-me-access-token')).toBe(token)
      expect(localStorage.getItem('guide-me-refresh-token')).toBe(refreshToken)
    })

    it('should return null and not store token if token is empty', () => {
      const consoleErrorSpy = vi.spyOn(console, 'error').mockImplementation(() => {})

      const user = handleAuthCallback('', null)

      expect(user).toBeNull()
      expect(localStorage.getItem('guide-me-access-token')).toBeNull()
      expect(consoleErrorSpy).toHaveBeenCalledWith('No access token provided in callback')
      consoleErrorSpy.mockRestore()
    })

    it('should return null and not store expired token', () => {
      const consoleErrorSpy = vi.spyOn(console, 'error').mockImplementation(() => {})
      const pastTime = Math.floor(Date.now() / 1000) - 3600
      const payload = {
        email: 'expired@example.com',
        name: 'Expired User',
        google_id: '111111111',
        exp: pastTime,
      }
      const header = btoa(JSON.stringify({ alg: 'HS256', typ: 'JWT' }))
      const body = btoa(JSON.stringify(payload))
      const token = `${header}.${body}.signature`

      const user = handleAuthCallback(token, null)

      expect(user).toBeNull()
      expect(localStorage.getItem('guide-me-access-token')).toBeNull()
      expect(consoleErrorSpy).toHaveBeenCalledWith('Token is expired')
      consoleErrorSpy.mockRestore()
    })
  })

  describe('getUserInfo', () => {
    it('should fetch user info from API with valid token', async () => {
      const mockUser: User = {
        email: 'api@example.com',
        name: 'API User',
        google_id: '555555555',
        picture: 'https://example.com/photo.jpg',
      }

      // Mock fetch
      globalThis.fetch = vi.fn().mockResolvedValue({
        ok: true,
        json: async () => mockUser,
      })

      const token = 'valid-token'
      const user = await getUserInfo(token)

      expect(user).toEqual(mockUser)
      expect(globalThis.fetch).toHaveBeenCalledWith(
        `${API_CONFIG.baseUrl}/users/get-user-info`,
        {
          method: 'GET',
          credentials: 'include', // HTTP-only cookie auth
          headers: {
            'Content-Type': 'application/json',
            'Authorization': `Bearer ${token}`,
          },
        }
      )
    })

    it('should throw error if API request fails', async () => {
      // Mock fetch to return error response
      globalThis.fetch = vi.fn().mockResolvedValue({
        ok: false,
        status: 401,
      })

      const token = 'invalid-token'

      await expect(getUserInfo(token)).rejects.toThrow('Failed to fetch user info')
    })

    it('should throw error if network request fails', async () => {
      // Mock fetch to throw network error
      globalThis.fetch = vi.fn().mockRejectedValue(new Error('Network error'))

      const token = 'valid-token'

      await expect(getUserInfo(token)).rejects.toThrow('Network error')
    })
  })

  describe('updateUserLanguage', () => {
    it('should update user language and return updated user info', async () => {
      const mockUser: User = {
        email: 'api@example.com',
        name: 'API User',
        google_id: '555555555',
        picture: 'https://example.com/photo.jpg',
        preferred_language: 'he',
      }

      // Mock fetch
      globalThis.fetch = vi.fn().mockResolvedValue({
        ok: true,
        json: async () => mockUser,
      })

      const token = 'valid-token'
      const language = 'he'
      const user = await updateUserLanguage(token, language)

      expect(user).toEqual(mockUser)
      expect(user.preferred_language).toBe('he')
      expect(globalThis.fetch).toHaveBeenCalledWith(
        `${API_CONFIG.baseUrl}/users/update-preferred-language`,
        {
          method: 'PUT',
          credentials: 'include', // HTTP-only cookie auth
          headers: {
            'Content-Type': 'application/json',
            'Authorization': `Bearer ${token}`,
          },
          body: JSON.stringify(language),
        }
      )
    })

    it('should throw error if API request fails', async () => {
      // Mock fetch to return error response
      globalThis.fetch = vi.fn().mockResolvedValue({
        ok: false,
        status: 400,
        json: async () => ({ detail: 'Invalid language code' }),
      })

      const token = 'valid-token'
      const language = 'invalid'

      await expect(updateUserLanguage(token, language)).rejects.toThrow('Invalid language code')
    })

    it('should throw default error message if API error has no detail', async () => {
      // Mock fetch to return error response without detail
      globalThis.fetch = vi.fn().mockResolvedValue({
        ok: false,
        status: 500,
        json: async () => ({}),
      })

      const token = 'valid-token'
      const language = 'en'

      await expect(updateUserLanguage(token, language)).rejects.toThrow('Failed to update language preference')
    })

    it('should throw error if network request fails', async () => {
      // Mock fetch to throw network error
      globalThis.fetch = vi.fn().mockRejectedValue(new Error('Network error'))

      const token = 'valid-token'
      const language = 'en'

      await expect(updateUserLanguage(token, language)).rejects.toThrow('Network error')
    })
  })
})

