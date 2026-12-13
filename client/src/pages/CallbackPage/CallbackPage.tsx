import { useEffect } from 'react'
import { useNavigate } from 'react-router-dom'
import { useAuth } from '../../hooks'
import { MapBackground } from '../../components'
import { checkAuthStatus } from '../../api'
import styles from './CallbackPage.module.css'

export function CallbackPage() {
  const navigate = useNavigate()
  const { initializeFromCookies } = useAuth()

  useEffect(() => {
    const processCallback = async () => {
      console.log('[CallbackPage] Processing callback...')

      try {
        // With HTTP-only cookies, tokens are set automatically by the backend.
        // We just need to verify that the auth cookies are valid by calling the API.
        console.log('[CallbackPage] Verifying auth status via cookies...')
        const user = await checkAuthStatus()

        if (user) {
          console.log('[CallbackPage] Auth verified, user:', user.email)
          // Update auth context with the user info from cookies
          await initializeFromCookies()
          console.log('[CallbackPage] Auth initialized, navigating to home...')

          // Check if there's a saved return URL (e.g., from deep linking)
          const returnUrl = sessionStorage.getItem('returnUrl')
          if (returnUrl) {
            console.log('[CallbackPage] Redirecting to saved URL:', returnUrl)
            sessionStorage.removeItem('returnUrl')
            navigate(returnUrl, { replace: true })
          } else {
            // Redirect to home page
            navigate('/', { replace: true })
          }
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
  }, [navigate, initializeFromCookies])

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
