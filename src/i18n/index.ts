import i18n from 'i18next'
import { initReactI18next } from 'react-i18next'
import LanguageDetector from 'i18next-browser-languagedetector'

import en from './locales/en.json'
import he from './locales/he.json'

// Supported languages (base codes)
export const SUPPORTED_LANGUAGES = ['en', 'he'] as const
export type SupportedLanguage = typeof SUPPORTED_LANGUAGES[number]

// Extended language codes with regions
export const SUPPORTED_LANGUAGE_CODES = ['en', 'en-US', 'en-GB', 'he', 'he-IL'] as const

// Default language
export const DEFAULT_LANGUAGE: SupportedLanguage = 'en'

// RTL languages
export const RTL_LANGUAGES: SupportedLanguage[] = ['he']

// Check if a language is RTL (handles regional codes like 'he-IL')
export const isRtlLanguage = (lang: string): boolean => {
  // Extract base language code (e.g., 'he-IL' -> 'he')
  const baseLang = lang.split('-')[0] as SupportedLanguage
  return RTL_LANGUAGES.includes(baseLang)
}

// Resources for all languages
const resources = {
  en: { translation: en },
  he: { translation: he },
}

i18n
  // Detect user language from browser
  .use(LanguageDetector)
  // Pass the i18n instance to react-i18next
  .use(initReactI18next)
  // Initialize i18next
  .init({
    resources,
    fallbackLng: DEFAULT_LANGUAGE,
    supportedLngs: SUPPORTED_LANGUAGES,

    // Strip region code from language (e.g., 'he-IL' -> 'he')
    // This allows both 'he' and 'he-IL' to resolve to 'he'
    load: 'languageOnly',

    // Allow non-explicit supported languages (e.g., 'he-IL' matches 'he')
    nonExplicitSupportedLngs: true,

    // Language detection options
    detection: {
      // Order of language detection
      order: ['localStorage', 'navigator', 'htmlTag'],
      // Cache user language selection
      caches: ['localStorage'],
      // localStorage key
      lookupLocalStorage: 'guide-me-language',
    },

    interpolation: {
      escapeValue: false, // React already escapes by default
    },

    // React options
    react: {
      useSuspense: false, // Disable suspense for SSR compatibility
    },
  })

export default i18n
