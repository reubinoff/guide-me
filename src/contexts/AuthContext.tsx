import { useState, useEffect, useCallback, useMemo, useRef } from 'react'
import type { ReactNode } from 'react'
import type { AuthContextType, User } from '../types'
import { AuthContext } from './AuthContextValue'
import {
  getStoredToken,
  setStoredToken,
  getStoredRefreshToken,
  decodeToken,
  clearStoredToken,
  isTokenExpired,
  isTokenExpiringSoon,
  getAuthUrl,
  storeTokenPair,
  getUserInfo,
  refreshAccessToken,
  logout as logoutApi,
  checkAuthStatus,
} from '../api'

// Refresh token 5 minutes before expiration
const REFRESH_BUFFER_SECONDS = 300
// Placeholder value to indicate cookie-based authentication
const COOKIE_AUTH_PLACEHOLDER = 'cookie-auth'

interface AuthProviderProps {
  children: ReactNode
}

export function AuthProvider({ children }: AuthProviderProps) {
  const [user, setUser] = useState<User | null>(null)
  const [token, setTokenState] = useState<string | null>(null)
  const [refreshToken, setRefreshTokenState] = useState<string | null>(null)
  const [isLoading, setIsLoading] = useState(true)
  const [isSettingToken, setIsSettingToken] = useState(false)
  const refreshTimerRef = useRef<ReturnType<typeof setTimeout> | null>(null)
  // Track if a token refresh is in progress to prevent page unload issues
  const isRefreshingRef = useRef<boolean>(false)
  // Track if component is mounted to prevent state updates after unmount
  const isMountedRef = useRef<boolean>(true)
  // Ref to hold the schedule function to avoid circular dependencies
  const scheduleTokenRefreshRef = useRef<((accessToken: string, refreshToken: string) => void) | null>(null)

  // Function to perform token refresh
  const performTokenRefresh = useCallback(async (storedRefreshToken: string) => {
    // Prevent concurrent refresh attempts
    if (isRefreshingRef.current) {
      console.log('[AuthContext] Token refresh already in progress, skipping...')
      return
    }

    isRefreshingRef.current = true
    console.log('[AuthContext] Performing token refresh...')

    try {
      const tokenPair = await refreshAccessToken(storedRefreshToken)
      console.log('[AuthContext] Token refreshed successfully')

      // CRITICAL: Store tokens to localStorage IMMEDIATELY and SYNCHRONOUSLY
      // This ensures tokens are persisted even if the page reloads (e.g., SW update)
      // before React state updates complete
      storeTokenPair(tokenPair.access_token, tokenPair.refresh_token)
      console.log('[AuthContext] New tokens stored to localStorage')

      // Now update React state
      setTokenState(tokenPair.access_token)
      setRefreshTokenState(tokenPair.refresh_token)

      // Schedule next refresh using ref to avoid circular dependency
      if (scheduleTokenRefreshRef.current) {
        scheduleTokenRefreshRef.current(tokenPair.access_token, tokenPair.refresh_token)
      }
    } catch (error) {
      console.error('[AuthContext] Token refresh failed:', error)
      // Refresh failed - clear tokens and force re-login
      setUser(null)
      setTokenState(null)
      setRefreshTokenState(null)
      clearStoredToken()
    } finally {
      isRefreshingRef.current = false
    }
  }, [])

  // Function to schedule token refresh
  const scheduleTokenRefresh = useCallback((accessToken: string, storedRefreshToken: string) => {
    // Clear any existing timer
    if (refreshTimerRef.current) {
      clearTimeout(refreshTimerRef.current)
    }

    // Check if token is expiring soon
    if (isTokenExpiringSoon(accessToken, REFRESH_BUFFER_SECONDS)) {
      // Token is already expiring soon, refresh immediately
      performTokenRefresh(storedRefreshToken)
      return
    }

    // Calculate when to refresh (5 minutes before expiration)
    const parts = accessToken.split('.')
    if (parts.length === 3) {
      try {
        const payload = JSON.parse(atob(parts[1]))
        const exp = payload.exp
        if (exp) {
          const expiresAt = exp * 1000
          const refreshAt = expiresAt - REFRESH_BUFFER_SECONDS * 1000
          const timeUntilRefresh = refreshAt - Date.now()

          if (timeUntilRefresh > 0) {
            console.log(`[AuthContext] Scheduling token refresh in ${Math.round(timeUntilRefresh / 1000)} seconds`)
            refreshTimerRef.current = setTimeout(() => {
              performTokenRefresh(storedRefreshToken)
            }, timeUntilRefresh)
          }
        }
      } catch {
        console.error('[AuthContext] Failed to parse token for refresh scheduling')
      }
    }
  }, [performTokenRefresh])

  // Keep the ref updated
  scheduleTokenRefreshRef.current = scheduleTokenRefresh

  // Restore auth state from localStorage on mount
  useEffect(() => {
    // Reset mounted flag on each mount (important for React StrictMode)
    isMountedRef.current = true

    const initAuth = async () => {
      const storedAccessToken = getStoredToken()
      const storedRefreshToken = getStoredRefreshToken()

      if (storedAccessToken) {
        // Check if access token is expired
        if (isTokenExpired(storedAccessToken)) {
          // Access token expired, try to refresh
          if (storedRefreshToken) {
            isRefreshingRef.current = true
            try {
              console.log('[AuthContext] Access token expired, attempting refresh...')
              const tokenPair = await refreshAccessToken(storedRefreshToken)

              // CRITICAL: Store tokens to localStorage IMMEDIATELY
              storeTokenPair(tokenPair.access_token, tokenPair.refresh_token)
              console.log('[AuthContext] Refreshed tokens stored to localStorage')

              const decodedUser = decodeToken(tokenPair.access_token)

              if (decodedUser) {
                setTokenState(tokenPair.access_token)
                setRefreshTokenState(tokenPair.refresh_token)

                // Fetch full user info
                try {
                  const fullUserInfo = await getUserInfo(tokenPair.access_token)
                  setUser(fullUserInfo)
                } catch {
                  setUser(decodedUser)
                }

                // Schedule next refresh
                scheduleTokenRefresh(tokenPair.access_token, tokenPair.refresh_token)
              }
            } catch (error) {
              console.error('[AuthContext] Failed to refresh expired token:', error)
              clearStoredToken()
              // Try cookie-based auth as fallback
              await tryInitFromCookies()
            } finally {
              isRefreshingRef.current = false
            }
          } else {
            // No refresh token in localStorage, try cookies
            clearStoredToken()
            await tryInitFromCookies()
          }
        } else {
          // Access token is still valid
          const decodedUser = decodeToken(storedAccessToken)

          if (decodedUser) {
            setTokenState(storedAccessToken)
            setRefreshTokenState(storedRefreshToken)

            // Fetch full user info from API
            try {
              const fullUserInfo = await getUserInfo(storedAccessToken)
              setUser(fullUserInfo)
            } catch (error) {
              console.error('Failed to fetch user info on mount:', error)
              setUser(decodedUser)
            }

            // Schedule token refresh if we have a refresh token
            if (storedRefreshToken) {
              scheduleTokenRefresh(storedAccessToken, storedRefreshToken)
            }
          } else {
            clearStoredToken()
            // Try cookie-based auth as fallback
            await tryInitFromCookies()
          }
        }
      } else {
        // No tokens in localStorage, try HTTP-only cookies
        await tryInitFromCookies()
      }

      // Only update loading state if still mounted
      if (isMountedRef.current) {
        setIsLoading(false)
      }

      // Helper to try initializing from cookies
      async function tryInitFromCookies() {
        // Check if component is still mounted before making API calls
        if (!isMountedRef.current) return

        console.log('[AuthContext] Trying to initialize from HTTP-only cookies...')

        // First, try to refresh the token using the refresh_token cookie
        // This handles the case where access_token cookie is expired but refresh_token is still valid
        try {
          console.log('[AuthContext] Attempting token refresh via cookies...')
          const tokenPair = await refreshAccessToken(COOKIE_AUTH_PLACEHOLDER)

          if (!isMountedRef.current) return

          console.log('[AuthContext] Token refresh via cookies succeeded')

          // Store the new tokens (the server also sets them as cookies)
          storeTokenPair(tokenPair.access_token, tokenPair.refresh_token)

          // Now check auth status with the fresh tokens
          const userInfo = await checkAuthStatus()
          if (!isMountedRef.current) return

          if (userInfo) {
            console.log('[AuthContext] Auth verified after token refresh')
            setUser(userInfo)
            setTokenState(tokenPair.access_token)
            setRefreshTokenState(tokenPair.refresh_token)
            // Schedule next refresh
            scheduleTokenRefresh(tokenPair.access_token, tokenPair.refresh_token)
            return
          }
        } catch (refreshError) {
          // Refresh failed - maybe refresh_token cookie is also expired or missing
          console.log('[AuthContext] Token refresh via cookies failed:', refreshError)
        }

        // Fallback: Try direct auth check (works if access_token cookie is still valid)
        try {
          const userInfo = await checkAuthStatus()
          // Check again after async call
          if (!isMountedRef.current) return

          if (userInfo) {
            console.log('[AuthContext] Auth verified from cookies')
            setUser(userInfo)
            setTokenState(COOKIE_AUTH_PLACEHOLDER)
            setRefreshTokenState(COOKIE_AUTH_PLACEHOLDER)
          }
        } catch (error) {
          // Only log if still mounted
          if (isMountedRef.current) {
            console.log('[AuthContext] No valid cookies found:', error)
          }
        }
      }
    }

    initAuth()

    // Handle page unload during token refresh
    // This helps prevent token loss if the page reloads during a refresh operation
    const handleBeforeUnload = (event: BeforeUnloadEvent) => {
      if (isRefreshingRef.current) {
        // Token refresh is in progress - warn user (browser may ignore this)
        console.warn('[AuthContext] Page unload during token refresh')
        event.preventDefault()
        // Modern browsers require returnValue to be set
        event.returnValue = ''
        return ''
      }
    }

    window.addEventListener('beforeunload', handleBeforeUnload)

    // Cleanup timer and event listener on unmount
    return () => {
      isMountedRef.current = false
      if (refreshTimerRef.current) {
        clearTimeout(refreshTimerRef.current)
      }
      window.removeEventListener('beforeunload', handleBeforeUnload)
    }
  }, [scheduleTokenRefresh])

  const login = useCallback(() => {
    window.location.href = getAuthUrl()
  }, [])

  // Initialize auth state from HTTP-only cookies (used after OAuth callback)
  const initializeFromCookies = useCallback(async () => {
    console.log('[AuthContext] Initializing from cookies...')
    setIsLoading(true)

    try {
      // Check auth status using cookies (cookies sent automatically with credentials: 'include')
      const userInfo = await checkAuthStatus()

      if (userInfo) {
        console.log('[AuthContext] Auth verified from cookies, user:', userInfo.email)
        setUser(userInfo)
        // Note: With HTTP-only cookies, we don't have access to the raw tokens
        // The backend handles token refresh via cookies automatically
        setTokenState(COOKIE_AUTH_PLACEHOLDER)
        setRefreshTokenState(COOKIE_AUTH_PLACEHOLDER)
      } else {
        console.log('[AuthContext] No valid auth cookies found')
        setUser(null)
        setTokenState(null)
        setRefreshTokenState(null)
      }
    } catch (error) {
      console.error('[AuthContext] Failed to initialize from cookies:', error)
      setUser(null)
      setTokenState(null)
      setRefreshTokenState(null)
    } finally {
      setIsLoading(false)
    }
  }, [])

  const logout = useCallback(async (allDevices: boolean = false) => {
    // Clear timer
    if (refreshTimerRef.current) {
      clearTimeout(refreshTimerRef.current)
    }

    // Logout on backend and clear local storage
    await logoutApi(token, refreshToken, allDevices)

    // Clear state
    setUser(null)
    setTokenState(null)
    setRefreshTokenState(null)
  }, [token, refreshToken])

  const setTokens = useCallback(async (accessToken: string, newRefreshToken: string | null) => {
    console.log('[AuthContext] setTokens called')
    setIsSettingToken(true)

    try {
      const decodedUser = decodeToken(accessToken)

      if (decodedUser) {
        // Store the tokens in localStorage
        if (newRefreshToken) {
          storeTokenPair(accessToken, newRefreshToken)
        } else {
          setStoredToken(accessToken)
        }

        // Update state
        setTokenState(accessToken)
        setRefreshTokenState(newRefreshToken)

        // Fetch full user info from API
        try {
          const fullUserInfo = await getUserInfo(accessToken)
          setUser(fullUserInfo)
        } catch (error) {
          console.error('[AuthContext] Failed to fetch user info:', error)
          setUser(decodedUser)
        }

        // Schedule token refresh
        if (newRefreshToken) {
          scheduleTokenRefresh(accessToken, newRefreshToken)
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
  }, [scheduleTokenRefresh])

  // Legacy setToken for backward compatibility - just pass null for refresh token
  const setToken = useCallback(async (newToken: string) => {
    await setTokens(newToken, null)
  }, [setTokens])

  // Update user information
  const updateUser = useCallback((updatedUser: User) => {
    setUser(updatedUser)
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
      setTokens,
      updateUser,
      initializeFromCookies,
    }),
    [user, token, isLoading, isSettingToken, login, logout, setToken, setTokens, updateUser, initializeFromCookies]
  )

  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>
}
