import { motion } from 'framer-motion'
import { useTranslation } from 'react-i18next'
import { Pin } from 'lucide-react'
import type { Place } from '../../types'
import styles from './PlaceTile.module.css'

interface PlaceTileProps {
  place: Place
  index: number
  radiusMeters: number
  onSelect?: (place: Place) => void
}

export function PlaceTile({
  place,
  index,
  radiusMeters,
  onSelect,
}: PlaceTileProps) {
  const { t } = useTranslation()

  // Format distance with appropriate unit
  const formatDistance = (meters: number) => {
    if (meters >= 1000) {
      return `${(meters / 1000).toFixed(1)} ${t('distance.km')}`
    }
    return `${Math.round(meters)} ${t('distance.m')}`
  }

  // Calculate distance color with multi-stop gradient
  const getDistanceColor = (distance: number, maxRadius: number) => {
    const ratio = Math.min(distance / maxRadius, 1)

    const colorStops: [number, number, number, number][] = [
      [0.00, 0, 200, 80],
      [0.20, 50, 205, 50],
      [0.35, 154, 205, 50],
      [0.50, 255, 215, 0],
      [0.65, 255, 165, 0],
      [0.80, 255, 100, 0],
      [0.90, 255, 50, 50],
      [1.00, 220, 20, 20],
    ]

    let lowerIdx = 0
    for (let i = 0; i < colorStops.length - 1; i++) {
      if (ratio >= colorStops[i][0] && ratio <= colorStops[i + 1][0]) {
        lowerIdx = i
        break
      }
    }

    const lower = colorStops[lowerIdx]
    const upper = colorStops[lowerIdx + 1]
    const range = upper[0] - lower[0]
    const interpolation = range > 0 ? (ratio - lower[0]) / range : 0

    const r = Math.round(lower[1] + (upper[1] - lower[1]) * interpolation)
    const g = Math.round(lower[2] + (upper[2] - lower[2]) * interpolation)
    const b = Math.round(lower[3] + (upper[3] - lower[3]) * interpolation)

    return `rgb(${r}, ${g}, ${b})`
  }

  const formatRating = (rating: number) => {
    return rating > 0 ? rating.toFixed(1) : null
  }

  const handleClick = () => {
    onSelect?.(place)
  }

  const rating = formatRating(place.rating)
  const distance = formatDistance(place.distance_meters)
  const distanceColor = getDistanceColor(place.distance_meters, radiusMeters)

  return (
    <motion.div
      className={styles.tile}
      onClick={handleClick}
      initial={{ opacity: 0, scale: 0.9 }}
      animate={{ opacity: 1, scale: 1 }}
      transition={{
        duration: 0.3,
        delay: 0.05 + index * 0.03,
        ease: [0.25, 0.46, 0.45, 0.94],
      }}
      whileHover={{ scale: 1.02 }}
      whileTap={{ scale: 0.98 }}
      role="button"
      tabIndex={0}
      onKeyDown={(e) => {
        if (e.key === 'Enter' || e.key === ' ') {
          e.preventDefault()
          handleClick()
        }
      }}
      aria-label={`${place.name}, ${rating ? `${rating} stars,` : ''} ${distance}`}
    >
      {/* Background image */}
      <div className={styles.imageContainer}>
        <img
          src={place.thumbnail_url}
          alt={place.name}
          className={styles.image}
          loading="lazy"
        />
        {/* Gradient overlay for text readability */}
        <div className={styles.gradient} />
      </div>

      {/* Content overlay */}
      <div className={styles.content}>
        {/* Top badges */}
        <div className={styles.topBadges}>
          {rating && (
            <span className={styles.ratingBadge}>
              <span className={styles.ratingStar}>★</span>
              <span>{rating}</span>
            </span>
          )}
        </div>

        {/* Bottom info */}
        <div className={styles.bottomInfo}>
          <h3 className={styles.title}>{place.name}</h3>
          <span className={styles.distanceBadge} style={{ color: distanceColor }}>
            <Pin size={10} />
            {distance}
          </span>
        </div>
      </div>
    </motion.div>
  )
}

