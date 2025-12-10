import { useEffect, useContext } from 'react'
import { useNavigate } from 'react-router-dom'
import { AuthContext } from '../../contexts/AuthContext'
import { MapBackground } from '../../components'
import { checkAuthStatus } from '../../api'
import styles from './CallbackPage.module.css'

export function CallbackPage() {
  const navigate = useNavigate()
  const authContext = useContext(AuthContext)

  useEffect(() => {
    const processCallback = async () => {
      console.log('[CallbackPage] Processing callback...')
      if (!authContext) {
        console.error('[CallbackPage] Auth context not available')
        navigate('/login')
        return
      }

      try {
        // With HTTP-only cookies, tokens are set automatically by the backend.
        // We just need to verify that the auth cookies are valid by calling the API.
        console.log('[CallbackPage] Verifying auth status via cookies...')
        const user = await checkAuthStatus()

        if (user) {
          console.log('[CallbackPage] Auth verified, user:', user.email)
          // Update auth context with the user info from cookies
          await authContext.initializeFromCookies()
          console.log('[CallbackPage] Auth initialized, navigating to home...')
          // Redirect to home page
          navigate('/', { replace: true })
        } else {
          console.error('[CallbackPage] Auth verification failed - no valid cookies')
          navigate('/login')
        }
      } catch (error) {
        console.error('[CallbackPage] Error processing authentication callback:', error)
        navigate('/login')
      }
    }

    processCallback()
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [navigate])

  return (
    <div className={styles.container}>
      <MapBackground blur={2} brightness={0.5} />
      <div className={styles.content}>
        <div className={styles.spinner} />
        <p className={styles.message}>Completing sign in...</p>
      </div>
    </div>
  )
}
