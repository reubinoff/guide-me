import { describe, it, expect, vi, beforeEach, afterEach } from 'vitest'
import { renderHook, waitFor, act } from '@testing-library/react'
import { useRecentPlaces } from './useRecentPlaces'
import type { RecentPlace } from '../api'

describe('useRecentPlaces', () => {
  const mockRecentPlaces: RecentPlace[] = [
    {
      place_id: 1,
      provider_id: 'google-place-1',
      provider: 'google',
      place_name: 'Place 1',
      address: 'Address 1',
      latitude: 48.8584,
      longitude: 2.2945,
    },
    {
      place_id: 2,
      provider_id: 'google-place-2',
      provider: 'google',
      place_name: 'Place 2',
      address: 'Address 2',
      latitude: 48.8606,
      longitude: 2.3376,
    },
    {
      place_id: 3,
      provider_id: 'google-place-3',
      provider: 'google',
      place_name: 'Place 3',
      address: 'Address 3',
      latitude: 48.8738,
      longitude: 2.2950,
    },
  ]

  beforeEach(() => {
    // Mock global fetch
    vi.stubGlobal(
      'fetch',
      vi.fn(() =>
        Promise.resolve({
          ok: true,
          json: () => Promise.resolve(mockRecentPlaces),
        })
      )
    )
  })

  afterEach(() => {
    vi.restoreAllMocks()
    vi.unstubAllGlobals()
  })

  it('should initialize with empty state', () => {
    const { result } = renderHook(() => useRecentPlaces())

    expect(result.current.places).toEqual([])
    expect(result.current.isLoading).toBe(false)
    expect(result.current.error).toBeNull()
  })

  it('should fetch recent places successfully', async () => {
    const { result } = renderHook(() => useRecentPlaces())

    // Call fetchPlaces
    act(() => {
      result.current.fetchPlaces(5)
    })

    // Should set places and clear loading after fetch completes
    await waitFor(() => {
      expect(result.current.isLoading).toBe(false)
      expect(result.current.places).toEqual(mockRecentPlaces)
      expect(result.current.error).toBeNull()
    })
  })

  it('should call API with correct count parameter', async () => {
    const { result } = renderHook(() => useRecentPlaces())

    await act(async () => {
      await result.current.fetchPlaces(10)
    })

    await waitFor(() => {
      expect(fetch).toHaveBeenCalledWith(
        expect.stringContaining('count=10'),
        expect.any(Object)
      )
    })
  })

  it('should use default count if not provided', async () => {
    const { result } = renderHook(() => useRecentPlaces())

    await act(async () => {
      await result.current.fetchPlaces()
    })

    await waitFor(() => {
      expect(fetch).toHaveBeenCalledWith(
        expect.stringContaining('count=10'),
        expect.any(Object)
      )
    })
  })

  it('should handle API errors', async () => {
    vi.stubGlobal(
      'fetch',
      vi.fn(() =>
        Promise.resolve({
          ok: false,
          statusText: 'Internal Server Error',
        })
      )
    )

    const { result } = renderHook(() => useRecentPlaces())

    await act(async () => {
      await result.current.fetchPlaces()
    })

    await waitFor(() => {
      expect(result.current.isLoading).toBe(false)
      expect(result.current.places).toEqual([])
      expect(result.current.error).toBeTruthy()
      expect(result.current.error).toContain('Failed to fetch recent places')
    })
  })

  it('should handle network errors', async () => {
    vi.stubGlobal(
      'fetch',
      vi.fn(() => Promise.reject(new Error('Network error')))
    )

    const { result } = renderHook(() => useRecentPlaces())

    await act(async () => {
      await result.current.fetchPlaces()
    })

    await waitFor(() => {
      expect(result.current.isLoading).toBe(false)
      expect(result.current.places).toEqual([])
      expect(result.current.error).toBe('Network error')
    })
  })

  it('should reset state', () => {
    const { result } = renderHook(() => useRecentPlaces())

    // Manually set state (simulating a previous fetch)
    act(() => {
      result.current.fetchPlaces()
    })

    // Reset immediately
    act(() => {
      result.current.reset()
    })

    // Check state is reset
    expect(result.current.places).toEqual([])
    expect(result.current.error).toBeNull()
  })

  it('should clear error on new fetch attempt', async () => {
    // First fetch fails
    vi.stubGlobal(
      'fetch',
      vi.fn(() =>
        Promise.resolve({
          ok: false,
          statusText: 'Error',
        })
      )
    )

    const { result } = renderHook(() => useRecentPlaces())

    await act(async () => {
      await result.current.fetchPlaces()
    })

    await waitFor(() => {
      expect(result.current.error).toBeTruthy()
    })

    // Second fetch succeeds
    vi.stubGlobal(
      'fetch',
      vi.fn(() =>
        Promise.resolve({
          ok: true,
          json: () => Promise.resolve(mockRecentPlaces),
        })
      )
    )

    await act(async () => {
      await result.current.fetchPlaces()
    })

    await waitFor(() => {
      expect(result.current.error).toBeNull()
      expect(result.current.places).toEqual(mockRecentPlaces)
    })
  })
})

