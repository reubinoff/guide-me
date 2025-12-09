import { describe, it, expect, beforeEach, afterEach, vi } from 'vitest'
import { renderHook, waitFor, act } from '@testing-library/react'
import { useContext } from 'react'
import { AuthProvider, AuthContext } from './AuthContext'
import * as authApi from '../api/authApi'
import type { ReactNode } from 'react'
import type { User } from '../types'

// Mock the auth API
vi.mock('../api/authApi', () => ({
  getStoredToken: vi.fn(),
  getStoredRefreshToken: vi.fn(),
  setStoredToken: vi.fn(),
  storeTokenPair: vi.fn(),
  clearStoredToken: vi.fn(),
  decodeToken: vi.fn(),
  isTokenExpired: vi.fn(),
  isTokenExpiringSoon: vi.fn(),
  getAuthUrl: vi.fn(() => 'http://localhost:8000/auth/login'),
  getUserInfo: vi.fn(),
  refreshAccessToken: vi.fn(),
  logout: vi.fn(),
}))

describe('AuthContext', () => {
  const mockUser: User = {
    email: 'test@example.com',
    name: 'Test User',
    google_id: '123456789',
    picture: 'https://example.com/photo.jpg',
  }

  const mockToken = 'mock-jwt-token'

  beforeEach(() => {
    localStorage.clear()
    vi.clearAllMocks()
    // Suppress console.log and console.error in tests
    vi.spyOn(console, 'log').mockImplementation(() => {})
    vi.spyOn(console, 'error').mockImplementation(() => {})
  })

  afterEach(() => {
    vi.restoreAllMocks()
  })

  const wrapper = ({ children }: { children: ReactNode }) => (
    <AuthProvider>{children}</AuthProvider>
  )

  describe('initialization', () => {
    it('should complete initialization when no token is stored', async () => {
      vi.mocked(authApi.getStoredToken).mockReturnValue(null)

      const { result } = renderHook(() => {
        const context = useContext(AuthContext)
        if (!context) throw new Error('AuthContext not available')
        return context
      }, { wrapper })

      await waitFor(() => {
        expect(result.current.isLoading).toBe(false)
      })

      expect(result.current.isAuthenticated).toBe(false)
      expect(result.current.user).toBeNull()
      expect(result.current.token).toBeNull()
    })

    it('should restore auth state from localStorage on mount with valid token', async () => {
      const decodedUser = {
        email: mockUser.email,
        name: mockUser.name,
        google_id: mockUser.google_id,
      }

      vi.mocked(authApi.getStoredToken).mockReturnValue(mockToken)
      vi.mocked(authApi.isTokenExpired).mockReturnValue(false)
      vi.mocked(authApi.decodeToken).mockReturnValue(decodedUser)
      vi.mocked(authApi.getUserInfo).mockResolvedValue(mockUser)

      const { result } = renderHook(() => {
        const context = useContext(AuthContext)
        if (!context) throw new Error('AuthContext not available')
        return context
      }, { wrapper })

      await waitFor(() => {
        expect(result.current.isLoading).toBe(false)
      })

      expect(result.current.isAuthenticated).toBe(true)
      expect(result.current.user).toEqual(mockUser)
      expect(result.current.token).toBe(mockToken)
    })

    it('should clear expired token on mount', async () => {
      vi.mocked(authApi.getStoredToken).mockReturnValue(mockToken)
      vi.mocked(authApi.isTokenExpired).mockReturnValue(true)

      const { result } = renderHook(() => {
        const context = useContext(AuthContext)
        if (!context) throw new Error('AuthContext not available')
        return context
      }, { wrapper })

      await waitFor(() => {
        expect(result.current.isLoading).toBe(false)
      })

      expect(authApi.clearStoredToken).toHaveBeenCalled()
      expect(result.current.isAuthenticated).toBe(false)
      expect(result.current.user).toBeNull()
    })

    it('should handle invalid token on mount', async () => {
      vi.mocked(authApi.getStoredToken).mockReturnValue(mockToken)
      vi.mocked(authApi.isTokenExpired).mockReturnValue(false)
      vi.mocked(authApi.decodeToken).mockReturnValue(null)

      const { result } = renderHook(() => {
        const context = useContext(AuthContext)
        if (!context) throw new Error('AuthContext not available')
        return context
      }, { wrapper })

      await waitFor(() => {
        expect(result.current.isLoading).toBe(false)
      })

      expect(authApi.clearStoredToken).toHaveBeenCalled()
      expect(result.current.isAuthenticated).toBe(false)
    })

    it('should fallback to decoded user if getUserInfo fails', async () => {
      const decodedUser = {
        email: mockUser.email,
        name: mockUser.name,
        google_id: mockUser.google_id,
      }

      vi.mocked(authApi.getStoredToken).mockReturnValue(mockToken)
      vi.mocked(authApi.isTokenExpired).mockReturnValue(false)
      vi.mocked(authApi.decodeToken).mockReturnValue(decodedUser)
      vi.mocked(authApi.getUserInfo).mockRejectedValue(new Error('API error'))

      const { result } = renderHook(() => {
        const context = useContext(AuthContext)
        if (!context) throw new Error('AuthContext not available')
        return context
      }, { wrapper })

      await waitFor(() => {
        expect(result.current.isLoading).toBe(false)
      })

      expect(result.current.isAuthenticated).toBe(true)
      expect(result.current.user).toEqual(decodedUser)
    })
  })

  describe('login', () => {
    it('should redirect to OAuth URL', () => {
      vi.mocked(authApi.getStoredToken).mockReturnValue(null)

      // Mock window.location.href
      const hrefSpy = vi.fn()
      Object.defineProperty(window, 'location', {
        value: { href: '' },
        writable: true,
        configurable: true,
      })
      Object.defineProperty(window.location, 'href', {
        set: hrefSpy,
        get: () => hrefSpy.mock.calls[hrefSpy.mock.calls.length - 1]?.[0] || '',
      })

      const { result } = renderHook(() => {
        const context = useContext(AuthContext)
        if (!context) throw new Error('AuthContext not available')
        return context
      }, { wrapper })

      act(() => {
        result.current.login()
      })

      expect(hrefSpy).toHaveBeenCalledWith('http://localhost:8000/auth/login')
    })
  })

  describe('logout', () => {
    it('should clear user state and localStorage', async () => {
      const decodedUser = {
        email: mockUser.email,
        name: mockUser.name,
        google_id: mockUser.google_id,
      }

      vi.mocked(authApi.getStoredToken).mockReturnValue(mockToken)
      vi.mocked(authApi.isTokenExpired).mockReturnValue(false)
      vi.mocked(authApi.decodeToken).mockReturnValue(decodedUser)
      vi.mocked(authApi.getUserInfo).mockResolvedValue(mockUser)

      const { result } = renderHook(() => {
        const context = useContext(AuthContext)
        if (!context) throw new Error('AuthContext not available')
        return context
      }, { wrapper })

      await waitFor(() => {
        expect(result.current.isLoading).toBe(false)
      })

      expect(result.current.isAuthenticated).toBe(true)

      await act(async () => {
        await result.current.logout()
      })

      expect(authApi.logout).toHaveBeenCalled()
      expect(result.current.user).toBeNull()
      expect(result.current.token).toBeNull()
      expect(result.current.isAuthenticated).toBe(false)
    })
  })

  describe('setToken', () => {
    it('should set token and update user state', async () => {
      vi.mocked(authApi.getStoredToken).mockReturnValue(null)

      const decodedUser = {
        email: mockUser.email,
        name: mockUser.name,
        google_id: mockUser.google_id,
      }

      vi.mocked(authApi.decodeToken).mockReturnValue(decodedUser)
      vi.mocked(authApi.getUserInfo).mockResolvedValue(mockUser)

      const { result } = renderHook(() => {
        const context = useContext(AuthContext)
        if (!context) throw new Error('AuthContext not available')
        return context
      }, { wrapper })

      await waitFor(() => {
        expect(result.current.isLoading).toBe(false)
      })

      await act(async () => {
        await result.current.setToken(mockToken)
      })

      await waitFor(() => {
        expect(result.current.isAuthenticated).toBe(true)
      })

      expect(authApi.setStoredToken).toHaveBeenCalledWith(mockToken)
      expect(authApi.getUserInfo).toHaveBeenCalledWith(mockToken)
      expect(result.current.user).toEqual(mockUser)
      expect(result.current.token).toBe(mockToken)
    })

    it('should handle setToken with invalid token', async () => {
      vi.mocked(authApi.getStoredToken).mockReturnValue(null)
      vi.mocked(authApi.decodeToken).mockReturnValue(null)

      const { result } = renderHook(() => {
        const context = useContext(AuthContext)
        if (!context) throw new Error('AuthContext not available')
        return context
      }, { wrapper })

      await waitFor(() => {
        expect(result.current.isLoading).toBe(false)
      })

      await act(async () => {
        await result.current.setToken('invalid-token')
      })

      await waitFor(() => {
        expect(result.current.isLoading).toBe(false)
      })

      expect(result.current.isAuthenticated).toBe(false)
      expect(result.current.user).toBeNull()
    })

    it('should fallback to decoded user if getUserInfo fails during setToken', async () => {
      vi.mocked(authApi.getStoredToken).mockReturnValue(null)

      const decodedUser = {
        email: mockUser.email,
        name: mockUser.name,
        google_id: mockUser.google_id,
      }

      vi.mocked(authApi.decodeToken).mockReturnValue(decodedUser)
      vi.mocked(authApi.getUserInfo).mockRejectedValue(new Error('API error'))

      const { result } = renderHook(() => {
        const context = useContext(AuthContext)
        if (!context) throw new Error('AuthContext not available')
        return context
      }, { wrapper })

      await waitFor(() => {
        expect(result.current.isLoading).toBe(false)
      })

      await act(async () => {
        await result.current.setToken(mockToken)
      })

      await waitFor(() => {
        expect(result.current.isAuthenticated).toBe(true)
      })

      expect(result.current.user).toEqual(decodedUser)
    })

    it('should keep loading state while setting token', async () => {
      vi.mocked(authApi.getStoredToken).mockReturnValue(null)

      const decodedUser = {
        email: mockUser.email,
        name: mockUser.name,
        google_id: mockUser.google_id,
      }

      vi.mocked(authApi.decodeToken).mockReturnValue(decodedUser)
      vi.mocked(authApi.getUserInfo).mockImplementation(
        () => new Promise(resolve => setTimeout(() => resolve(mockUser), 100))
      )

      const { result } = renderHook(() => {
        const context = useContext(AuthContext)
        if (!context) throw new Error('AuthContext not available')
        return context
      }, { wrapper })

      await waitFor(() => {
        expect(result.current.isLoading).toBe(false)
      })

      // Start setting token
      act(() => {
        result.current.setToken(mockToken)
      })

      // Should be loading while setting token
      await waitFor(() => {
        expect(result.current.isLoading).toBe(true)
      })

      // Wait for completion
      await waitFor(() => {
        expect(result.current.isLoading).toBe(false)
      }, { timeout: 2000 })

      expect(result.current.isAuthenticated).toBe(true)
    })
  })

  describe('isAuthenticated', () => {
    it('should return false when user or token is missing', async () => {
      vi.mocked(authApi.getStoredToken).mockReturnValue(null)

      const { result } = renderHook(() => {
        const context = useContext(AuthContext)
        if (!context) throw new Error('AuthContext not available')
        return context
      }, { wrapper })

      await waitFor(() => {
        expect(result.current.isLoading).toBe(false)
      })

      expect(result.current.isAuthenticated).toBe(false)
    })

    it('should return true when both user and token are present', async () => {
      const decodedUser = {
        email: mockUser.email,
        name: mockUser.name,
        google_id: mockUser.google_id,
      }

      vi.mocked(authApi.getStoredToken).mockReturnValue(mockToken)
      vi.mocked(authApi.isTokenExpired).mockReturnValue(false)
      vi.mocked(authApi.decodeToken).mockReturnValue(decodedUser)
      vi.mocked(authApi.getUserInfo).mockResolvedValue(mockUser)

      const { result } = renderHook(() => {
        const context = useContext(AuthContext)
        if (!context) throw new Error('AuthContext not available')
        return context
      }, { wrapper })

      await waitFor(() => {
        expect(result.current.isLoading).toBe(false)
      })

      expect(result.current.isAuthenticated).toBe(true)
    })
  })
})

