import { useCallback, useState } from 'react'
import { BackButton, GuideButton, MapBackground } from '../../components'
import { usePlaces } from '../../hooks'
import styles from './HomePage.module.css'

export function HomePage() {
  const { data, isLoading, error, fetchData, reset } = usePlaces()
  // Key to force GuideButton re-mount and replay animation
  const [buttonKey, setButtonKey] = useState(0)

  const handleGuideMe = useCallback(() => {
    fetchData()
  }, [fetchData])

  const handleBack = useCallback(() => {
    reset()
    // Increment key to force re-mount and replay entrance animation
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
                  <span className={styles.placeName}>{place.name}</span>
                  <span className={styles.placeDistance}>
                    {Math.round(place.distance_meters)}m
                  </span>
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
        {error && (
          <p className={styles.error}>Something went wrong. Please try again.</p>
        )}
        <GuideButton
          key={buttonKey}
          onClick={handleGuideMe}
          isLoading={isLoading}
        />
      </div>
    </div>
  )
}
