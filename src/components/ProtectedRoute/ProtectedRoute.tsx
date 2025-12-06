import { useContext } from 'react'
import { Navigate } from 'react-router-dom'
import { AuthContext } from '../../contexts/AuthContext'
import { MapBackground } from '../MapBackground'
import styles from './ProtectedRoute.module.css'

interface ProtectedRouteProps {
  children: React.ReactNode
}

export function ProtectedRoute({ children }: ProtectedRouteProps) {
  const authContext = useContext(AuthContext)

  if (!authContext) {
    console.error('ProtectedRoute must be used within AuthProvider')
    return <Navigate to="/login" replace />
  }

  const { isAuthenticated, isLoading } = authContext

  // Show loading state while checking authentication
  if (isLoading) {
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
    return <Navigate to="/login" replace />
  }

  // Render protected content if authenticated
  return <>{children}</>
}
