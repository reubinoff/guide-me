import { useCallback, useEffect } from 'react'
import { useTranslation } from 'react-i18next'
import { isRtlLanguage, SUPPORTED_LANGUAGES, type SupportedLanguage } from '../i18n'
import { updateUserLanguage } from '../api'
import { useAuth } from './useAuth'

export function useLanguage() {
  const { i18n } = useTranslation()
  const { token, user, updateUser } = useAuth()

  const currentLanguage = i18n.language as SupportedLanguage
  const isRtl = isRtlLanguage(currentLanguage)

  // Initialize language from user preference when user is loaded
  useEffect(() => {
    if (user?.preferred_language && user.preferred_language !== i18n.language) {
      i18n.changeLanguage(user.preferred_language)
    }
  }, [user?.preferred_language, i18n])

  // Update document direction and lang attribute when language changes
  useEffect(() => {
    const lang = i18n.language
    document.documentElement.lang = lang
    document.documentElement.dir = isRtlLanguage(lang) ? 'rtl' : 'ltr'
  }, [i18n.language])

  // Change language function - now updates backend
  const changeLanguage = useCallback(async (lang: SupportedLanguage) => {
    // Update UI immediately
    i18n.changeLanguage(lang)

    // Update backend if user is authenticated
    if (token && user) {
      try {
        const updatedUser = await updateUserLanguage(token, lang)
        // Update the user state with the server response
        updateUser(updatedUser)
        window.dispatchEvent(new CustomEvent('guide-me:language-changed', { detail: lang }))
      } catch (error) {
        console.error('Failed to update language preference on backend:', error)
        // UI language is already changed, so we don't revert
        window.dispatchEvent(new CustomEvent('guide-me:language-save-failed', { detail: lang }))
      }
    }
  }, [i18n, token, user, updateUser])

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





