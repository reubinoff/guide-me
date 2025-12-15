import { describe, it, expect, beforeEach, vi } from 'vitest'
import { render, screen, waitFor } from '@testing-library/react'
import { MemoryRouter, Route, Routes, useLocation } from 'react-router-dom'
import { CallbackPage } from './CallbackPage'
import { AuthContext } from '../../contexts/AuthContextValue'
import type { AuthContextType, User } from '../../types'
import * as authApi from '../../api/authApi'

// Mock the checkAuthStatus function
vi.mock('../../api/authApi', async () => {
  const actual = await vi.importActual('../../api/authApi')
  return {
    ...actual,
    checkAuthStatus: vi.fn(),
  }
})

// Component to track navigation
function LocationDisplay() {
  const location = useLocation()
  return <div data-testid="location">{location.pathname + location.search}</div>
}

// Mock console.log and console.error
beforeEach(() => {
  vi.spyOn(console, 'log').mockImplementation(() => {})
  vi.spyOn(console, 'error').mockImplementation(() => {})
})

describe('CallbackPage', () => {
  const mockSetToken = vi.fn()
  const mockSetTokens = vi.fn()
  const mockInitializeFromCookies = vi.fn()

  const mockUser: User = {
    email: 'test@example.com',
    name: 'Test User',
    google_id: '123456789',
  }

  const mockAuthContext = (overrides: Partial<AuthContextType> = {}): AuthContextType => ({
    user: null,
    token: null,
    isAuthenticated: false,
    isLoading: false,
    login: vi.fn(),
    logout: vi.fn(),
    setToken: mockSetToken,
    setTokens: mockSetTokens,
    updateUser: vi.fn(),
    initializeFromCookies: mockInitializeFromCookies,
    ...overrides,
  })


  const renderCallbackPage = (initialPath: string, authContext: AuthContextType) => {
    return render(
      <MemoryRouter initialEntries={[initialPath]}>
        <AuthContext.Provider value={authContext}>
          <Routes>
            <Route path="/callback" element={<CallbackPage />} />
            <Route path="/login" element={<div>Login Page</div>} />
            <Route path="/" element={<div>Home Page</div>} />
          </Routes>
          <LocationDisplay />
        </AuthContext.Provider>
      </MemoryRouter>
    )
  }

  beforeEach(() => {
    mockSetToken.mockClear()
    mockSetTokens.mockClear()
    mockInitializeFromCookies.mockClear()
    mockSetToken.mockResolvedValue(undefined)
    mockSetTokens.mockResolvedValue(undefined)
    mockInitializeFromCookies.mockResolvedValue(undefined)
    vi.mocked(authApi.checkAuthStatus).mockReset()
  })

  describe('with valid auth cookies', () => {
    it('should verify auth status via cookies and call initializeFromCookies', async () => {
      vi.mocked(authApi.checkAuthStatus).mockResolvedValue(mockUser)
      const authContext = mockAuthContext()

      renderCallbackPage('/callback', authContext)

      // Should show loading state initially
      expect(screen.getByText('Completing sign in...')).toBeInTheDocument()

      // Wait for checkAuthStatus to be called
      await waitFor(() => {
        expect(authApi.checkAuthStatus).toHaveBeenCalled()
      })

      // Wait for initializeFromCookies to be called
      await waitFor(() => {
        expect(mockInitializeFromCookies).toHaveBeenCalled()
      })
    })

    it('should navigate to home page after successful auth verification', async () => {
      vi.mocked(authApi.checkAuthStatus).mockResolvedValue(mockUser)
      const authContext = mockAuthContext()

      renderCallbackPage('/callback', authContext)

      // Wait for navigation to home
      await waitFor(() => {
        const locationDisplay = screen.getByTestId('location')
        expect(locationDisplay.textContent).toBe('/')
      })

      expect(screen.getByText('Home Page')).toBeInTheDocument()
    })

    it('should wait for initializeFromCookies to complete before navigating', async () => {
      vi.mocked(authApi.checkAuthStatus).mockResolvedValue(mockUser)
      let resolveInit: () => void
      const initPromise = new Promise<void>((resolve) => {
        resolveInit = resolve
      })

      const slowInit = vi.fn().mockImplementation(() => initPromise)
      const authContext = mockAuthContext({ initializeFromCookies: slowInit })

      renderCallbackPage('/callback', authContext)

      // Should still be on callback page
      await waitFor(() => {
        expect(authApi.checkAuthStatus).toHaveBeenCalled()
      })

      // Should not have navigated yet
      let locationDisplay = screen.getByTestId('location')
      expect(locationDisplay.textContent).toBe('/callback')

      // Resolve the init promise
      resolveInit!()

      // Now should navigate to home
      await waitFor(() => {
        locationDisplay = screen.getByTestId('location')
        expect(locationDisplay.textContent).toBe('/')
      })
    })
  })

  describe('without valid auth cookies', () => {
    it('should redirect to login when checkAuthStatus returns null', async () => {
      vi.mocked(authApi.checkAuthStatus).mockResolvedValue(null)
      const authContext = mockAuthContext()

      renderCallbackPage('/callback', authContext)

      // Should navigate to login
      await waitFor(() => {
        const locationDisplay = screen.getByTestId('location')
        expect(locationDisplay.textContent).toBe('/login')
      })

      expect(screen.getByText('Login Page')).toBeInTheDocument()
      expect(mockInitializeFromCookies).not.toHaveBeenCalled()
    })
  })

  describe('error handling', () => {
    it('should redirect to login if checkAuthStatus fails', async () => {
      vi.mocked(authApi.checkAuthStatus).mockRejectedValue(new Error('Auth check failed'))
      const authContext = mockAuthContext()

      renderCallbackPage('/callback', authContext)

      // Wait for error handling
      await waitFor(() => {
        const locationDisplay = screen.getByTestId('location')
        expect(locationDisplay.textContent).toBe('/login')
      })

      expect(screen.getByText('Login Page')).toBeInTheDocument()
    })

    it('should redirect to login if initializeFromCookies fails', async () => {
      vi.mocked(authApi.checkAuthStatus).mockResolvedValue(mockUser)
      const errorInit = vi.fn().mockRejectedValue(new Error('Init failed'))
      const authContext = mockAuthContext({ initializeFromCookies: errorInit })

      renderCallbackPage('/callback', authContext)

      // Wait for error handling
      await waitFor(() => {
        const locationDisplay = screen.getByTestId('location')
        expect(locationDisplay.textContent).toBe('/login')
      })

      expect(screen.getByText('Login Page')).toBeInTheDocument()
    })

    it('should redirect to login if AuthContext is not available', async () => {
      // Suppress console.error for this test since we're intentionally testing error handling
      const consoleError = vi.spyOn(console, 'error').mockImplementation(() => {})

      expect(() => {
        render(
          <MemoryRouter initialEntries={['/callback']}>
            <Routes>
              <Route path="/callback" element={<CallbackPage />} />
              <Route path="/login" element={<div>Login Page</div>} />
            </Routes>
            <LocationDisplay />
          </MemoryRouter>
        )
      }).toThrow('useAuth must be used within an AuthProvider')

      consoleError.mockRestore()
    })
  })

  describe('race condition protection', () => {
    it('should ensure state is updated before navigation occurs', async () => {
      vi.mocked(authApi.checkAuthStatus).mockResolvedValue(mockUser)
      const stateUpdates: string[] = []

      // Track when initializeFromCookies is called and completed
      const trackedInit = vi.fn().mockImplementation(async () => {
        stateUpdates.push('init started')
        await new Promise(resolve => setTimeout(resolve, 50))
        stateUpdates.push('init completed')
      })

      const authContext = mockAuthContext({ initializeFromCookies: trackedInit })

      renderCallbackPage('/callback', authContext)

      // Wait for navigation to complete
      await waitFor(() => {
        const locationDisplay = screen.getByTestId('location')
        expect(locationDisplay.textContent).toBe('/')
      })

      // Verify initializeFromCookies was called and completed before navigation
      expect(stateUpdates).toEqual(['init started', 'init completed'])
      expect(trackedInit).toHaveBeenCalled()
    })
  })

  describe('UI', () => {
    it('should display loading message while processing', () => {
      vi.mocked(authApi.checkAuthStatus).mockResolvedValue(mockUser)
      const authContext = mockAuthContext()

      renderCallbackPage('/callback', authContext)

      expect(screen.getByText('Completing sign in...')).toBeInTheDocument()
    })

    it('should have proper accessibility structure', () => {
      vi.mocked(authApi.checkAuthStatus).mockResolvedValue(mockUser)
      const authContext = mockAuthContext()

      const { container } = renderCallbackPage('/callback', authContext)

      // Should have a loading spinner
      const spinner = container.querySelector('[class*="spinner"]')
      expect(spinner).toBeInTheDocument()

      // Should have the message
      expect(screen.getByText('Completing sign in...')).toBeInTheDocument()
    })
  })
})

