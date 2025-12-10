import { motion, AnimatePresence } from 'framer-motion'
import { useTranslation } from 'react-i18next'
import { Navigation, Pin, Sparkles, ChevronUp, Loader2, Play } from 'lucide-react'
import type { Place, PlaceDetails } from '../../types'
import { AudioBar } from '../AudioBar'
import styles from './PlaceCard.module.css'
import WikiIcon from '../../assets/wiki.svg'
import GenAIIcon from '../../assets/genai.svg'

interface PlaceCardProps {
  place: Place
  index: number
  radiusMeters: number
  onGenAI?: (place: Place) => void
  onPlayGuide?: (place: Place, guide: string) => void
  onWiki?: (place: Place) => void
  onMaps?: (place: Place) => void
  isExpanded?: boolean
  isLoadingDetails?: boolean
  placeDetails?: PlaceDetails | null
  onCollapse?: () => void
  isSpeaking?: boolean
  isPaused?: boolean
  onPauseSpeech?: () => void
  onResumeSpeech?: () => void
  onStopSpeech?: () => void
}

export function PlaceCard({
  place,
  index,
  radiusMeters,
  onGenAI,
  onPlayGuide,
  onWiki,
  onMaps,
  isExpanded = false,
  isLoadingDetails = false,
  placeDetails = null,
  onCollapse,
  isSpeaking = false,
  isPaused = false,
  onPauseSpeech,
  onResumeSpeech,
  onStopSpeech
}: PlaceCardProps) {
  const { t, i18n } = useTranslation()
  const isRTL = i18n.dir() === 'rtl'

  // Format distance with appropriate unit
  const formatDistance = (meters: number) => {
    if (meters >= 1000) {
      return `${(meters / 1000).toFixed(1)} ${t('distance.km')}`
    }
    return `${Math.round(meters)} ${t('distance.m')}`
  }

  // Calculate distance color with multi-stop gradient
  // Distinct colors from bright green → yellow → orange → red
  const getDistanceColor = (distance: number, maxRadius: number) => {
    const ratio = Math.min(distance / maxRadius, 1)

    // Define color stops using RGB for more distinct colors
    // [position, R, G, B]
    const colorStops: [number, number, number, number][] = [
      [0.00, 0, 200, 80],     // Emerald green (very close)
      [0.20, 50, 205, 50],    // Lime green
      [0.35, 154, 205, 50],   // Yellow-green
      [0.50, 255, 215, 0],    // Gold/Yellow
      [0.65, 255, 165, 0],    // Orange
      [0.80, 255, 100, 0],    // Dark orange
      [0.90, 255, 50, 50],    // Orange-red
      [1.00, 220, 20, 20],    // Red (far)
    ]

    // Find the two stops to interpolate between
    let lowerIdx = 0
    for (let i = 0; i < colorStops.length - 1; i++) {
      if (ratio >= colorStops[i][0] && ratio <= colorStops[i + 1][0]) {
        lowerIdx = i
        break
      }
    }

    const lower = colorStops[lowerIdx]
    const upper = colorStops[lowerIdx + 1]

    // Calculate interpolation factor between the two stops
    const range = upper[0] - lower[0]
    const t = range > 0 ? (ratio - lower[0]) / range : 0

    // Interpolate RGB values
    const r = Math.round(lower[1] + (upper[1] - lower[1]) * t)
    const g = Math.round(lower[2] + (upper[2] - lower[2]) * t)
    const b = Math.round(lower[3] + (upper[3] - lower[3]) * t)

    return `rgb(${r}, ${g}, ${b})`
  }

  // Format rating
  const formatRating = (rating: number) => {
    return rating > 0 ? rating.toFixed(1) : null
  }

  const handleGenAI = (e: React.MouseEvent) => {
    e.stopPropagation()
    if (isExpanded) {
      onCollapse?.()
    } else {
      onGenAI?.(place)
    }
  }

  const handleWiki = (e: React.MouseEvent) => {
    e.stopPropagation()
    onWiki?.(place)
  }

  const handleMaps = (e: React.MouseEvent) => {
    e.stopPropagation()
    onMaps?.(place)
  }

  const handlePlayGuide = (e: React.MouseEvent) => {
    e.stopPropagation()
    if (placeDetails?.guide) {
      onPlayGuide?.(place, placeDetails.guide)
    }
  }

  const handleCollapse = (e: React.MouseEvent) => {
    e.stopPropagation()
    onCollapse?.()
  }

  const rating = formatRating(place.rating)
  const distance = formatDistance(place.distance_meters)
  const distanceColor = getDistanceColor(place.distance_meters, radiusMeters)

  return (
    <motion.li
      className={`${styles.card} ${isExpanded ? styles.expanded : ''}`}
      initial={{ opacity: 0 }}
      animate={{ opacity: 1 }}
      transition={{
        duration: 0.3,
        delay: index * 0.06,
      }}
      layout
    >
      {/* Noise texture overlay */}
      <div className={styles.noiseOverlay} aria-hidden="true" />

      {/* Main content */}
      <div className={styles.mainContent}>
        {/* Thumbnail */}
        <div className={styles.thumbnailWrapper}>
          <img
            src={place.thumbnail_url}
            alt={place.name}
            className={styles.thumbnail}
            loading="lazy"
          />
          {/* Distance badge */}
          <span className={styles.distanceBadge} style={{ color: distanceColor }}>
            <Pin size={10} />
            {distance}
          </span>
        </div>

        {/* Info section */}
        <div className={styles.info}>
          <h3 className={styles.name}>{place.name}</h3>
        </div>

        {/* Collapse button when expanded */}
        {isExpanded && (
          <motion.button
            className={styles.collapseButton}
            onClick={handleCollapse}
            initial={{ opacity: 0, scale: 0.8 }}
            animate={{ opacity: 1, scale: 1 }}
            whileHover={{ scale: 1.1 }}
            whileTap={{ scale: 0.9 }}
            aria-label={t('placeCard.collapseDetails')}
          >
            <ChevronUp size={18} />
          </motion.button>
        )}
      </div>

      {/* AI Details Section */}
      <AnimatePresence>
        {isExpanded && (
          <motion.div
            className={styles.detailsSection}
            initial={{ height: 0, opacity: 0 }}
            animate={{ height: 'auto', opacity: 1 }}
            exit={{ height: 0, opacity: 0 }}
            transition={{ duration: 0.3, ease: 'easeInOut' }}
          >
            {isLoadingDetails ? (
              <div className={styles.loadingState}>
                <motion.div
                  animate={{ rotate: 360 }}
                  transition={{ duration: 1, repeat: Infinity, ease: 'linear' }}
                >
                  <Loader2 size={24} className={styles.loadingIcon} />
                </motion.div>
                <span className={styles.loadingText}>{t('placeCard.generatingInsights')}</span>
              </div>
            ) : placeDetails ? (
              <div className={styles.detailsContent}>
                {/* Summary */}
                <div className={styles.summarySection}>
                  <div className={styles.sectionHeader}>
                    <Sparkles size={14} className={styles.sectionIcon} />
                    <span>{t('placeCard.summary')}</span>
                  </div>
                  <p className={styles.summaryText}>{placeDetails.summary}</p>
                </div>

                {/* Highlights */}
                {placeDetails.highlights.length > 0 && (
                  <div className={styles.highlightsSection}>
                    <div className={styles.sectionHeader}>
                      <Sparkles size={14} className={styles.sectionIcon} />
                      <span>{t('placeCard.highlights')}</span>
                    </div>
                    <ul className={styles.highlightsList}>
                      {placeDetails.highlights.map((highlight, idx) => (
                        <motion.li
                          key={idx}
                          className={styles.highlightItem}
                          initial={{ opacity: 0, x: isRTL ? 10 : -10 }}
                          animate={{ opacity: 1, x: 0 }}
                          transition={{ delay: idx * 0.1 }}
                        >
                          <span className={styles.highlightBullet}>◆</span>
                          <span className={styles.highlightText}>{highlight}</span>
                        </motion.li>
                      ))}
                    </ul>
                  </div>
                )}
              </div>
            ) : null}
          </motion.div>
        )}
      </AnimatePresence>

      {/* Bottom row: AudioBar when speaking, otherwise rating + icons */}
      <div className={styles.bottomRow}>
        <AnimatePresence mode="wait">
          {isSpeaking ? (
            <motion.div
              key="audio-bar"
              className={styles.audioBarWrapper}
              initial={{ opacity: 0, y: 10 }}
              animate={{ opacity: 1, y: 0 }}
              exit={{ opacity: 0, y: -10 }}
              transition={{ duration: 0.2 }}
            >
              <AudioBar
                isPaused={isPaused}
                onPause={onPauseSpeech || (() => {})}
                onResume={onResumeSpeech || (() => {})}
                onStop={onStopSpeech || (() => {})}
              />
            </motion.div>
          ) : (
            <motion.div
              key="actions"
              className={styles.actionsRow}
              initial={{ opacity: 0, y: -10 }}
              animate={{ opacity: 1, y: 0 }}
              exit={{ opacity: 0, y: 10 }}
              transition={{ duration: 0.2 }}
            >
              {rating && (
                <span className={styles.ratingBadge}>
                  <span className={styles.ratingStar}>★</span>
                  <span>{rating}</span>
                </span>
              )}
              <div className={styles.actions}>
                {placeDetails?.guide && (
                  <motion.button
                    className={`${styles.iconButton} ${styles.playButton}`}
                    onClick={handlePlayGuide}
                    aria-label={t('placeCard.playGuide')}
                    initial={{ opacity: 0, scale: 0 }}
                    animate={{ opacity: 1, scale: 1 }}
                    whileHover={{ scale: 1.15 }}
                    whileTap={{ scale: 0.9 }}
                  >
                    <Play size={20} fill="currentColor" />
                  </motion.button>
                )}
                <motion.button
                  className={`${styles.iconButton} ${styles.aiButton} ${isExpanded ? styles.active : ''}`}
                  onClick={handleGenAI}
                  aria-label={isExpanded ? t('placeCard.closeAiDetails') : t('placeCard.askAi')}
                  whileHover={{ scale: 1.15 }}
                  whileTap={{ scale: 0.9 }}
                >
                  <img src={GenAIIcon} alt="" className={styles.svgIcon} />
                </motion.button>

                <motion.button
                  className={`${styles.iconButton} ${styles.wikiButton}`}
                  onClick={handleWiki}
                  aria-label={t('placeCard.viewOnWikipedia')}
                  whileHover={{ scale: 1.15 }}
                  whileTap={{ scale: 0.9 }}
                >
                  <img src={WikiIcon} alt="" className={styles.svgIcon} />
                </motion.button>

                <motion.button
                  className={`${styles.iconButton} ${styles.mapsButton}`}
                  onClick={handleMaps}
                  aria-label={t('placeCard.openInMaps')}
                  whileHover={{ scale: 1.15 }}
                  whileTap={{ scale: 0.9 }}
                >
                  <Navigation size={20} />
                </motion.button>
              </div>
            </motion.div>
          )}
        </AnimatePresence>
      </div>
    </motion.li>
  )
}
