import { describe, it, expect, beforeEach, afterEach, vi } from 'vitest'
import { render, screen, waitFor } from '@testing-library/react'
import { MemoryRouter, Route, Routes, useLocation } from 'react-router-dom'
import { AuthProvider } from '../../contexts/AuthContext'
import { ProtectedRoute } from '../../components/ProtectedRoute'
import { CallbackPage } from '../../pages/CallbackPage'
import * as authApi from '../../api/authApi'
import type { User } from '../../types'

// Mock the auth API
vi.mock('../../api/authApi', () => ({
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
  checkAuthStatus: vi.fn(),
}))

// Component to track navigation
function LocationDisplay() {
  const location = useLocation()
  return <div data-testid="location">{location.pathname + location.search}</div>
}

// Mock pages
function LoginPage() {
  return <div>Login Page</div>
}

function HomePage() {
  return <div>Home Page - Protected Content</div>
}

describe('Authentication Flow Integration', () => {
  const mockUser: User = {
    email: 'test@example.com',
    name: 'Test User',
    google_id: '123456789',
    picture: 'https://example.com/photo.jpg',
  }

  const mockToken = 'eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9.eyJlbWFpbCI6InRlc3RAZXhhbXBsZS5jb20iLCJuYW1lIjoiVGVzdCBVc2VyIiwiZ29vZ2xlX2lkIjoiMTIzNDU2Nzg5In0.signature'

  beforeEach(() => {
    localStorage.clear()
    vi.resetAllMocks()
    // Suppress console logs in tests
    vi.spyOn(console, 'log').mockImplementation(() => {})
    vi.spyOn(console, 'error').mockImplementation(() => {})
  })

  afterEach(() => {
    localStorage.clear()
    vi.restoreAllMocks()
  })

  const renderApp = (initialPath = '/') => {
    return render(
      <MemoryRouter initialEntries={[initialPath]}>
        <AuthProvider>
          <Routes>
            <Route path="/login" element={<LoginPage />} />
            <Route path="/callback" element={<CallbackPage />} />
            <Route
              path="/"
              element={
                <ProtectedRoute>
                  <HomePage />
                </ProtectedRoute>
              }
            />
          </Routes>
          <LocationDisplay />
        </AuthProvider>
      </MemoryRouter>
    )
  }

  describe('Full OAuth Flow', () => {
    it('should complete full authentication flow with cookie-based auth', async () => {
      // Setup mocks for cookie-based callback flow
      vi.mocked(authApi.getStoredToken).mockReturnValue(null)
      vi.mocked(authApi.checkAuthStatus).mockResolvedValue(mockUser)
      vi.mocked(authApi.getUserInfo).mockResolvedValue(mockUser)
      vi.mocked(authApi.isTokenExpired).mockReturnValue(false)

      // Start at callback page (simulating OAuth redirect - tokens now in cookies)
      renderApp('/callback')

      // Should verify auth via cookies
      await waitFor(() => {
        expect(authApi.checkAuthStatus).toHaveBeenCalled()
      })

      // Should navigate to home page
      await waitFor(() => {
        expect(screen.getByText('Home Page - Protected Content')).toBeInTheDocument()
      })

      // Verify we're on the home page
      const locationDisplay = screen.getByTestId('location')
      expect(locationDisplay.textContent).toBe('/')
    })

    it('should handle slow auth status check gracefully', async () => {
      vi.mocked(authApi.getStoredToken).mockReturnValue(null)

      // Simulate slow checkAuthStatus call
      vi.mocked(authApi.checkAuthStatus).mockImplementation(
        () => new Promise(resolve => setTimeout(() => resolve(mockUser), 100))
      )
      vi.mocked(authApi.getUserInfo).mockResolvedValue(mockUser)

      renderApp('/callback')

      // Wait for auth check to complete
      await waitFor(() => {
        expect(authApi.checkAuthStatus).toHaveBeenCalled()
      })

      // Should eventually navigate to home page
      await waitFor(() => {
        const locationDisplay = screen.getByTestId('location')
        expect(locationDisplay.textContent).toBe('/')
      }, { timeout: 2000 })

      // Should show protected content
      await waitFor(() => {
        expect(screen.getByText('Home Page - Protected Content')).toBeInTheDocument()
      })
    })
  })

  describe('Session Persistence', () => {
    it('should restore session from localStorage on app load', async () => {
      const decodedUser = {
        email: mockUser.email,
        name: mockUser.name,
        google_id: mockUser.google_id,
      }

      vi.mocked(authApi.getStoredToken).mockReturnValue(mockToken)
      vi.mocked(authApi.isTokenExpired).mockReturnValue(false)
      vi.mocked(authApi.decodeToken).mockReturnValue(decodedUser)
      vi.mocked(authApi.getUserInfo).mockResolvedValue(mockUser)

      renderApp('/')

      // Should show protected content without redirect
      await waitFor(() => {
        expect(screen.getByText('Home Page - Protected Content')).toBeInTheDocument()
      })

      expect(screen.queryByText('Login Page')).not.toBeInTheDocument()
    })

    it('should clear expired token and redirect to login', async () => {
      vi.mocked(authApi.getStoredToken).mockReturnValue(mockToken)
      vi.mocked(authApi.isTokenExpired).mockReturnValue(true)
      vi.mocked(authApi.refreshAccessToken).mockRejectedValue(new Error('Unauthorized'))
      vi.mocked(authApi.checkAuthStatus).mockResolvedValue(null)

      renderApp('/')

      // Should clear the token
      await waitFor(() => {
        expect(authApi.clearStoredToken).toHaveBeenCalled()
      })

      // Should redirect to login
      await waitFor(() => {
        expect(screen.getByText('Login Page')).toBeInTheDocument()
      })
    })
  })

  describe('Error Scenarios', () => {
    it('should redirect to login if auth status check fails', async () => {
      vi.mocked(authApi.getStoredToken).mockReturnValue(null)
      vi.mocked(authApi.checkAuthStatus).mockResolvedValue(null)

      renderApp('/callback')

      // Should redirect to login
      await waitFor(() => {
        const locationDisplay = screen.getByTestId('location')
        expect(locationDisplay.textContent).toBe('/login')
      })
    })

    it('should redirect to login if auth status check throws error', async () => {
      vi.mocked(authApi.getStoredToken).mockReturnValue(null)
      vi.mocked(authApi.checkAuthStatus).mockRejectedValue(new Error('API Error'))

      renderApp('/callback')

      // Should redirect to login
      await waitFor(() => {
        const locationDisplay = screen.getByTestId('location')
        expect(locationDisplay.textContent).toBe('/login')
      })
    })
  })

  describe('Protection Against Multiple Auth State Changes', () => {
    it('should handle rapid state changes gracefully', async () => {
      vi.mocked(authApi.getStoredToken).mockReturnValue(null)
      vi.mocked(authApi.checkAuthStatus).mockResolvedValue(mockUser)
      vi.mocked(authApi.getUserInfo).mockResolvedValue(mockUser)

      renderApp('/callback')

      // Wait for authentication to complete
      await waitFor(() => {
        const locationDisplay = screen.getByTestId('location')
        expect(locationDisplay.textContent).toBe('/')
      })

      // Should show protected content
      expect(screen.getByText('Home Page - Protected Content')).toBeInTheDocument()

      // Verify checkAuthStatus was called (may be called multiple times due to
      // CallbackPage and AuthContext both checking auth status)
      expect(authApi.checkAuthStatus).toHaveBeenCalled()
    })
  })
})

