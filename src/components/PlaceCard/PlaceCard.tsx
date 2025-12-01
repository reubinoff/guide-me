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
