import { useEffect } from 'react'
import { useNavigate } from 'react-router-dom'
import { useTranslation } from 'react-i18next'
import { motion } from 'framer-motion'
import { MapBackground } from '../../components'
import { API_CONFIG } from '../../api/config'
import { useAuth } from '../../hooks'
import styles from './LoginPage.module.css'

export function LoginPage() {
  const { t } = useTranslation()
  const navigate = useNavigate()
  const { isAuthenticated, isLoading } = useAuth()

  // Redirect to home if already authenticated
  useEffect(() => {
    // console.log('[LoginPage] Auth state:', { isLoading, isAuthenticated })
    if (!isLoading && isAuthenticated) {
      console.log('[LoginPage] Already authenticated, redirecting to home...')
      navigate('/', { replace: true })
    }
  }, [isAuthenticated, isLoading, navigate])

  const handleGoogleLogin = () => {
    // Redirect to backend OAuth login endpoint
    window.location.href = `${API_CONFIG.baseUrl}/auth/login`
  }

  // Animation variants
  const containerVariants = {
    hidden: { opacity: 0 },
    visible: {
      opacity: 1,
      transition: {
        staggerChildren: 0.15,
        delayChildren: 0.2,
      },
    },
  }

  const cardVariants = {
    hidden: {
      scale: 0.8,
      opacity: 0,
      filter: 'blur(10px)',
    },
    visible: {
      scale: 1,
      opacity: 1,
      filter: 'blur(0px)',
      transition: {
        type: 'spring' as const,
        damping: 20,
        stiffness: 100,
        duration: 0.6,
      },
    },
  }

  const itemVariants = {
    hidden: {
      y: 20,
      opacity: 0,
    },
    visible: {
      y: 0,
      opacity: 1,
      transition: {
        type: 'spring' as const,
        damping: 20,
        stiffness: 100,
      },
    },
  }

  return (
    <div className={styles.container}>
      <MapBackground blur={3} brightness={0.4} />

      <motion.div
        className={styles.content}
        variants={containerVariants}
        initial="hidden"
        animate="visible"
      >
        <motion.div
          className={styles.card}
          variants={cardVariants}
        >
          <motion.div
            className={styles.logoContainer}
            variants={itemVariants}
          >
            <div className={styles.logo}>G</div>
          </motion.div>

          <motion.h1
            className={styles.title}
            variants={itemVariants}
          >
            {t('login.welcome')}
          </motion.h1>

          <motion.p
            className={styles.subtitle}
            variants={itemVariants}
          >
            {t('login.description')}
          </motion.p>

          <motion.button
            type="button"
            onClick={handleGoogleLogin}
            className={styles.googleButton}
            variants={itemVariants}
            whileHover={{
              scale: 1.02,
              transition: { type: 'spring' as const, stiffness: 400, damping: 10 }
            }}
            whileTap={{
              scale: 0.98,
              transition: { type: 'spring' as const, stiffness: 400, damping: 10 }
            }}
          >
            <svg className={styles.googleIcon} viewBox="0 0 24 24">
              <path
                fill="#4285F4"
                d="M22.56 12.25c0-.78-.07-1.53-.2-2.25H12v4.26h5.92c-.26 1.37-1.04 2.53-2.21 3.31v2.77h3.57c2.08-1.92 3.28-4.74 3.28-8.09z"
              />
              <path
                fill="#34A853"
                d="M12 23c2.97 0 5.46-.98 7.28-2.66l-3.57-2.77c-.98.66-2.23 1.06-3.71 1.06-2.86 0-5.29-1.93-6.16-4.53H2.18v2.84C3.99 20.53 7.7 23 12 23z"
              />
              <path
                fill="#FBBC05"
                d="M5.84 14.09c-.22-.66-.35-1.36-.35-2.09s.13-1.43.35-2.09V7.07H2.18C1.43 8.55 1 10.22 1 12s.43 3.45 1.18 4.93l2.85-2.22.81-.62z"
              />
              <path
                fill="#EA4335"
                d="M12 5.38c1.62 0 3.06.56 4.21 1.64l3.15-3.15C17.45 2.09 14.97 1 12 1 7.7 1 3.99 3.47 2.18 7.07l3.66 2.84c.87-2.6 3.3-4.53 6.16-4.53z"
              />
            </svg>
            {t('login.signInWithGoogle')}
          </motion.button>
        </motion.div>
      </motion.div>
    </div>
  )
}
