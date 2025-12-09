import { useEffect } from 'react'
import { useTranslation } from 'react-i18next'
import { Clock, MapPin } from 'lucide-react'
import { useRecentPlaces } from '../../hooks'
import { Skeleton } from '../Skeleton'
import { EmptyState } from '../EmptyState'
import styles from './RecentPlaces.module.css'

export function RecentPlaces() {
  const { t } = useTranslation()
  const { places, isLoading, error, fetchPlaces } = useRecentPlaces()

  useEffect(() => {
    fetchPlaces(10) // Fetch last 10 recent places
  }, [fetchPlaces])

  if (isLoading) {
    return (
      <div className={styles.container}>
        <div className={styles.header}>
          <Clock size={18} className={styles.headerIcon} />
          <h3 className={styles.title}>{t('menu.recentPlaces')}</h3>
        </div>
        <div className={styles.list}>
          {[...Array(3)].map((_, i) => (
            <div key={i} className={styles.skeletonItem}>
              <Skeleton width="100%" height="40px" />
            </div>
          ))}
        </div>
      </div>
    )
  }

  if (error) {
    return (
      <div className={styles.container}>
        <div className={styles.header}>
          <Clock size={18} className={styles.headerIcon} />
          <h3 className={styles.title}>{t('menu.recentPlaces')}</h3>
        </div>
        <EmptyState title={t('menu.recentPlacesError')} />
      </div>
    )
  }

  if (places.length === 0) {
    return (
      <div className={styles.container}>
        <div className={styles.header}>
          <Clock size={18} className={styles.headerIcon} />
          <h3 className={styles.title}>{t('menu.recentPlaces')}</h3>
        </div>
        <EmptyState title={t('menu.noRecentPlaces')} />
      </div>
    )
  }

  return (
    <div className={styles.container}>
      <div className={styles.header}>
        <Clock size={18} className={styles.headerIcon} />
        <h3 className={styles.title}>{t('menu.recentPlaces')}</h3>
      </div>
      <ul className={styles.list}>
        {places.map((place) => (
          <li key={place.place_id} className={styles.item}>
            <MapPin size={16} className={styles.itemIcon} />
            <span className={styles.placeName}>{place.place_name}</span>
          </li>
        ))}
      </ul>
    </div>
  )
}

