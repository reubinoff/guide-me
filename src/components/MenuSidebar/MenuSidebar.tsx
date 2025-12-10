import { useEffect } from 'react'
import { motion, AnimatePresence } from 'framer-motion'
import { LogOut, Globe } from 'lucide-react'
import { useTranslation } from 'react-i18next'
import type { RecentPlace } from '../../api'
import type { User } from '../../types'
import type { SupportedLanguage } from '../../i18n'
import { isRtlLanguage } from '../../i18n'
import { RecentPlaces } from '../RecentPlaces'
import styles from './MenuSidebar.module.css'

interface MenuSidebarProps {
  isOpen: boolean
  onClose: () => void
  user: User | null
  currentLanguage: SupportedLanguage
  supportedLanguages: readonly SupportedLanguage[]
  onLanguageChange: (lang: SupportedLanguage) => void
  onLogout: () => void
  onRecentPlaceClick?: (place: RecentPlace) => void
}

const languageNames: Record<SupportedLanguage, string> = {
  en: 'English',
  he: 'עברית',
}

export function MenuSidebar({
  isOpen,
  onClose,
  user,
  currentLanguage,
  supportedLanguages,
  onLanguageChange,
  onLogout,
  onRecentPlaceClick,
}: MenuSidebarProps) {
  const { t } = useTranslation()
  const isRtl = isRtlLanguage(currentLanguage)

  // Animation direction based on language direction
  const slideFrom = isRtl ? '100%' : '-100%'

  // Close menu on Escape key
  useEffect(() => {
    const handleEscape = (e: KeyboardEvent) => {
      if (e.key === 'Escape' && isOpen) {
        onClose()
      }
    }

    window.addEventListener('keydown', handleEscape)
    return () => window.removeEventListener('keydown', handleEscape)
  }, [isOpen, onClose])

  // Prevent body scroll when menu is open
  useEffect(() => {
    if (isOpen) {
      document.body.style.overflow = 'hidden'
    } else {
      document.body.style.overflow = ''
    }

    return () => {
      document.body.style.overflow = ''
    }
  }, [isOpen])

  return (
    <AnimatePresence>
      {isOpen && (
        <>
          {/* Backdrop overlay */}
          <motion.div
            className={styles.overlay}
            initial={{ opacity: 0 }}
            animate={{ opacity: 1 }}
            exit={{ opacity: 0 }}
            transition={{ duration: 0.2 }}
            onClick={onClose}
            aria-hidden="true"
          />

          {/* Sidebar */}
          <motion.aside
            className={styles.sidebar}
            initial={{ x: slideFrom }}
            animate={{ x: 0 }}
            exit={{ x: slideFrom }}
            transition={{ type: 'spring', damping: 30, stiffness: 300 }}
            aria-label={t('menu.title')}
            role="dialog"
            aria-modal="true"
          >
            {/* User Profile Section */}
            {user && (
              <div className={styles.profileSection}>
                {user.picture && (
                  <img
                    src={user.picture}
                    alt={user.name}
                    className={styles.avatar}
                  />
                )}
                <div className={styles.userInfo}>
                  <h2 className={styles.userName}>{user.name}</h2>
                  <p className={styles.userEmail}>{user.email}</p>
                </div>
              </div>
            )}

            {/* Divider */}
            <div className={styles.divider} />

            {/* Menu Items */}
            <div className={styles.menuItems}>
              {/* Language Selector */}
              <div className={styles.menuItem}>
                <label htmlFor="language-select" className={styles.menuLabel}>
                  <Globe size={20} className={styles.menuIcon} />
                  <span>{t('menu.language')}</span>
                </label>
                <select
                  id="language-select"
                  className={styles.languageSelect}
                  value={currentLanguage}
                  onChange={(e) => onLanguageChange(e.target.value as SupportedLanguage)}
                  aria-label={t('menu.selectLanguage')}
                >
                  {supportedLanguages.map((lang) => (
                    <option key={lang} value={lang}>
                      {languageNames[lang]}
                    </option>
                  ))}
                </select>
              </div>

              {/* Divider */}
              <div className={styles.divider} />

              {/* Recent Places */}
              <RecentPlaces onPlaceClick={onRecentPlaceClick} />

              {/* Divider */}
              <div className={styles.divider} />

              {/* Future Settings Section - Placeholder */}
              <div className={styles.placeholderSection}>
                <p className={styles.placeholderText}>{t('menu.moreSettingsSoon')}</p>
              </div>
            </div>

            {/* Logout Button */}
            <div className={styles.footer}>
              <button
                type="button"
                onClick={onLogout}
                className={styles.logoutButton}
                aria-label={t('menu.logout')}
              >
                <LogOut size={20} />
                <span>{t('menu.logout')}</span>
              </button>
            </div>
          </motion.aside>
        </>
      )}
    </AnimatePresence>
  )
}
