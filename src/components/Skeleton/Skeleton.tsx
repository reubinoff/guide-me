import styles from './Skeleton.module.css'

interface SkeletonProps {
  variant?: 'text' | 'circular' | 'rectangular'
  width?: string | number
  height?: string | number
  className?: string
}

export function Skeleton({ 
  variant = 'text', 
  width, 
  height, 
  className = '' 
}: SkeletonProps) {
  return (
    <div 
      className={`${styles.skeleton} ${styles[variant]} ${className}`}
      style={{ width, height }}
    />
  )
}

// PlaceCardSkeleton - mimics the PlaceCard layout
export function PlaceCardSkeleton() {
  return (
    <div className={styles.cardSkeleton}>
      {/* Noise overlay */}
      <div className={styles.noiseOverlay} aria-hidden="true" />
      
      <div className={styles.mainContent}>
        <Skeleton variant="rectangular" width={80} height={80} />
        <div className={styles.infoContent}>
          <Skeleton variant="text" width="80%" height={20} />
          <div className={styles.badges}>
            <Skeleton variant="rectangular" width={60} height={24} />
            <Skeleton variant="rectangular" width={45} height={24} />
          </div>
        </div>
      </div>
      
      <div className={styles.actionsContent}>
        <Skeleton variant="rectangular" width="30%" height={48} />
        <Skeleton variant="rectangular" width="30%" height={48} />
        <Skeleton variant="rectangular" width="30%" height={48} />
      </div>
    </div>
  )
}

