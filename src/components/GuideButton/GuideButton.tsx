import { motion, useMotionValue, useSpring, useTransform } from 'framer-motion'
import { useEffect, useRef } from 'react'
import styles from './GuideButton.module.css'

interface GuideButtonProps {
  onClick?: () => void
  label?: string
  isLoading?: boolean
  disabled?: boolean
}

export function GuideButton({
  onClick,
  label = 'GUIDE ME',
  isLoading = false,
  disabled = false,
}: GuideButtonProps) {
  const buttonRef = useRef<HTMLButtonElement>(null)
  
  // Magnetic effect - track mouse position
  const mouseX = useMotionValue(0)
  const mouseY = useMotionValue(0)
  
  // Spring physics for smooth magnetic effect
  const springConfig = { damping: 25, stiffness: 150 }
  const x = useSpring(mouseX, springConfig)
  const y = useSpring(mouseY, springConfig)
  
  // Rotation based on mouse position
  const rotateX = useTransform(y, [-100, 100], [10, -10])
  const rotateY = useTransform(x, [-100, 100], [-10, 10])
  
  useEffect(() => {
    const button = buttonRef.current
    if (!button || disabled || isLoading) return
    
    const handleMouseMove = (e: MouseEvent) => {
      const rect = button.getBoundingClientRect()
      const centerX = rect.left + rect.width / 2
      const centerY = rect.top + rect.height / 2
      
      const distanceX = e.clientX - centerX
      const distanceY = e.clientY - centerY
      const distance = Math.sqrt(distanceX ** 2 + distanceY ** 2)
      
      // Only activate magnetic effect within 100px radius
      if (distance < 100) {
        mouseX.set(distanceX * 0.3)
        mouseY.set(distanceY * 0.3)
      } else {
        mouseX.set(0)
        mouseY.set(0)
      }
    }
    
    const handleMouseLeave = () => {
      mouseX.set(0)
      mouseY.set(0)
    }
    
    window.addEventListener('mousemove', handleMouseMove)
    button.addEventListener('mouseleave', handleMouseLeave)
    
    return () => {
      window.removeEventListener('mousemove', handleMouseMove)
      button.removeEventListener('mouseleave', handleMouseLeave)
    }
  }, [disabled, isLoading, mouseX, mouseY])
  
  return (
    <motion.button
      ref={buttonRef}
      className={`${styles.button} ${isLoading ? styles.loading : ''}`}
      onClick={onClick}
      type="button"
      disabled={disabled || isLoading}
      style={
        !isLoading
          ? {
              x,
              y,
              rotateX,
              rotateY,
            }
          : {}
      }
      initial={{ scale: 0, opacity: 0 }}
      animate={{ scale: 1, opacity: 1 }}
      transition={{
        type: 'spring',
        damping: 15,
        stiffness: 150,
        duration: 0.5,
      }}
      whileHover={
        !disabled && !isLoading
          ? { scale: 1.05, transition: { type: 'spring', stiffness: 300 } }
          : {}
      }
      whileTap={
        !disabled && !isLoading
          ? { scale: 0.95, filter: 'brightness(0.9)' }
          : {}
      }
    >
      {/* Noise texture overlay */}
      <div className={styles.noiseOverlay} aria-hidden="true" />
      
      {isLoading ? (
        <div className={styles.loadingContainer}>
          {/* Radar container - fills entire button */}
          <div className={styles.radarContainer}>
            {/* Radar circles - scaled to button size */}
            <div className={styles.radarCircle} style={{ width: '45px', height: '45px' }} />
            <div className={styles.radarCircle} style={{ width: '90px', height: '90px' }} />
            <div className={styles.radarCircle} style={{ width: '135px', height: '135px' }} />
            <div className={styles.radarCircle} style={{ width: '170px', height: '170px' }} />
            
            {/* Rotating sweep - full button */}
            <motion.div
              className={styles.radarSweep}
              animate={{
                rotate: [0, 360],
              }}
              transition={{
                duration: 2.5,
                repeat: Infinity,
                ease: 'linear',
              }}
            />
            
            {/* Center dot with pulse */}
            <motion.div
              className={styles.radarCenter}
              animate={{
                scale: [1, 1.3, 1],
                boxShadow: [
                  '0 0 10px rgba(255, 255, 255, 0.6), 0 0 20px rgba(255, 107, 91, 0.4)',
                  '0 0 20px rgba(255, 255, 255, 0.9), 0 0 40px rgba(255, 107, 91, 0.7)',
                  '0 0 10px rgba(255, 255, 255, 0.6), 0 0 20px rgba(255, 107, 91, 0.4)',
                ],
              }}
              transition={{
                duration: 1.5,
                repeat: Infinity,
                ease: 'easeInOut',
              }}
            />
            
            {/* Scanning blips - positioned around button */}
            <motion.div
              className={styles.radarBlip}
              style={{ top: '25%', left: '65%' }}
              animate={{
                opacity: [0, 1, 0],
                scale: [0.8, 1.2, 0.8],
              }}
              transition={{
                duration: 2.5,
                repeat: Infinity,
                ease: 'easeInOut',
              }}
            />
            <motion.div
              className={styles.radarBlip}
              style={{ top: '70%', left: '30%' }}
              animate={{
                opacity: [0, 1, 0],
                scale: [0.8, 1.2, 0.8],
              }}
              transition={{
                duration: 2.5,
                repeat: Infinity,
                ease: 'easeInOut',
                delay: 0.8,
              }}
            />
            <motion.div
              className={styles.radarBlip}
              style={{ top: '40%', left: '75%' }}
              animate={{
                opacity: [0, 1, 0],
                scale: [0.8, 1.2, 0.8],
              }}
              transition={{
                duration: 2.5,
                repeat: Infinity,
                ease: 'easeInOut',
                delay: 1.6,
              }}
            />
            <motion.div
              className={styles.radarBlip}
              style={{ top: '60%', left: '20%' }}
              animate={{
                opacity: [0, 1, 0],
                scale: [0.8, 1.2, 0.8],
              }}
              transition={{
                duration: 2.5,
                repeat: Infinity,
                ease: 'easeInOut',
                delay: 0.4,
              }}
            />
          </div>
        </div>
      ) : (
        <span className={styles.text}>{label}</span>
      )}
    </motion.button>
  )
}
