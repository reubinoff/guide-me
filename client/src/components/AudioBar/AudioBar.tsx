import { motion, AnimatePresence } from 'framer-motion'
import { useTranslation } from 'react-i18next'
import { Pause, Play, Square } from 'lucide-react'
import styles from './AudioBar.module.css'

interface AudioBarProps {
  isPaused: boolean
  onPause: () => void
  onResume: () => void
  onStop: () => void
}

// Number of bars for the equalizer
const BAR_COUNT = 20

export function AudioBar({ isPaused, onPause, onResume, onStop }: AudioBarProps) {
  const { t } = useTranslation()

  const handlePauseResume = (e: React.MouseEvent) => {
    e.stopPropagation()
    if (isPaused) {
      onResume()
    } else {
      onPause()
    }
  }

  const handleStop = (e: React.MouseEvent) => {
    e.stopPropagation()
    onStop()
  }

  return (
    <motion.div
      className={styles.audioBar}
      initial={{ opacity: 0, y: 10, scale: 0.95 }}
      animate={{ opacity: 1, y: 0, scale: 1 }}
      exit={{ opacity: 0, y: -10, scale: 0.95 }}
      transition={{ duration: 0.3, ease: [0.4, 0, 0.2, 1] }}
    >
      {/* Glow effect */}
      <div className={`${styles.glow} ${isPaused ? styles.glowPaused : ''}`} />

      {/* Glass overlay */}
      <div className={styles.glassOverlay} />

      {/* Content */}
      <div className={styles.content}>
        {/* Wave Visualization */}
        <div className={`${styles.visualization} ${isPaused ? styles.visualizationPaused : ''}`}>
          {Array.from({ length: BAR_COUNT }).map((_, index) => (
            <div
              key={index}
              className={`${styles.bar} ${isPaused ? styles.barPaused : ''}`}
              style={{
                animationDelay: `${index * 0.05}s`,
              }}
            />
          ))}
        </div>

        {/* Controls */}
        <div className={styles.controls}>
          <motion.button
            className={`${styles.controlButton} ${styles.pauseButton}`}
            onClick={handlePauseResume}
            aria-label={isPaused ? t('audioBar.resume') : t('audioBar.pause')}
            whileHover={{ scale: 1.1 }}
            whileTap={{ scale: 0.9 }}
          >
            <AnimatePresence mode="wait">
              {isPaused ? (
                <motion.div
                  key="play"
                  initial={{ opacity: 0, rotate: -90 }}
                  animate={{ opacity: 1, rotate: 0 }}
                  exit={{ opacity: 0, rotate: 90 }}
                  transition={{ duration: 0.15 }}
                >
                  <Play size={16} fill="currentColor" />
                </motion.div>
              ) : (
                <motion.div
                  key="pause"
                  initial={{ opacity: 0, rotate: 90 }}
                  animate={{ opacity: 1, rotate: 0 }}
                  exit={{ opacity: 0, rotate: -90 }}
                  transition={{ duration: 0.15 }}
                >
                  <Pause size={16} />
                </motion.div>
              )}
            </AnimatePresence>
          </motion.button>

          <motion.button
            className={`${styles.controlButton} ${styles.stopButton}`}
            onClick={handleStop}
            aria-label={t('audioBar.stop')}
            whileHover={{ scale: 1.1 }}
            whileTap={{ scale: 0.9 }}
          >
            <Square size={14} fill="currentColor" />
          </motion.button>
        </div>
      </div>
    </motion.div>
  )
}
