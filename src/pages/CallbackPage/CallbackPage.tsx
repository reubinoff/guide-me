import { useEffect, useContext } from 'react'
import { useNavigate, useSearchParams } from 'react-router-dom'
import { AuthContext } from '../../contexts/AuthContext'
import { MapBackground } from '../../components'
import styles from './CallbackPage.module.css'

export function CallbackPage() {
  const [searchParams] = useSearchParams()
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

      // Extract tokens from URL query params
      // New format: access_token + refresh_token
      // Legacy format: token (just access token)
      const accessToken = searchParams.get('access_token') || searchParams.get('token')
      const refreshToken = searchParams.get('refresh_token')

      console.log('[CallbackPage] Access token from URL:', accessToken ? 'present' : 'missing')
      console.log('[CallbackPage] Refresh token from URL:', refreshToken ? 'present' : 'missing')

      if (!accessToken) {
        console.error('[CallbackPage] No access token found in callback URL')
        navigate('/login')
        return
      }

      try {
        // Set tokens in auth context
        console.log('[CallbackPage] Calling authContext.setTokens...')
        await authContext.setTokens(accessToken, refreshToken)
        console.log('[CallbackPage] Tokens set successfully, navigating to home...')

        // Redirect to home page
        navigate('/', { replace: true })
      } catch (error) {
        console.error('[CallbackPage] Error processing authentication callback:', error)
        navigate('/login')
      }
    }

    processCallback()
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [searchParams, navigate])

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
