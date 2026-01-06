import { motion, AnimatePresence } from 'framer-motion'
import type { Place, PlaceDetails } from '../../types'
import { PlaceTile } from '../PlaceTile'
import { PlaceCard } from '../PlaceCard'
import styles from './PlacesGrid.module.css'

interface PlacesGridProps {
  places: Place[]
  radiusMeters: number
  selectedPlace: Place | null
  placeDetails: PlaceDetails | null
  onSelectPlace: (place: Place) => void
  onBack: () => void
  onWiki?: (place: Place) => void
  onMaps?: (place: Place) => void
}

export function PlacesGrid({
  places,
  radiusMeters,
  selectedPlace,
  placeDetails,
  onSelectPlace,
  onBack,
  onWiki,
  onMaps,
}: PlacesGridProps) {
  return (
    <div className={styles.container}>
      <AnimatePresence mode="wait">
        {selectedPlace ? (
          <motion.div
            key="detail"
            className={styles.detailView}
            initial={{ opacity: 0, x: 20 }}
            animate={{ opacity: 1, x: 0 }}
            exit={{ opacity: 0, x: -20 }}
            transition={{ duration: 0.25, ease: 'easeOut' }}
          >
            {/* Place detail card - back button is now inside the card */}
            <PlaceCard
              place={selectedPlace}
              index={0}
              radiusMeters={radiusMeters}
              isExpanded={true}
              placeDetails={placeDetails}
              onWiki={onWiki}
              onMaps={onMaps}
              onCollapse={onBack}
            />
          </motion.div>
        ) : (
          <motion.div
            key="grid"
            className={styles.grid}
            initial={{ opacity: 0 }}
            animate={{ opacity: 1 }}
            exit={{ opacity: 0 }}
            transition={{ duration: 0.2 }}
          >
            {places.map((place, index) => (
              <PlaceTile
                key={place.id}
                place={place}
                index={index}
                radiusMeters={radiusMeters}
                onSelect={onSelectPlace}
              />
            ))}
          </motion.div>
        )}
      </AnimatePresence>
    </div>
  )
}

