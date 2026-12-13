import { describe, it, expect, beforeEach, vi, afterEach } from 'vitest'
import {
  getCachedPlaces,
  setCachedPlaces,
  clearPlacesCache,
  getCacheInfo,
} from './placesCache'
import type { Coordinates, PlacesResponse } from '../types'

describe('placesCache', () => {
  const mockCoordinates: Coordinates = {
    latitude: 31.775231,
    longitude: 35.231013,
  }

  const mockPlacesResponse: PlacesResponse = {
    query_location: mockCoordinates,
    query_address: '123 Test Street',
    radius_meters: 500,
    places: [
      {
        id: 1,
        place_id: 'test-place-1',
        name: 'Test Place',
        category: 'restaurant',
        coordinates: mockCoordinates,
        address: '123 Test Street',
        rating: 4.5,
        user_ratings_total: 100,
        distance_meters: 50,
        vicinity: 'Test Area',
        types: ['restaurant', 'food'],
        thumbnail_url: 'https://example.com/image.jpg',
      },
    ],
    total_found: 1,
  }

  beforeEach(() => {
    localStorage.clear()
    vi.spyOn(console, 'log').mockImplementation(() => {})
    vi.spyOn(console, 'error').mockImplementation(() => {})
  })

  afterEach(() => {
    vi.restoreAllMocks()
  })

  describe('getCachedPlaces', () => {
    it('returns null when cache is empty', () => {
      const result = getCachedPlaces(mockCoordinates)
      expect(result).toBeNull()
    })

    it('returns cached data when coordinates match within threshold', () => {
      setCachedPlaces(mockCoordinates, mockPlacesResponse)

      // Same coordinates should return cached data
      const result = getCachedPlaces(mockCoordinates)
      expect(result).toEqual(mockPlacesResponse)
    })

    it('returns cached data when coordinates are within 100 meters', () => {
      setCachedPlaces(mockCoordinates, mockPlacesResponse)

      // Coordinates about 50 meters away (approximately 0.0005 degrees)
      const nearbyCoordinates: Coordinates = {
        latitude: 31.77528,
        longitude: 35.23106,
      }

      const result = getCachedPlaces(nearbyCoordinates)
      expect(result).toEqual(mockPlacesResponse)
    })

    it('returns null when coordinates are beyond threshold', () => {
      setCachedPlaces(mockCoordinates, mockPlacesResponse)

      // Coordinates about 500 meters away
      const farCoordinates: Coordinates = {
        latitude: 31.78,
        longitude: 35.235,
      }

      const result = getCachedPlaces(farCoordinates)
      expect(result).toBeNull()
    })

    it('returns null when cache has expired (after 1 hour)', () => {
      setCachedPlaces(mockCoordinates, mockPlacesResponse)

      // Advance time by more than 1 hour
      const originalDateNow = Date.now
      Date.now = vi.fn(() => originalDateNow() + 61 * 60 * 1000)

      const result = getCachedPlaces(mockCoordinates)
      expect(result).toBeNull()

      Date.now = originalDateNow
    })

    it('returns data when cache is less than 1 hour old', () => {
      const startTime = Date.now()
      vi.spyOn(Date, 'now').mockReturnValue(startTime)

      setCachedPlaces(mockCoordinates, mockPlacesResponse)

      // Advance time by 30 minutes
      vi.spyOn(Date, 'now').mockReturnValue(startTime + 30 * 60 * 1000)

      const result = getCachedPlaces(mockCoordinates)
      expect(result).toEqual(mockPlacesResponse)
    })
  })

  describe('setCachedPlaces', () => {
    it('stores places data in localStorage', () => {
      setCachedPlaces(mockCoordinates, mockPlacesResponse)

      const stored = localStorage.getItem('places_cache')
      expect(stored).not.toBeNull()

      const parsed = JSON.parse(stored!)
      expect(parsed.coordinates).toEqual(mockCoordinates)
      expect(parsed.data).toEqual(mockPlacesResponse)
      expect(parsed.timestamp).toBeDefined()
    })

    it('overwrites existing cache', () => {
      const firstResponse = { ...mockPlacesResponse, total_found: 5 }
      const secondResponse = { ...mockPlacesResponse, total_found: 10 }

      setCachedPlaces(mockCoordinates, firstResponse)
      setCachedPlaces(mockCoordinates, secondResponse)

      const result = getCachedPlaces(mockCoordinates)
      expect(result?.total_found).toBe(10)
    })
  })

  describe('clearPlacesCache', () => {
    it('removes cache from localStorage', () => {
      setCachedPlaces(mockCoordinates, mockPlacesResponse)
      expect(getCachedPlaces(mockCoordinates)).not.toBeNull()

      clearPlacesCache()
      expect(getCachedPlaces(mockCoordinates)).toBeNull()
    })
  })

  describe('getCacheInfo', () => {
    it('returns exists: false when no cache', () => {
      const info = getCacheInfo()
      expect(info.exists).toBe(false)
      expect(info.age).toBeNull()
      expect(info.coordinates).toBeNull()
    })

    it('returns cache info when cache exists', () => {
      setCachedPlaces(mockCoordinates, mockPlacesResponse)

      const info = getCacheInfo()
      expect(info.exists).toBe(true)
      expect(info.age).toBeGreaterThanOrEqual(0)
      expect(info.coordinates).toEqual(mockCoordinates)
    })
  })
})






