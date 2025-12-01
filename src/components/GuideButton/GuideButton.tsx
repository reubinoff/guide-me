import styles from './GuideButton.module.css'

interface GuideButtonProps {
  onClick?: () => void
  label?: string
  isLoading?: boolean
  disabled?: boolean
}

export function GuideButton({
  onClick,
  label = 'Guide-me',
  isLoading = false,
  disabled = false,
}: GuideButtonProps) {
  return (
    <button
      className={`${styles.button} ${isLoading ? styles.loading : ''}`}
      onClick={onClick}
      type="button"
      disabled={disabled || isLoading}
    >
      {isLoading ? (
        <>
          <span className={styles.waveRipple} aria-hidden="true">
            <span className={styles.wave} />
            <span className={styles.wave} />
            <span className={styles.wave} />
            <span className={styles.wave} />
          </span>
          <span className={styles.orbitRing} aria-label="Loading" />
        </>
      ) : (
        <>
          <span className={styles.text}>{label}</span>
          <span className={styles.glow} aria-hidden="true" />
        </>
      )}
    </button>
  )
}
