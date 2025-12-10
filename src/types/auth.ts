export interface User {
  email: string
  name: string
  google_id: string
  picture?: string
  preferred_language?: string
}

export interface AuthState {
  user: User | null
  token: string | null
  isAuthenticated: boolean
  isLoading: boolean
}

export interface AuthContextType extends AuthState {
  login: () => void
  logout: (allDevices?: boolean) => void
  setToken: (token: string) => void
  setTokens: (accessToken: string, refreshToken: string | null) => void
  updateUser: (user: User) => void
  /** Initialize auth state from HTTP-only cookies (used after OAuth callback) */
  initializeFromCookies: () => Promise<void>
}
