import { useEffect } from 'react'
import { useTranslation } from 'react-i18next'
import { HomePage } from './pages'
import { useLanguage } from './hooks'

const TEST_BANNER_HEIGHT = 24

// Test mode banner styles
const testModeBannerStyle: React.CSSProperties = {
  position: 'fixed',
  top: 0,
  left: 0,
  right: 0,
  height: TEST_BANNER_HEIGHT,
  backgroundColor: '#ff9800',
  color: '#000',
  textAlign: 'center',
  padding: '4px 8px',
  fontSize: '11px',
  fontWeight: 600,
  zIndex: 9999,
  letterSpacing: '0.5px',
  textTransform: 'uppercase',
  display: 'flex',
  alignItems: 'center',
  justifyContent: 'center',
}

// Content wrapper style to push content below banner
const contentWrapperStyle: React.CSSProperties = {
  paddingTop: TEST_BANNER_HEIGHT,
  height: '100%',
  width: '100%',
}

function App() {
  const { t } = useTranslation()
  const { isRtl } = useLanguage()
  const isDevMode = import.meta.env.DEV

  // Update document direction on mount and when language changes
  useEffect(() => {
    document.documentElement.dir = isRtl ? 'rtl' : 'ltr'
  }, [isRtl])

  if (isDevMode) {
    return (
      <>
        <div style={testModeBannerStyle}>
          {t('home.testMode')}
        </div>
        <div style={contentWrapperStyle}>
          <HomePage />
        </div>
      </>
    )
  }

  return <HomePage />
}

export default App
