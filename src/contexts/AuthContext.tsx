import { createContext, useState, useEffect, useCallback, useMemo } from 'react'
import type { ReactNode } from 'react'
import type { AuthContextType, User } from '../types'
import { getStoredToken, decodeToken, clearStoredToken, isTokenExpired, getAuthUrl, setStoredToken, getUserInfo } from '../api'

const AuthContext = createContext<AuthContextType | undefined>(undefined)

interface AuthProviderProps {
  children: ReactNode
}

export function AuthProvider({ children }: AuthProviderProps) {
  const [user, setUser] = useState<User | null>(null)
  const [token, setTokenState] = useState<string | null>(null)
  const [isLoading, setIsLoading] = useState(true)
  const [isSettingToken, setIsSettingToken] = useState(false)

  // Restore auth state from localStorage on mount
  useEffect(() => {
    const initAuth = async () => {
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
            setTokenState(storedToken)

            // Fetch full user info from API
            try {
              const fullUserInfo = await getUserInfo(storedToken)
              setUser(fullUserInfo)
            } catch (error) {
              console.error('Failed to fetch user info on mount:', error)
              // Fallback to decoded user if API call fails
              setUser(decodedUser)
            }
          } else {
            // Failed to decode, clear token
            clearStoredToken()
          }
        }
      }

      setIsLoading(false)
    }

    initAuth()
  }, [])

  const login = useCallback(() => {
    // Redirect to backend OAuth login endpoint
    window.location.href = getAuthUrl()
  }, [])

  const logout = useCallback(() => {
    // Clear state
    setUser(null)
    setTokenState(null)
    // Clear localStorage
    clearStoredToken()
  }, [])

  const setToken = useCallback(async (newToken: string) => {
    console.log('[AuthContext] setToken called with token:', newToken?.substring(0, 20) + '...')
    setIsSettingToken(true)

    try {
      const decodedUser = decodeToken(newToken)
      console.log('[AuthContext] Decoded user:', decodedUser)

      if (decodedUser) {
        // Store the token in localStorage
        setStoredToken(newToken)
        console.log('[AuthContext] Token stored in localStorage')

        // Update state with decoded user (temporary, without picture)
        setTokenState(newToken)
        console.log('[AuthContext] Token state updated')

        // Fetch full user info from API
        try {
          console.log('[AuthContext] Fetching full user info from API...')
          const fullUserInfo = await getUserInfo(newToken)
          console.log('[AuthContext] Full user info received:', fullUserInfo)
          setUser(fullUserInfo)
        } catch (error) {
          console.error('[AuthContext] Failed to fetch user info:', error)
          // Fallback to decoded user if API call fails
          console.log('[AuthContext] Using decoded user as fallback')
          setUser(decodedUser)
        }

        // Wait a tick to ensure React processes the state updates
        await new Promise(resolve => setTimeout(resolve, 0))
        console.log('[AuthContext] Token setting complete')
      } else {
        console.error('[AuthContext] Failed to decode token')
      }
    } finally {
      setIsSettingToken(false)
    }
  }, [])

  const value: AuthContextType = useMemo(
    () => ({
      user,
      token,
      isAuthenticated: !!user && !!token,
      isLoading: isLoading || isSettingToken,
      login,
      logout,
      setToken,
    }),
    [user, token, isLoading, isSettingToken, login, logout, setToken]
  )

  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>
}

export { AuthContext }
