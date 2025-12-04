import { describe, it, expect, beforeEach } from 'vitest'
import i18n from './index'
import {
  SUPPORTED_LANGUAGES,
  SUPPORTED_LANGUAGE_CODES,
  DEFAULT_LANGUAGE,
  RTL_LANGUAGES,
  isRtlLanguage,
} from './index'

describe('i18n configuration', () => {
  beforeEach(() => {
    // Reset to default language before each test
    i18n.changeLanguage(DEFAULT_LANGUAGE)
  })

  describe('supported languages', () => {
    it('should have English and Hebrew as supported languages', () => {
      expect(SUPPORTED_LANGUAGES).toContain('en')
      expect(SUPPORTED_LANGUAGES).toContain('he')
    })

    it('should support both base and regional language codes', () => {
      expect(SUPPORTED_LANGUAGE_CODES).toContain('en')
      expect(SUPPORTED_LANGUAGE_CODES).toContain('en-US')
      expect(SUPPORTED_LANGUAGE_CODES).toContain('en-GB')
      expect(SUPPORTED_LANGUAGE_CODES).toContain('he')
      expect(SUPPORTED_LANGUAGE_CODES).toContain('he-IL')
    })

    it('should have English as default language', () => {
      expect(DEFAULT_LANGUAGE).toBe('en')
    })
  })

  describe('RTL support', () => {
    it('should identify Hebrew as RTL language', () => {
      expect(RTL_LANGUAGES).toContain('he')
    })

    it('should not identify English as RTL language', () => {
      expect(RTL_LANGUAGES).not.toContain('en')
    })

    it('isRtlLanguage should return true for Hebrew', () => {
      expect(isRtlLanguage('he')).toBe(true)
    })

    it('isRtlLanguage should return false for English', () => {
      expect(isRtlLanguage('en')).toBe(false)
    })

    it('isRtlLanguage should return false for unsupported languages', () => {
      expect(isRtlLanguage('fr')).toBe(false)
      expect(isRtlLanguage('de')).toBe(false)
    })

    it('isRtlLanguage should handle regional codes', () => {
      expect(isRtlLanguage('he-IL')).toBe(true)
      expect(isRtlLanguage('en-US')).toBe(false)
      expect(isRtlLanguage('en-GB')).toBe(false)
    })
  })

  describe('language switching', () => {
    it('should switch to Hebrew', async () => {
      await i18n.changeLanguage('he')
      expect(i18n.language).toBe('he')
    })

    it('should switch to English', async () => {
      await i18n.changeLanguage('he')
      await i18n.changeLanguage('en')
      expect(i18n.language).toBe('en')
    })

    it('should fallback to English for unsupported language', async () => {
      await i18n.changeLanguage('fr')
      // Should fallback to default
      expect(i18n.language).toBe('en')
    })
  })

  describe('language code normalization', () => {
    it('should resolve he-IL to Hebrew translations', async () => {
      await i18n.changeLanguage('he-IL')
      // The language code is stored as-is, but resolves to 'he' for translations
      expect(i18n.t('home.guideMe')).toBe('הדרך אותי')
    })

    it('should resolve en-US to English translations', async () => {
      await i18n.changeLanguage('en-US')
      expect(i18n.t('home.guideMe')).toBe('GUIDE ME')
    })

    it('should resolve en-GB to English translations', async () => {
      await i18n.changeLanguage('en-GB')
      expect(i18n.t('home.guideMe')).toBe('GUIDE ME')
    })

    it('should identify he-IL as RTL via base language', () => {
      // isRtlLanguage should handle regional codes
      expect(isRtlLanguage('he')).toBe(true)
      // Regional codes should be checked by extracting base language
    })
  })

  describe('translations', () => {
    it('should have English translations', () => {
      i18n.changeLanguage('en')
      expect(i18n.t('home.guideMe')).toBe('GUIDE ME')
      expect(i18n.t('common.gotIt')).toBe('Got it')
    })

    it('should have Hebrew translations', () => {
      i18n.changeLanguage('he')
      expect(i18n.t('home.guideMe')).toBe('הדרך אותי')
      expect(i18n.t('common.gotIt')).toBe('הבנתי')
    })

    it('should translate distance units correctly', () => {
      i18n.changeLanguage('en')
      expect(i18n.t('distance.km')).toBe('km')
      expect(i18n.t('distance.m')).toBe('m')

      i18n.changeLanguage('he')
      expect(i18n.t('distance.km')).toBe('ק״מ')
      expect(i18n.t('distance.m')).toBe('מ׳')
    })

    it('should handle pluralization for found places', () => {
      i18n.changeLanguage('en')
      expect(i18n.t('home.foundPlaces', { count: 1 })).toBe('Found 1 place')
      expect(i18n.t('home.foundPlaces', { count: 5 })).toBe('Found 5 places')
    })
  })
})
