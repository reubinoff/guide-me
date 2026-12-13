import { describe, it, expect, vi, afterEach, beforeEach } from 'vitest'
import { renderHook, act, waitFor } from '@testing-library/react'
import { useGeolocation } from './useGeolocation'

describe('useGeolocation', () => {
  const mockLocation = {
    latitude: 31.775231,
    longitude: 35.231013,
  }

  let mockGetCurrentPosition: ReturnType<typeof vi.fn>

  beforeEach(() => {
    // Mock successful geolocation
    mockGetCurrentPosition = vi.fn((success) => {
      success({
        coords: {
          latitude: mockLocation.latitude,
          longitude: mockLocation.longitude,
          accuracy: 10,
        },
      })
    })

    vi.stubGlobal('navigator', {
      geolocation: {
        getCurrentPosition: mockGetCurrentPosition,
      },
    })
  })

  afterEach(() => {
    vi.restoreAllMocks()
  })

  it('requests location on mount and sets isReady', async () => {
    const { result } = renderHook(() => useGeolocation())

    // Wait for the initial location request to complete
    await waitFor(() => {
      expect(result.current.isReady).toBe(true)
    })

    expect(result.current.coordinates).toEqual(mockLocation)
    expect(result.current.error).toBeNull()
    expect(mockGetCurrentPosition).toHaveBeenCalled()
  })

  it('returns cached position immediately when available', async () => {
    const { result } = renderHook(() => useGeolocation())

    // Wait for initial request
    await waitFor(() => {
      expect(result.current.isReady).toBe(true)
    })

    // Reset the mock call count
    mockGetCurrentPosition.mockClear()

    // Now call getCurrentPosition - should return immediately without new API call
    let coordinates
    await act(async () => {
      coordinates = await result.current.getCurrentPosition()
    })

    expect(coordinates).toEqual(mockLocation)
    expect(mockGetCurrentPosition).not.toHaveBeenCalled()
  })

  it('calls navigator.geolocation API', async () => {
    const { result } = renderHook(() => useGeolocation())

    await waitFor(() => {
      expect(result.current.isReady).toBe(true)
    })

    // Should call the geolocation API
    expect(mockGetCurrentPosition).toHaveBeenCalled()
  })

  it('handles geolocation errors', async () => {
    // Mock error
    const errorGetCurrentPosition = vi.fn((_success, error) => {
      error({
        code: 1,
        message: 'User denied Geolocation',
      })
    })

    vi.stubGlobal('navigator', {
      geolocation: {
        getCurrentPosition: errorGetCurrentPosition,
      },
    })

    const { result } = renderHook(() => useGeolocation())

    // The initial request will fail silently
    await waitFor(() => {
      expect(result.current.isLoading).toBe(false)
    })

    expect(result.current.coordinates).toBeNull()
    expect(result.current.error).not.toBeNull()
    expect(result.current.error?.code).toBe(1)
  })

  it('provides refreshPosition to force new request', async () => {
    const { result } = renderHook(() => useGeolocation())

    await waitFor(() => {
      expect(result.current.isReady).toBe(true)
    })

    // refreshPosition should be available
    expect(typeof result.current.refreshPosition).toBe('function')

    // Reset mock to track new call
    mockGetCurrentPosition.mockClear()

    let coordinates
    await act(async () => {
      coordinates = await result.current.refreshPosition()
    })

    expect(coordinates).toEqual(mockLocation)
    // refreshPosition should make a new API call even if cached
    expect(mockGetCurrentPosition).toHaveBeenCalled()
  })
})
