import { motion, AnimatePresence } from 'framer-motion'
import { useTranslation } from 'react-i18next'
import { ArrowLeft } from 'lucide-react'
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
  const { t } = useTranslation()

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
            {/* Sticky back button wrapper - Instagram style */}
            <div className={styles.backButtonWrapper}>
              <motion.button
                className={styles.backButton}
                onClick={onBack}
                initial={{ opacity: 0, x: -10 }}
                animate={{ opacity: 1, x: 0 }}
                transition={{ delay: 0.1 }}
                whileHover={{ scale: 1.05 }}
                whileTap={{ scale: 0.95 }}
                aria-label={t('common.back')}
              >
                <ArrowLeft size={20} />
                <span>{t('common.back')}</span>
              </motion.button>
            </div>

            {/* Place detail card */}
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

