import { motion } from 'framer-motion'
import { Navigation, Pin } from 'lucide-react'
import type { Place } from '../../types'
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
}

export function PlaceCard({ place, index, radiusMeters, onGenAI, onWiki, onMaps }: PlaceCardProps) {
  // Format distance with appropriate unit
  const formatDistance = (meters: number) => {
    if (meters >= 1000) {
      return `${(meters / 1000).toFixed(1)} km`
    }
    return `${Math.round(meters)} m`
  }
  
  // Calculate distance color: green (close) to red (far)
  const getDistanceColor = (distance: number, maxRadius: number) => {
    // Clamp ratio between 0 and 1
    const ratio = Math.min(distance / maxRadius, 1)
    
    // Interpolate from green to yellow to red
    // Green: hsl(120, 70%, 50%) -> Yellow: hsl(60, 70%, 50%) -> Red: hsl(0, 70%, 50%)
    const hue = 120 * (1 - ratio) // 120 (green) to 0 (red)
    return `hsl(${hue}, 70%, 50%)`
  }
  
  // Format rating
  const formatRating = (rating: number) => {
    return rating > 0 ? rating.toFixed(1) : null
  }
  
  const handleGenAI = (e: React.MouseEvent) => {
    e.stopPropagation()
    onGenAI?.(place)
  }

  const handleWiki = (e: React.MouseEvent) => {
    e.stopPropagation()
    onWiki?.(place)
  }

  const handleMaps = (e: React.MouseEvent) => {
    e.stopPropagation()
    onMaps?.(place)
  }
  
  const rating = formatRating(place.rating)
  const distance = formatDistance(place.distance_meters)
  const distanceColor = getDistanceColor(place.distance_meters, radiusMeters)
  
  return (
    <motion.li
      className={styles.card}
      initial={{ opacity: 0 }}
      animate={{ opacity: 1 }}
      transition={{
        duration: 0.3,
        delay: index * 0.06,
      }}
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
      </div>
      
      {/* Bottom row: rating on left, icons on right */}
      <div className={styles.bottomRow}>
        {rating && (
          <span className={styles.ratingBadge}>
            ★ {rating}
          </span>
        )}
        <div className={styles.actions}>
        <motion.button
          className={`${styles.iconButton} ${styles.aiButton}`}
          onClick={handleGenAI}
          aria-label="Ask AI about this place"
          whileHover={{ scale: 1.15 }}
          whileTap={{ scale: 0.9 }}
        >
          <img src={GenAIIcon} alt="" className={styles.svgIcon} />
        </motion.button>
        
        <motion.button
          className={`${styles.iconButton} ${styles.wikiButton}`}
          onClick={handleWiki}
          aria-label="View on Wikipedia"
          whileHover={{ scale: 1.15 }}
          whileTap={{ scale: 0.9 }}
        >
          <img src={WikiIcon} alt="" className={styles.svgIcon} />
        </motion.button>
        
        <motion.button
          className={`${styles.iconButton} ${styles.mapsButton}`}
          onClick={handleMaps}
          aria-label="Open in Maps"
          whileHover={{ scale: 1.15 }}
          whileTap={{ scale: 0.9 }}
        >
          <Navigation size={20} />
        </motion.button>
        </div>
      </div>
    </motion.li>
  )
}
