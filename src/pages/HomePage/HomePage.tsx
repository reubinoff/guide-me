import { useCallback, useState } from 'react'
import { Alert, BackButton, GuideButton, MapBackground, RadiusSlider } from '../../components'
import { usePlaces } from '../../hooks'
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

  // Show places result
  if (data) {
    return (
      <div className={styles.container}>
        <MapBackground />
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
                <li key={place.place_id} className={styles.placeItem}>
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
                </li>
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
