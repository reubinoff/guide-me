import type { Place } from '../../types'
import styles from './PlaceCard.module.css'
import wikipediaIcon from '../../assets/wiki.svg'
import genaiIcon from '../../assets/genai.svg'

interface PlaceCardProps {
  place: Place
  isOpen: boolean
  onToggle: (placeId: string) => void
  onGenAI?: (place: Place) => void
  onWiki?: (place: Place) => void
  onMaps?: (place: Place) => void
}

export function PlaceCard({ place, isOpen, onToggle, onGenAI, onWiki, onMaps }: PlaceCardProps) {
  const handleCardClick = () => {
    onToggle(place.place_id)
  }

  const handleGenAI = (e: React.MouseEvent) => {
    e.stopPropagation()
    onGenAI?.(place)
    onToggle(place.place_id) // Close the menu
  }

  const handleWiki = (e: React.MouseEvent) => {
    e.stopPropagation()
    onWiki?.(place)
    onToggle(place.place_id) // Close the menu
  }

  const handleMaps = (e: React.MouseEvent) => {
    e.stopPropagation()
    onMaps?.(place)
    onToggle(place.place_id) // Close the menu
  }

  return (
    <li className={styles.placeCard}>
      <div className={styles.placeItem} onClick={handleCardClick}>
        <img
          src={place.thumbnail_url}
          alt={place.name}
          className={styles.placeThumbnail}
        />
        <div className={styles.placeInfo}>
          <span className={styles.placeName}>{place.name}</span>
          <span className={styles.placeDistance}>
            {Math.round(place.distance_meters)}m
          </span>
        </div>
        <div className={styles.expandIcon}>
          {isOpen ? '▼' : '▶'}
        </div>
      </div>

      {isOpen && (
        <div className={styles.submenu}>
          <button
            className={`${styles.iconButton} ${styles.genaiButton}`}
            onClick={handleGenAI}
            aria-label="Ask AI about this place"
          >
            <img 
              src={genaiIcon} 
              alt="AI" 
              className={styles.genaiIcon}
            />
          </button>
          <button
            className={`${styles.iconButton} ${styles.wikiButton}`}
            onClick={handleWiki}
            aria-label="View on Wikipedia"
          >
            <img 
              src={wikipediaIcon} 
              alt="Wikipedia" 
              className={styles.wikiIcon}
            />
          </button>
          <button
            className={`${styles.iconButton} ${styles.mapsButton}`}
            onClick={handleMaps}
            aria-label="Open in Maps"
          >
            <svg className={styles.icon} viewBox="0 0 24 24" fill="none" xmlns="http://www.w3.org/2000/svg">
              <path d="M12 2C8.13 2 5 5.13 5 9C5 14.25 12 22 12 22C12 22 19 14.25 19 9C19 5.13 15.87 2 12 2ZM12 11.5C10.62 11.5 9.5 10.38 9.5 9C9.5 7.62 10.62 6.5 12 6.5C13.38 6.5 14.5 7.62 14.5 9C14.5 10.38 13.38 11.5 12 11.5Z" fill="currentColor"/>
            </svg>
          </button>
        </div>
      )}
    </li>
  )
}

