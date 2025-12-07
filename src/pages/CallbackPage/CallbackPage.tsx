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

      // Extract token from URL query params
      const token = searchParams.get('token')
      console.log('[CallbackPage] Token from URL:', token?.substring(0, 20) + '...')

      if (!token) {
        console.error('[CallbackPage] No token found in callback URL')
        navigate('/login')
        return
      }

      try {
        // Set token in auth context (which will decode it and update user state)
        // Wait for the async operation to complete before navigating
        console.log('[CallbackPage] Calling authContext.setToken...')
        await authContext.setToken(token)
        console.log('[CallbackPage] Token set successfully, navigating to home...')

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
