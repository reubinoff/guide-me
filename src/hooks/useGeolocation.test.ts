import { describe, it, expect, vi, afterEach } from 'vitest'
import { renderHook, act, waitFor } from '@testing-library/react'
import { useGeolocation } from './useGeolocation'

describe('useGeolocation', () => {
  // Default fallback location used in dev mode
  const defaultDevLocation = {
    latitude: 31.775231,
    longitude: 35.231013,
  }

  afterEach(() => {
    vi.restoreAllMocks()
  })

  it('requests location on mount in dev mode and sets isReady', async () => {
    const { result } = renderHook(() => useGeolocation())

    // Wait for the initial location request to complete
    await waitFor(() => {
      expect(result.current.isReady).toBe(true)
    })

    expect(result.current.coordinates).toEqual(defaultDevLocation)
    expect(result.current.error).toBeNull()
  })

  it('returns cached position immediately when available', async () => {
    const { result } = renderHook(() => useGeolocation())

    // Wait for initial request
    await waitFor(() => {
      expect(result.current.isReady).toBe(true)
    })

    // Now call getCurrentPosition - should return immediately
    let coordinates
    await act(async () => {
      coordinates = await result.current.getCurrentPosition()
    })

    expect(coordinates).toEqual(defaultDevLocation)
  })

  it('does not call navigator.geolocation in dev mode', async () => {
    const mockGetCurrentPosition = vi.fn()
    const mockGeolocation = {
      getCurrentPosition: mockGetCurrentPosition,
    }
    vi.stubGlobal('navigator', { geolocation: mockGeolocation })

    const { result } = renderHook(() => useGeolocation())

    await waitFor(() => {
      expect(result.current.isReady).toBe(true)
    })

    // In dev mode, should NOT call the real geolocation API
    expect(mockGetCurrentPosition).not.toHaveBeenCalled()
  })

  it('provides refreshPosition to force new request', async () => {
    const { result } = renderHook(() => useGeolocation())

    await waitFor(() => {
      expect(result.current.isReady).toBe(true)
    })

    // refreshPosition should be available
    expect(typeof result.current.refreshPosition).toBe('function')

    let coordinates
    await act(async () => {
      coordinates = await result.current.refreshPosition()
    })

    expect(coordinates).toEqual(defaultDevLocation)
  })
})
