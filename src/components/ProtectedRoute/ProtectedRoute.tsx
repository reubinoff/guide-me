import { Navigate, useLocation } from 'react-router-dom'
import { useAuth } from '../../hooks'
import { MapBackground } from '../MapBackground'
import styles from './ProtectedRoute.module.css'

interface ProtectedRouteProps {
  children: React.ReactNode
}

export function ProtectedRoute({ children }: ProtectedRouteProps) {
  const { isAuthenticated, isLoading } = useAuth()
  const location = useLocation()
  // console.log('[ProtectedRoute] Auth state:', { isAuthenticated, isLoading })

  // Show loading state while checking authentication
  if (isLoading) {
    // console.log('[ProtectedRoute] Loading...')
    return (
      <div className={styles.container}>
        <MapBackground blur={2} brightness={0.5} />
        <div className={styles.content}>
          <div className={styles.spinner} />
        </div>
      </div>
    )
  }

  // Redirect to login if not authenticated
  if (!isAuthenticated) {
    console.log('[ProtectedRoute] Not authenticated, redirecting to login')

    // Save the current URL (including query params) to redirect back after login
    const returnUrl = `${location.pathname}${location.search}`
    if (returnUrl !== '/') {
      sessionStorage.setItem('returnUrl', returnUrl)
    }

    return <Navigate to="/login" replace />
  }

  // Render protected content if authenticated
  // console.log('[ProtectedRoute] Authenticated, rendering children')
  return <>{children}</>
}





