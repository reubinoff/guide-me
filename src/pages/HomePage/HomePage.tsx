import { useCallback, useState } from 'react'
import { motion, AnimatePresence } from 'framer-motion'
import { Alert, BackButton, BottomSheet, GuideButton, MapBackground, PlaceCard, RadiusSlider } from '../../components'
import { usePlaces } from '../../hooks'
import type { Place } from '../../types'
import styles from './HomePage.module.css'

const DEFAULT_RADIUS = 50

export function HomePage() {
  const { data, isLoading, error, fetchData, reset } = usePlaces()
  // Key to force GuideButton re-mount and replay animation
  const [buttonKey, setButtonKey] = useState(0)
  const [radius, setRadius] = useState(DEFAULT_RADIUS)

  const handleGuideMe = useCallback(() => {
    fetchData(radius)
  }, [fetchData, radius])

  const handleBack = useCallback(() => {
    reset()
    // Increment key to force re-mount and replay entrance animation
    setButtonKey((prev) => prev + 1)
  }, [reset])

  const handleAlertClose = useCallback(() => {
    reset()
    // Increment key to replay button animation after alert
    setButtonKey((prev) => prev + 1)
  }, [reset])

  const handleGenAI = useCallback((place: Place) => {
    console.log('GenAI clicked for:', place.name)
    // TODO: Implement GenAI functionality
    // This could open a modal or navigate to an AI chat about the place
  }, [])

  const handleWiki = useCallback((place: Place) => {
    console.log('Wiki clicked for:', place.name)
    // Open Wikipedia search in a new tab
    const searchQuery = encodeURIComponent(place.name)
    window.open(`https://en.wikipedia.org/wiki/Special:Search?search=${searchQuery}`, '_blank')
  }, [])

  const handleMaps = useCallback((place: Place) => {
    console.log('Maps clicked for:', place.name)
    // Open in Google Maps
    const { latitude, longitude } = place.coordinates
    window.open(
      `https://www.google.com/maps/search/?api=1&query=${latitude},${longitude}&query_place_id=${place.place_id}`,
      '_blank'
    )
  }, [])

  return (
    <div className={styles.container}>
      <MapBackground blur={data ? 3 : 0} brightness={data ? 0.7 : 0.4} />

      <AnimatePresence mode="wait">
        {data ? (
          <motion.div
            key="header"
            className={styles.header}
            initial={{ opacity: 0, y: -20 }}
            animate={{ opacity: 1, y: 0 }}
            exit={{ opacity: 0, y: -20 }}
          >
            <BackButton onClick={handleBack} />
          </motion.div>
        ) : (
          <motion.div
            key="main-ui"
            className={styles.overlay}
            initial={{ opacity: 0 }}
            animate={{ opacity: 1 }}
            exit={{ opacity: 0 }}
          >
            <GuideButton
              key={buttonKey}
              onClick={handleGuideMe}
              isLoading={isLoading}
            />
          </motion.div>
        )}
      </AnimatePresence>

      {!isLoading && !data && (
        <motion.div
          className={styles.sliderContainer}
          initial={{ opacity: 0, y: 20 }}
          animate={{ opacity: 1, y: 0 }}
          transition={{ delay: 0.3 }}
        >
          <RadiusSlider
            value={radius}
            onChange={setRadius}
          />
        </motion.div>
      )}

      {/* Bottom Sheet for results */}
      <BottomSheet
        isOpen={!!data}
        onClose={handleBack}
        title={data ? `Found ${data.total_found} places` : undefined}
        subtitle={data?.query_address}
      >
        {data && (
          <ul className={styles.placesList}>
            {data.places.map((place, index) => (
              <PlaceCard
                key={place.place_id}
                place={place}
                index={index}
                onGenAI={handleGenAI}
                onWiki={handleWiki}
                onMaps={handleMaps}
              />
            ))}
          </ul>
        )}
      </BottomSheet>

      {error && (
        <Alert
          title="Location Required"
          message={error}
          buttonText="Got it"
          onClose={handleAlertClose}
        />
      )}
    </div>
  )
}
