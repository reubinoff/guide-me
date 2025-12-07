import { useCallback, useEffect } from 'react'
import { useTranslation } from 'react-i18next'
import { isRtlLanguage, SUPPORTED_LANGUAGES, type SupportedLanguage } from '../i18n'

export function useLanguage() {
  const { i18n } = useTranslation()

  const currentLanguage = i18n.language as SupportedLanguage
  const isRtl = isRtlLanguage(currentLanguage)

  // Update document direction and lang attribute when language changes
  useEffect(() => {
    const lang = i18n.language
    document.documentElement.lang = lang
    document.documentElement.dir = isRtlLanguage(lang) ? 'rtl' : 'ltr'
  }, [i18n.language])

  // Change language function
  const changeLanguage = useCallback((lang: SupportedLanguage) => {
    i18n.changeLanguage(lang)
  }, [i18n])

  // Toggle between English and Hebrew
  const toggleLanguage = useCallback(() => {
    const newLang = currentLanguage === 'en' ? 'he' : 'en'
    changeLanguage(newLang)
  }, [currentLanguage, changeLanguage])

  return {
    currentLanguage,
    isRtl,
    changeLanguage,
    toggleLanguage,
    supportedLanguages: SUPPORTED_LANGUAGES,
  }
}





