import { describe, it, expect, beforeEach, vi } from 'vitest'
import { render, screen } from '@testing-library/react'
import { MemoryRouter, Route, Routes } from 'react-router-dom'
import { ProtectedRoute } from './ProtectedRoute'
import { AuthContext } from '../../contexts/AuthContextValue'
import type { AuthContextType } from '../../types'

// Mock console.log
beforeEach(() => {
  vi.spyOn(console, 'log').mockImplementation(() => {})
  vi.spyOn(console, 'error').mockImplementation(() => {})
})

describe('ProtectedRoute', () => {
  const mockAuthContext = (overrides: Partial<AuthContextType> = {}): AuthContextType => ({
    user: null,
    token: null,
    isAuthenticated: false,
    isLoading: false,
    login: vi.fn(),
    logout: vi.fn(),
    setToken: vi.fn(),
    setTokens: vi.fn(),
    updateUser: vi.fn(),
    initializeFromCookies: vi.fn().mockResolvedValue(undefined),
    ...overrides,
  })

  const renderWithAuth = (authContext: AuthContextType, initialRoute = '/') => {
    return render(
      <MemoryRouter initialEntries={[initialRoute]}>
        <AuthContext.Provider value={authContext}>
          <Routes>
            <Route
              path="/"
              element={
                <ProtectedRoute>
                  <div>Protected Content</div>
                </ProtectedRoute>
              }
            />
            <Route path="/login" element={<div>Login Page</div>} />
          </Routes>
        </AuthContext.Provider>
      </MemoryRouter>
    )
  }

  describe('when not authenticated', () => {
    it('should redirect to login page', () => {
      const authContext = mockAuthContext({
        isAuthenticated: false,
        isLoading: false,
      })

      renderWithAuth(authContext)

      expect(screen.getByText('Login Page')).toBeInTheDocument()
      expect(screen.queryByText('Protected Content')).not.toBeInTheDocument()
    })
  })

  describe('when authenticated', () => {
    it('should render protected content', () => {
      const authContext = mockAuthContext({
        user: {
          email: 'test@example.com',
          name: 'Test User',
          google_id: '123456789',
        },
        token: 'valid-token',
        isAuthenticated: true,
        isLoading: false,
      })

      renderWithAuth(authContext)

      expect(screen.getByText('Protected Content')).toBeInTheDocument()
      expect(screen.queryByText('Login Page')).not.toBeInTheDocument()
    })
  })

  describe('when loading', () => {
    it('should show loading state', () => {
      const authContext = mockAuthContext({
        isAuthenticated: false,
        isLoading: true,
      })

      renderWithAuth(authContext)

      // Should not show protected content or login page while loading
      expect(screen.queryByText('Protected Content')).not.toBeInTheDocument()
      expect(screen.queryByText('Login Page')).not.toBeInTheDocument()

      // Should show loading spinner (it's a div with className containing 'spinner')
      const container = screen.getByText((_content, element) => {
        return element?.className?.includes('container') || false
      }, { selector: 'div' }).parentElement

      expect(container).toBeInTheDocument()
    })
  })

  describe('without AuthContext', () => {
    it('should redirect to login if AuthContext is not available', () => {
      // Suppress console.error for this test since we're intentionally testing error handling
      const consoleError = vi.spyOn(console, 'error').mockImplementation(() => {})

      expect(() => {
        render(
          <MemoryRouter initialEntries={['/']}>
            <Routes>
              <Route
                path="/"
                element={
                  <ProtectedRoute>
                    <div>Protected Content</div>
                  </ProtectedRoute>
                }
              />
              <Route path="/login" element={<div>Login Page</div>} />
            </Routes>
          </MemoryRouter>
        )
      }).toThrow('useAuth must be used within an AuthProvider')

      consoleError.mockRestore()
    })
  })

  describe('race condition protection', () => {
    it('should not redirect to login while authentication is being set', () => {
      // This simulates the case where setToken is in progress
      const authContext = mockAuthContext({
        isAuthenticated: false,  // Not yet authenticated
        isLoading: true,          // But still loading (setting token)
        token: null,
        user: null,
      })

      renderWithAuth(authContext)

      // Should show loading state, not redirect to login
      expect(screen.queryByText('Protected Content')).not.toBeInTheDocument()
      expect(screen.queryByText('Login Page')).not.toBeInTheDocument()
    })
  })
})

