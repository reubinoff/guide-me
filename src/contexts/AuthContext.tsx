import { createContext, useState, useEffect } from 'react'
import type { ReactNode } from 'react'
import type { AuthContextType, User } from '../types'
import { getStoredToken, decodeToken, clearStoredToken, isTokenExpired, getAuthUrl, setStoredToken } from '../api'

const AuthContext = createContext<AuthContextType | undefined>(undefined)

interface AuthProviderProps {
  children: ReactNode
}

export function AuthProvider({ children }: AuthProviderProps) {
  const [user, setUser] = useState<User | null>(null)
  const [token, setTokenState] = useState<string | null>(null)
  const [isLoading, setIsLoading] = useState(true)

  // Restore auth state from localStorage on mount
  useEffect(() => {
    const storedToken = getStoredToken()

    if (storedToken) {
      // Check if token is expired
      if (isTokenExpired(storedToken)) {
        // Token expired, clear it
        clearStoredToken()
      } else {
        // Decode token to get user info
        const decodedUser = decodeToken(storedToken)

        if (decodedUser) {
          // eslint-disable-next-line react-hooks/set-state-in-effect
          setUser(decodedUser)
          setTokenState(storedToken)
        } else {
          // Failed to decode, clear token
          clearStoredToken()
        }
      }
    }

    setIsLoading(false)
  }, [])

  const login = () => {
    // Redirect to backend OAuth login endpoint
    window.location.href = getAuthUrl()
  }

  const logout = () => {
    // Clear state
    setUser(null)
    setTokenState(null)
    // Clear localStorage
    clearStoredToken()
  }

  const setToken = (newToken: string) => {
    const decodedUser = decodeToken(newToken)

    if (decodedUser) {
      // Store the token in localStorage
      setStoredToken(newToken)
      // Update state
      setUser(decodedUser)
      setTokenState(newToken)
    }
  }

  const value: AuthContextType = {
    user,
    token,
    isAuthenticated: !!user && !!token,
    isLoading,
    login,
    logout,
    setToken,
  }

  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>
}

export { AuthContext }
