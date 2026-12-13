import { createContext, useContext } from 'react'
import type { AuthContextType } from '../types'

// This context is exported separately for testing purposes
// Production code should use the useAuth hook from this file
export const AuthContext = createContext<AuthContextType | undefined>(undefined)

/**
 * Custom hook to access authentication context
 * Provides type-safe access to auth state and methods
 */
export function useAuth(): AuthContextType {
  const context = useContext(AuthContext)

  if (!context) {
    throw new Error('useAuth must be used within an AuthProvider')
  }

  return context
}

