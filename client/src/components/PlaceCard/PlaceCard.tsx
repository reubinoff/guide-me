import { motion, AnimatePresence } from 'framer-motion'
import { useTranslation } from 'react-i18next'
import { Navigation, Pin, Sparkles, Play, Pause, Square, Share2 } from 'lucide-react'
import ReactMarkdown from 'react-markdown'
import { useState, useEffect, useRef, useCallback } from 'react'
import type { Place, PlaceDetails } from '../../types'
import { useTypingEffect } from '../../hooks'
import { checkPlaceSpeechReady, generatePlaceSpeech, getPlaceSpeechAudio } from '../../api'
import styles from './PlaceCard.module.css'
import WikiIcon from '../../assets/wiki.svg'
import GenAIIcon from '../../assets/genai.svg'

interface PlaceCardProps {
  place: Place
  index: number
  radiusMeters: number
  onGenAI?: (place: Place) => void
  onWiki?: (place: Place) => void
  onMaps?: (place: Place) => void
  isExpanded?: boolean
  placeDetails?: PlaceDetails | null
  onCollapse?: () => void
}

export function PlaceCard({
  place,
  index,
  radiusMeters,
  onGenAI,
  onWiki,
  onMaps,
  isExpanded = false,
  placeDetails = null,
  onCollapse,
}: PlaceCardProps) {
  const { t } = useTranslation()

  // Speech state - derive from isExpanded for display
  const [speechReady, setSpeechReady] = useState(false)
  const [speechRequested, setSpeechRequested] = useState(false)
  const [speechFailed, setSpeechFailed] = useState(false)
  const [audioState, setAudioState] = useState<'idle' | 'playing' | 'paused' | 'loading'>('idle')
  const listenGenerationRef = useRef(0)
  const [audioUrl, setAudioUrl] = useState<string | null>(null)
  const audioUrlRef = useRef<string | null>(null)
  const [currentTime, setCurrentTime] = useState(0)
  const [duration, setDuration] = useState(0)
  const audioRef = useRef<HTMLAudioElement | null>(null)
  const pollingRef = useRef<ReturnType<typeof setInterval> | null>(null)

  // Derive speech status from isExpanded, speechReady, and audioState
  const speechStatus = !isExpanded
    ? null
    : speechFailed
      ? 'failed'
      : audioState === 'loading' || (speechRequested && !speechReady)
        ? 'checking'
        : audioState !== 'idle'
          ? audioState
          : speechReady
            ? 'ready'
            : 'idle'

  // Determine if we're currently streaming
  const isStreaming = placeDetails?.isStreaming ?? false

  // Apply Gemini-style fade-in effect to the markdown content
  const { paragraphs, isRevealing, skipTransition, skip } = useTypingEffect({
    text: placeDetails?.markdown ?? '',
    paragraphDelay: 400, // Delay between paragraphs
    enabled: true
  })

  // Poll only after the user taps Listen; never on expand alone.
  useEffect(() => {
    const cleanup = () => {
      if (pollingRef.current) {
        clearInterval(pollingRef.current)
        pollingRef.current = null
      }
      if (audioRef.current) {
        audioRef.current.pause()
        audioRef.current.currentTime = 0
        audioRef.current = null
      }
      if (audioUrlRef.current) {
        URL.revokeObjectURL(audioUrlRef.current)
        audioUrlRef.current = null
      }
      setSpeechReady(false)
      setSpeechRequested(false)
      setSpeechFailed(false)
      setAudioState('idle')
      setCurrentTime(0)
      setDuration(0)
      setAudioUrl(null)
      listenGenerationRef.current += 1
    }

    if (!isExpanded) {
      cleanup()
      return
    }

    return () => {
      if (pollingRef.current) {
        clearInterval(pollingRef.current)
        pollingRef.current = null
      }
      if (audioRef.current) {
        audioRef.current.pause()
        audioRef.current.currentTime = 0
        audioRef.current = null
      }
      listenGenerationRef.current += 1
    }
  }, [isExpanded, place.id]) // audioUrl revoked via ref

  // Revoke audio URL when it changes or component unmounts
  useEffect(() => {
    return () => {
      if (audioUrlRef.current) {
        URL.revokeObjectURL(audioUrlRef.current)
        audioUrlRef.current = null
      }
    }
  }, [audioUrl])

  // Handle audio playback — Listen submits generation on demand.
  const handlePlayAudio = useCallback(async () => {
    if (audioState === 'playing' && audioRef.current) {
      audioRef.current.pause()
      setAudioState('paused')
      return
    }

    if (audioState === 'paused' && audioRef.current) {
      await audioRef.current.play()
      setAudioState('playing')
      return
    }

    if (audioState === 'loading') {
      return
    }

    const generation = ++listenGenerationRef.current
    setSpeechRequested(true)
    setSpeechFailed(false)
    setAudioState('loading')

    try {
      await generatePlaceSpeech({ placeId: place.id })
      if (listenGenerationRef.current !== generation) {
        return
      }

      let attempts = 0
      const maxAttempts = 24 // ~2 minutes at 5s
      while (attempts < maxAttempts) {
        if (listenGenerationRef.current !== generation) {
          return
        }
        const ready = await checkPlaceSpeechReady({ placeId: place.id })
        if (ready) {
          setSpeechReady(true)
          break
        }
        attempts += 1
        await new Promise((resolve) => setTimeout(resolve, 5000))
      }

      if (listenGenerationRef.current !== generation) {
        return
      }
      if (attempts >= maxAttempts && !speechReady) {
        setSpeechFailed(true)
        setAudioState('idle')
        return
      }

      const blob = await getPlaceSpeechAudio({ placeId: place.id })
      if (listenGenerationRef.current !== generation) {
        return
      }
      const url = URL.createObjectURL(blob)
      setAudioUrl((prev) => {
        if (prev) {
          URL.revokeObjectURL(prev)
        }
        audioUrlRef.current = url
        return url
      })

      const audio = new Audio(url)
      audioRef.current = audio
      audio.onended = () => {
        setAudioState('idle')
        setCurrentTime(0)
      }
      audio.onpause = () => {
        setAudioState((current) => (current === 'idle' ? 'idle' : 'paused'))
      }
      audio.onplay = () => {
        setAudioState('playing')
      }
      audio.ontimeupdate = () => {
        setCurrentTime(audio.currentTime)
      }
      audio.onloadedmetadata = () => {
        setDuration(audio.duration)
      }

      try {
        await audio.play()
        setAudioState('playing')
      } catch (error) {
        console.error('Automatic playback blocked; ready for manual play', error)
        setAudioState('paused')
      }
    } catch (error) {
      if (listenGenerationRef.current !== generation) {
        return
      }
      console.error('Failed to prepare audio:', error)
      setSpeechFailed(true)
      setAudioState('idle')
    }
  }, [audioState, place.id, speechReady])

  const handleStopAudio = useCallback(() => {
    if (audioRef.current) {
      audioRef.current.pause()
      audioRef.current.currentTime = 0
      setAudioState('idle')
      setCurrentTime(0)
    }
  }, [])

  // Format time in MM:SS format
  const formatTime = (seconds: number) => {
    if (!isFinite(seconds) || seconds < 0) return '0:00'
    const mins = Math.floor(seconds / 60)
    const secs = Math.floor(seconds % 60)
    return `${mins}:${secs.toString().padStart(2, '0')}`
  }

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
    const interpolation = range > 0 ? (ratio - lower[0]) / range : 0

    // Interpolate RGB values
    const r = Math.round(lower[1] + (upper[1] - lower[1]) * interpolation)
    const g = Math.round(lower[2] + (upper[2] - lower[2]) * interpolation)
    const b = Math.round(lower[3] + (upper[3] - lower[3]) * interpolation)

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

  const handleShare = async (e: React.MouseEvent) => {
    e.stopPropagation()

    // Use internal database ID for deep linking
    const shareUrl = `${window.location.origin}/?placeId=${place.id}`
    const shareData = {
      title: `${place.name} - Guide Me`,
      text: `Check out ${place.name} on Guide Me!`,
      url: shareUrl
    }

    try {
      if (navigator.share) {
        await navigator.share(shareData)
      } else {
        // Fallback for desktop: copy to clipboard
        await navigator.clipboard.writeText(shareUrl)
        alert(t('placeCard.linkCopied'))
      }
    } catch (error) {
      // User cancelled share or error occurred
      console.log('Share cancelled or failed:', error)
    }
  }

  const handleContentClick = () => {
    // Skip reveal animation when user clicks on the content
    if (isRevealing) {
      skip()
    }
  }

  const rating = formatRating(place.rating)
  const distance = formatDistance(place.distance_meters)
  const distanceColor = getDistanceColor(place.distance_meters, radiusMeters)

  return (
    <motion.div
      className={`${styles.card} ${isExpanded ? styles.expanded : ''}`}
      initial={{ opacity: 0, y: 20 }}
      animate={{ opacity: 1, y: 0 }}
      transition={{
        duration: 0.4,
        delay: 0.1 + index * 0.05,
        ease: [0.25, 0.46, 0.45, 0.94], // easeOutQuad
      }}
    >
      {/* Noise texture overlay */}
      <div className={styles.noiseOverlay} aria-hidden="true" />

      {/* Hero image section - shown when expanded */}
      {isExpanded && (
        <motion.div
          className={styles.heroSection}
          initial={{ opacity: 0 }}
          animate={{ opacity: 1 }}
          transition={{ duration: 0.3 }}
        >
          <img
            src={place.thumbnail_url}
            alt={place.name}
            className={styles.heroImage}
          />
          <div className={styles.heroGradient} />
          <div className={styles.heroBadges}>
            {rating && (
              <span className={styles.heroRatingBadge}>
                <span className={styles.ratingStar}>★</span>
                <span>{rating}</span>
              </span>
            )}
            <span className={styles.heroDistanceBadge} style={{ color: distanceColor }}>
              <Pin size={12} />
              {distance}
            </span>
          </div>
        </motion.div>
      )}

      {/* Main content - compact header when expanded, full when collapsed */}
      <div className={`${styles.mainContent} ${isExpanded ? styles.mainContentExpanded : ''}`}>
        {/* Thumbnail - only show when NOT expanded */}
        {!isExpanded && (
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
        )}

        {/* Info section */}
        <div className={styles.info}>
          <h3 className={styles.name}>{place.name}</h3>
        </div>
      </div>

      {/* AI Details Section */}
      <AnimatePresence>
        {isExpanded && (
          <motion.div
            className={styles.detailsSection}
            initial={{ opacity: 0 }}
            animate={{ opacity: 1 }}
            exit={{ opacity: 0 }}
            transition={{ duration: 0.2, ease: 'easeOut' }}
          >
            <div className={styles.detailsContent}>
              {/* Section Header */}
              <div className={styles.sectionHeader}>
                <Sparkles size={14} className={styles.sectionIcon} />
                <span>{t('placeCard.aiInsights')}</span>

                {/* Listen / retry when narration has not been requested yet */}
                {(speechStatus === 'idle' || speechStatus === 'failed') && (
                  <button
                    type="button"
                    className={styles.playButton}
                    onClick={handlePlayAudio}
                    aria-label={speechStatus === 'failed' ? t('placeCard.retryAudio', { defaultValue: 'Retry audio' }) : t('placeCard.playAudio')}
                  >
                    {speechStatus === 'failed' ? t('common.retry', { defaultValue: 'Retry' }) : t('placeCard.playAudio')}
                  </button>
                )}

                {/* Speech Status Indicator - Loading dots */}
                {speechStatus === 'checking' && (
                  <div className={styles.loadingDots} title={t('placeCard.preparingAudio')}>
                    <span className={styles.dot} />
                    <span className={styles.dot} />
                    <span className={styles.dot} />
                  </div>
                )}
              </div>

              {/* Mini Audio Player - Shows when speech is ready */}
              <AnimatePresence>
                {(speechStatus === 'ready' || speechStatus === 'playing' || speechStatus === 'paused') && (
                  <motion.div
                    className={styles.miniPlayer}
                    initial={{ opacity: 0, height: 0 }}
                    animate={{ opacity: 1, height: 'auto' }}
                    exit={{ opacity: 0, height: 0 }}
                    transition={{ duration: 0.3 }}
                  >
                    {/* Glow effect */}
                    <div className={`${styles.playerGlow} ${speechStatus !== 'playing' ? styles.playerGlowPaused : ''}`} />

                    {/* Player content */}
                    <div className={styles.playerContent}>
                      {/* Equalizer Bars */}
                      <div className={`${styles.equalizer} ${speechStatus !== 'playing' ? styles.equalizerPaused : ''}`}>
                        {Array.from({ length: 12 }).map((_, idx) => (
                          <div
                            key={idx}
                            className={`${styles.eqBar} ${speechStatus !== 'playing' ? styles.eqBarPaused : ''}`}
                            style={{ animationDelay: `${idx * 0.05}s` }}
                          />
                        ))}
                      </div>

                      {/* Time display and progress */}
                      {(speechStatus === 'playing' || speechStatus === 'paused') && duration > 0 && (
                        <div className={styles.timeDisplay}>
                          <div className={styles.progressBar}>
                            <div
                              className={styles.progressFill}
                              style={{ width: `${(currentTime / duration) * 100}%` }}
                            />
                          </div>
                          <div className={styles.timeLabels}>
                            <span className={styles.currentTime}>{formatTime(currentTime)}</span>
                            <span className={styles.remainingTime}>-{formatTime(duration - currentTime)}</span>
                          </div>
                        </div>
                      )}

                      {/* Controls */}
                      <div className={styles.playerControls}>
                        <motion.button
                          className={styles.playerButton}
                          onClick={handlePlayAudio}
                          whileHover={{ scale: 1.1 }}
                          whileTap={{ scale: 0.9 }}
                          aria-label={speechStatus === 'playing' ? t('placeCard.pauseAudio') : t('placeCard.playAudio')}
                        >
                          <AnimatePresence mode="wait">
                            {speechStatus !== 'playing' ? (
                              <motion.div
                                key="play"
                                initial={{ opacity: 0, rotate: -90 }}
                                animate={{ opacity: 1, rotate: 0 }}
                                exit={{ opacity: 0, rotate: 90 }}
                              >
                                <Play size={16} fill="currentColor" />
                              </motion.div>
                            ) : (
                              <motion.div
                                key="pause"
                                initial={{ opacity: 0, rotate: 90 }}
                                animate={{ opacity: 1, rotate: 0 }}
                                exit={{ opacity: 0, rotate: -90 }}
                              >
                                <Pause size={16} />
                              </motion.div>
                            )}
                          </AnimatePresence>
                        </motion.button>

                        {(speechStatus === 'playing' || speechStatus === 'paused') && (
                          <motion.button
                            className={styles.stopPlayerButton}
                            onClick={handleStopAudio}
                            initial={{ opacity: 0, scale: 0 }}
                            animate={{ opacity: 1, scale: 1 }}
                            exit={{ opacity: 0, scale: 0 }}
                            whileHover={{ scale: 1.1 }}
                            whileTap={{ scale: 0.9 }}
                            aria-label={t('placeCard.stopAudio')}
                          >
                            <Square size={12} fill="currentColor" />
                          </motion.button>
                        )}
                      </div>
                    </div>
                  </motion.div>
                )}
              </AnimatePresence>

              {/* Markdown Content */}
              <div
                className={styles.markdownContent}
                onClick={handleContentClick}
                style={{ cursor: isRevealing ? 'pointer' : 'default' }}
                title={isRevealing ? t('placeCard.clickToSkip') : undefined}
              >
                {paragraphs.length > 0 ? (
                  <>
                    {paragraphs.map((paragraph) => (
                      <div
                        key={paragraph.id}
                        className={`${styles.paragraph} ${
                          paragraph.isVisible ? styles.paragraphVisible : ''
                        } ${skipTransition ? styles.noTransition : ''}`}
                      >
                        <ReactMarkdown>{paragraph.content}</ReactMarkdown>
                      </div>
                    ))}
                    {(isStreaming || isRevealing) && <span className={styles.cursor}>|</span>}
                  </>
                ) : isStreaming ? (
                  <span className={styles.cursor}>|</span>
                ) : null}
              </div>

            </div>
          </motion.div>
        )}
      </AnimatePresence>

      {/* Bottom row: rating + icons */}
      <div className={styles.bottomRow}>
        <div className={styles.actionsRow}>
          <div className={styles.leftActions}>
            {!isExpanded && rating && (
              <span className={styles.ratingBadge}>
                <span className={styles.ratingStar}>★</span>
                <span>{rating}</span>
              </span>
            )}
            <motion.button
              className={`${styles.iconButton} ${styles.shareButton}`}
              onClick={handleShare}
              aria-label={t('placeCard.share')}
              whileHover={{ scale: 1.15 }}
              whileTap={{ scale: 0.9 }}
            >
              <Share2 size={18} />
            </motion.button>
          </div>
          <div className={styles.actions}>
            {!isExpanded && (
              <motion.button
                className={`${styles.iconButton} ${styles.aiButton}`}
                onClick={handleGenAI}
                aria-label={t('placeCard.askAi')}
                whileHover={{ scale: 1.15 }}
                whileTap={{ scale: 0.9 }}
              >
                <img src={GenAIIcon} alt="" className={styles.svgIcon} />
              </motion.button>
            )}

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
        </div>
      </div>
    </motion.div>
  )
}
