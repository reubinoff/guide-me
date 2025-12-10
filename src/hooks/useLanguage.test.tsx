import { describe, it, expect, beforeEach, afterEach, vi } from 'vitest'
import { renderHook, act } from '@testing-library/react'
import type { ReactNode } from 'react'
import { useLanguage } from './useLanguage'
import i18n from '../i18n'
import { AuthProvider } from '../contexts/AuthContext'

// Mock the API module
vi.mock('../api', async () => {
  const actual = await vi.importActual('../api')
  return {
    ...actual,
    updateUserLanguage: vi.fn().mockResolvedValue({
      email: 'test@example.com',
      name: 'Test User',
      google_id: 'test-google-id',
      preferred_language: 'en',
    }),
  }
})

// Wrapper component with AuthProvider
function wrapper({ children }: { children: ReactNode }) {
  return <AuthProvider>{children}</AuthProvider>
}

describe('useLanguage', () => {
  beforeEach(() => {
    // Reset to English before each test
    i18n.changeLanguage('en')
    // Reset document attributes
    document.documentElement.lang = ''
    document.documentElement.dir = 'ltr'
    // Clear localStorage
    localStorage.clear()
  })

  afterEach(() => {
    vi.restoreAllMocks()
  })

  it('should return current language', () => {
    const { result } = renderHook(() => useLanguage(), { wrapper })
    expect(result.current.currentLanguage).toBe('en')
  })

  it('should return isRtl as false for English', () => {
    const { result } = renderHook(() => useLanguage(), { wrapper })
    expect(result.current.isRtl).toBe(false)
  })

  it('should return isRtl as true for Hebrew', async () => {
    await act(async () => {
      await i18n.changeLanguage('he')
    })
    const { result } = renderHook(() => useLanguage(), { wrapper })
    expect(result.current.isRtl).toBe(true)
  })

  it('should provide changeLanguage function', () => {
    const { result } = renderHook(() => useLanguage(), { wrapper })
    expect(typeof result.current.changeLanguage).toBe('function')
  })

  it('should change language when changeLanguage is called', async () => {
    const { result } = renderHook(() => useLanguage(), { wrapper })

    await act(async () => {
      await result.current.changeLanguage('he')
    })

    expect(result.current.currentLanguage).toBe('he')
    expect(result.current.isRtl).toBe(true)
  })

  it('should provide toggleLanguage function', () => {
    const { result } = renderHook(() => useLanguage(), { wrapper })
    expect(typeof result.current.toggleLanguage).toBe('function')
  })

  it('should toggle from English to Hebrew', async () => {
    const { result } = renderHook(() => useLanguage(), { wrapper })
    expect(result.current.currentLanguage).toBe('en')

    await act(async () => {
      await result.current.toggleLanguage()
    })

    expect(result.current.currentLanguage).toBe('he')
  })

  it('should toggle from Hebrew to English', async () => {
    await act(async () => {
      await i18n.changeLanguage('he')
    })
    const { result } = renderHook(() => useLanguage(), { wrapper })
    expect(result.current.currentLanguage).toBe('he')

    await act(async () => {
      await result.current.toggleLanguage()
    })

    expect(result.current.currentLanguage).toBe('en')
  })

  it('should return supported languages', () => {
    const { result } = renderHook(() => useLanguage(), { wrapper })
    expect(result.current.supportedLanguages).toContain('en')
    expect(result.current.supportedLanguages).toContain('he')
  })

  it('should update document direction when language changes', async () => {
    const { result } = renderHook(() => useLanguage(), { wrapper })

    await act(async () => {
      await result.current.changeLanguage('he')
    })

    expect(document.documentElement.dir).toBe('rtl')

    await act(async () => {
      await result.current.changeLanguage('en')
    })

    expect(document.documentElement.dir).toBe('ltr')
  })

  it('should handle regional language codes for RTL detection', async () => {
    await act(async () => {
      await i18n.changeLanguage('he-IL')
    })
    const { result } = renderHook(() => useLanguage(), { wrapper })
    // he-IL should be detected as RTL
    expect(result.current.isRtl).toBe(true)
  })
})





