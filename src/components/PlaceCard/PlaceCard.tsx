import { motion } from 'framer-motion'
import { Navigation } from 'lucide-react'
import type { Place } from '../../types'
import styles from './PlaceCard.module.css'
import WikiIcon from '../../assets/wiki.svg'
import GenAIIcon from '../../assets/genai.svg'

interface PlaceCardProps {
  place: Place
  index: number
  onGenAI?: (place: Place) => void
  onWiki?: (place: Place) => void
  onMaps?: (place: Place) => void
}

export function PlaceCard({ place, index, onGenAI, onWiki, onMaps }: PlaceCardProps) {
  // Format distance with appropriate unit
  const formatDistance = (meters: number) => {
    if (meters >= 1000) {
      return `${(meters / 1000).toFixed(1)}km`
    }
    return `${Math.round(meters)}m`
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
  
  return (
    <motion.li
      className={styles.card}
      initial={{ opacity: 0, x: -20 }}
      animate={{ opacity: 1, x: 0 }}
      transition={{
        type: 'spring',
        damping: 20,
        stiffness: 100,
        delay: index * 0.08,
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
          <span className={styles.distanceBadge}>{distance}</span>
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
