import { describe, it, expect, beforeEach, vi } from 'vitest'
import { render, screen, waitFor } from '@testing-library/react'
import { MemoryRouter, Route, Routes, useLocation } from 'react-router-dom'
import { CallbackPage } from './CallbackPage'
import { AuthContext } from '../../contexts/AuthContext'
import type { AuthContextType } from '../../types'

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
    mockSetToken.mockResolvedValue(undefined)
    mockSetTokens.mockResolvedValue(undefined)
  })

  describe('with valid token', () => {
    it('should extract token from URL and call setTokens', async () => {
      const token = 'valid-jwt-token-12345'
      const authContext = mockAuthContext()

      renderCallbackPage(`/callback?token=${token}`, authContext)

      // Should show loading state initially
      expect(screen.getByText('Completing sign in...')).toBeInTheDocument()

      // Wait for setTokens to be called
      await waitFor(() => {
        expect(mockSetTokens).toHaveBeenCalledWith(token, null)
      })
    })

    it('should navigate to home page after successful token setting', async () => {
      const token = 'valid-jwt-token-12345'
      const authContext = mockAuthContext()

      renderCallbackPage(`/callback?token=${token}`, authContext)

      // Wait for navigation to home
      await waitFor(() => {
        const locationDisplay = screen.getByTestId('location')
        expect(locationDisplay.textContent).toBe('/')
      })

      expect(screen.getByText('Home Page')).toBeInTheDocument()
    })

    it('should wait for setTokens to complete before navigating', async () => {
      const token = 'valid-jwt-token-12345'
      let resolveSetTokens: () => void
      const setTokensPromise = new Promise<void>((resolve) => {
        resolveSetTokens = resolve
      })

      const slowSetTokens = vi.fn().mockImplementation(() => setTokensPromise)
      const authContext = mockAuthContext({ setTokens: slowSetTokens })

      renderCallbackPage(`/callback?token=${token}`, authContext)

      // Should still be on callback page
      await waitFor(() => {
        expect(slowSetTokens).toHaveBeenCalledWith(token, null)
      })

      // Should not have navigated yet
      let locationDisplay = screen.getByTestId('location')
      expect(locationDisplay.textContent).toBe(`/callback?token=${token}`)

      // Resolve the setTokens promise
      resolveSetTokens!()

      // Now should navigate to home
      await waitFor(() => {
        locationDisplay = screen.getByTestId('location')
        expect(locationDisplay.textContent).toBe('/')
      })
    })
  })

  describe('without token', () => {
    it('should redirect to login when no token in URL', async () => {
      const authContext = mockAuthContext()

      renderCallbackPage('/callback', authContext)

      // Should navigate to login
      await waitFor(() => {
        const locationDisplay = screen.getByTestId('location')
        expect(locationDisplay.textContent).toBe('/login')
      })

      expect(screen.getByText('Login Page')).toBeInTheDocument()
      expect(mockSetTokens).not.toHaveBeenCalled()
    })

    it('should redirect to login when token is empty', async () => {
      const authContext = mockAuthContext()

      renderCallbackPage('/callback?token=', authContext)

      // Should navigate to login
      await waitFor(() => {
        const locationDisplay = screen.getByTestId('location')
        expect(locationDisplay.textContent).toBe('/login')
      })

      expect(mockSetTokens).not.toHaveBeenCalled()
    })
  })

  describe('error handling', () => {
    it('should redirect to login if setTokens fails', async () => {
      const token = 'invalid-token'
      const errorSetTokens = vi.fn().mockRejectedValue(new Error('Invalid token'))
      const authContext = mockAuthContext({ setTokens: errorSetTokens })

      renderCallbackPage(`/callback?token=${token}`, authContext)

      // Wait for error handling
      await waitFor(() => {
        const locationDisplay = screen.getByTestId('location')
        expect(locationDisplay.textContent).toBe('/login')
      })

      expect(screen.getByText('Login Page')).toBeInTheDocument()
    })

    it('should redirect to login if AuthContext is not available', async () => {
      render(
        <MemoryRouter initialEntries={['/callback?token=test']}>
          <Routes>
            <Route path="/callback" element={<CallbackPage />} />
            <Route path="/login" element={<div>Login Page</div>} />
          </Routes>
          <LocationDisplay />
        </MemoryRouter>
      )

      // Should navigate to login
      await waitFor(() => {
        const locationDisplay = screen.getByTestId('location')
        expect(locationDisplay.textContent).toBe('/login')
      })
    })
  })

  describe('race condition protection', () => {
    it('should ensure state is updated before navigation occurs', async () => {
      const token = 'valid-token-123'
      const stateUpdates: string[] = []

      // Track when setTokens is called and completed
      const trackedSetTokens = vi.fn().mockImplementation(async () => {
        stateUpdates.push('setTokens started')
        await new Promise(resolve => setTimeout(resolve, 50))
        stateUpdates.push('setTokens completed')
      })

      const authContext = mockAuthContext({ setTokens: trackedSetTokens })

      renderCallbackPage(`/callback?token=${token}`, authContext)

      // Wait for navigation to complete
      await waitFor(() => {
        const locationDisplay = screen.getByTestId('location')
        expect(locationDisplay.textContent).toBe('/')
      })

      // Verify setTokens was called and completed before navigation
      expect(stateUpdates).toEqual(['setTokens started', 'setTokens completed'])
      expect(trackedSetTokens).toHaveBeenCalledWith(token, null)
    })
  })

  describe('UI', () => {
    it('should display loading message while processing', () => {
      const token = 'valid-token'
      const authContext = mockAuthContext()

      renderCallbackPage(`/callback?token=${token}`, authContext)

      expect(screen.getByText('Completing sign in...')).toBeInTheDocument()
    })

    it('should have proper accessibility structure', () => {
      const token = 'valid-token'
      const authContext = mockAuthContext()

      const { container } = renderCallbackPage(`/callback?token=${token}`, authContext)

      // Should have a loading spinner
      const spinner = container.querySelector('[class*="spinner"]')
      expect(spinner).toBeInTheDocument()

      // Should have the message
      expect(screen.getByText('Completing sign in...')).toBeInTheDocument()
    })
  })
})

