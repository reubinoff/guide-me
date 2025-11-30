import { describe, it, expect, vi, beforeEach, afterEach } from 'vitest'
import { renderHook, act } from '@testing-library/react'
import { useGeolocation } from './useGeolocation'

describe('useGeolocation', () => {
  const mockPosition: GeolocationPosition = {
    coords: {
      latitude: 31.775231,
      longitude: 35.231013,
      accuracy: 10,
      altitude: null,
      altitudeAccuracy: null,
      heading: null,
      speed: null,
    },
    timestamp: Date.now(),
  }

  beforeEach(() => {
    vi.clearAllMocks()
  })

  afterEach(() => {
    vi.restoreAllMocks()
  })

  it('initially has no coordinates and is not loading', () => {
    const mockGeolocation = {
      getCurrentPosition: vi.fn(),
    }
    vi.stubGlobal('navigator', { geolocation: mockGeolocation })

    const { result } = renderHook(() => useGeolocation())

    expect(result.current.coordinates).toBeNull()
    expect(result.current.isLoading).toBe(false)
    expect(result.current.error).toBeNull()
  })

  it('returns coordinates on successful geolocation', async () => {
    const mockGeolocation = {
      getCurrentPosition: vi.fn((success) => {
        success(mockPosition)
      }),
    }
    vi.stubGlobal('navigator', { geolocation: mockGeolocation })

    const { result } = renderHook(() => useGeolocation())

    let coordinates
    await act(async () => {
      coordinates = await result.current.getCurrentPosition()
    })

    expect(coordinates).toEqual({
      latitude: 31.775231,
      longitude: 35.231013,
    })
    expect(result.current.coordinates).toEqual({
      latitude: 31.775231,
      longitude: 35.231013,
    })
    expect(result.current.isLoading).toBe(false)
    expect(result.current.error).toBeNull()
  })

  it('handles permission denied error', async () => {
    const mockGeolocation = {
      getCurrentPosition: vi.fn((_, error) => {
        error({ code: 1, message: 'Permission denied' })
      }),
    }
    vi.stubGlobal('navigator', { geolocation: mockGeolocation })

    const { result } = renderHook(() => useGeolocation())

    await act(async () => {
      try {
        await result.current.getCurrentPosition()
      } catch {
        // Expected to throw
      }
    })

    expect(result.current.error).not.toBeNull()
    expect(result.current.error?.code).toBe(1)
    expect(result.current.error?.message).toContain('permission denied')
  })

  it('handles browser without geolocation support', async () => {
    vi.stubGlobal('navigator', { geolocation: undefined })

    const { result } = renderHook(() => useGeolocation())

    await act(async () => {
      try {
        await result.current.getCurrentPosition()
      } catch {
        // Expected to throw
      }
    })

    expect(result.current.error).not.toBeNull()
    expect(result.current.error?.message).toContain('not supported')
  })
})

