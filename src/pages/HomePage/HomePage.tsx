import { useCallback, useState } from 'react'
import { Alert, BackButton, GuideButton, MapBackground, PlaceCard, RadiusSlider } from '../../components'
import { usePlaces } from '../../hooks'
import type { Place } from '../../types'
import styles from './HomePage.module.css'

const DEFAULT_RADIUS = 50

export function HomePage() {
  const { data, isLoading, error, fetchData, reset } = usePlaces()
  // Key to force GuideButton re-mount and replay animation
  const [buttonKey, setButtonKey] = useState(0)
  const [radius, setRadius] = useState(DEFAULT_RADIUS)
  // Track which place has its menu open (by place_id)
  const [openMenuPlaceId, setOpenMenuPlaceId] = useState<string | null>(null)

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

  const handleToggleMenu = useCallback((placeId: string) => {
    setOpenMenuPlaceId((prev) => (prev === placeId ? null : placeId))
  }, [])

  // Show places result
  if (data) {
    return (
      <div className={styles.container}>
        <MapBackground blur={3} brightness={0.7} />
        <div className={styles.overlay}>
          <div className={styles.header}>
            <BackButton onClick={handleBack} />
          </div>
          <div className={styles.resultCard}>
            <h2 className={styles.resultTitle}>
              Found {data.total_found} places
            </h2>
            <p className={styles.resultAddress}>{data.query_address}</p>
            <ul className={styles.placesList}>
              {data.places.map((place) => (
                <PlaceCard
                  key={place.place_id}
                  place={place}
                  isOpen={openMenuPlaceId === place.place_id}
                  onToggle={handleToggleMenu}
                  onGenAI={handleGenAI}
                  onWiki={handleWiki}
                  onMaps={handleMaps}
                />
              ))}
            </ul>
          </div>
        </div>
      </div>
    )
  }

  return (
    <div className={styles.container}>
      <MapBackground />

      <div className={styles.overlay}>
        <GuideButton
          key={buttonKey}
          onClick={handleGuideMe}
          isLoading={isLoading}
        />
      </div>

      {!isLoading && (
        <div className={styles.sliderContainer}>
          <RadiusSlider
            value={radius}
            onChange={setRadius}
          />
        </div>
      )}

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
