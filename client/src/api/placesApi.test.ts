import { describe, it, expect, vi, beforeEach, afterEach } from 'vitest'
import { fetchPlaces, mapSinglePlaceResponse } from './placesApi'
import { mockPlacesResponse } from '../mocks'
import type { Coordinates } from '../types'

describe('fetchPlaces', () => {
  const testCoordinates: Coordinates = {
    latitude: 31.775231,
    longitude: 35.231013,
  }

  beforeEach(() => {
    // Mock global fetch to return mock data
    vi.stubGlobal(
      'fetch',
      vi.fn(() =>
        Promise.resolve({
          ok: true,
          json: () => Promise.resolve(mockPlacesResponse),
        })
      )
    )
  })

  afterEach(() => {
    vi.restoreAllMocks()
    vi.unstubAllGlobals()
  })

  it('calls fetch with correct URL and parameters', async () => {
    await fetchPlaces({ coordinates: testCoordinates })

    expect(fetch).toHaveBeenCalledWith(
      expect.stringContaining('/location/nearby?'),
      expect.objectContaining({
        method: 'GET',
        headers: { 'Content-Type': 'application/json' },
      })
    )

    const calledUrl = vi.mocked(fetch).mock.calls[0][0] as string
    expect(calledUrl).toContain(`latitude=${testCoordinates.latitude}`)
    expect(calledUrl).toContain(`longitude=${testCoordinates.longitude}`)
  })

  it('returns response data from API', async () => {
    const result = await fetchPlaces({ coordinates: testCoordinates })

    expect(result.places).toEqual(mockPlacesResponse.places)
  })

  it('returns correct number of places', async () => {
    const result = await fetchPlaces({ coordinates: testCoordinates })

    expect(result.total_found).toBe(4)
    expect(result.places).toHaveLength(4)
  })

  it('places have required fields', async () => {
    const result = await fetchPlaces({ coordinates: testCoordinates })

    const firstPlace = result.places[0]

    expect(firstPlace).toHaveProperty('place_id')
    expect(firstPlace).toHaveProperty('name')
    expect(firstPlace).toHaveProperty('category')
    expect(firstPlace).toHaveProperty('coordinates')
    expect(firstPlace).toHaveProperty('address')
    expect(firstPlace).toHaveProperty('rating')
    expect(firstPlace).toHaveProperty('distance_meters')
    expect(firstPlace).toHaveProperty('thumbnail_url')
  })

  it('throws error when API returns non-ok response', async () => {
    vi.stubGlobal(
      'fetch',
      vi.fn(() =>
        Promise.resolve({
          ok: false,
          statusText: 'Internal Server Error',
        })
      )
    )

    await expect(fetchPlaces({ coordinates: testCoordinates })).rejects.toThrow(
      'Failed to fetch places: Internal Server Error'
    )
  })
})

describe('mapSinglePlaceResponse', () => {
  it('maps backend place_id/provider_id onto client id/place_id', () => {
    const place = mapSinglePlaceResponse({
      place_id: 123,
      provider_id: 'abc',
      provider: 'google',
      name: 'Stephansdom',
      category: '',
      coordinates: { latitude: 48.2, longitude: 16.3 },
      address: 'Vienna',
      rating: 0,
      user_ratings_total: 0,
      distance_meters: 0,
      vicinity: 'Vienna',
      types: [],
      thumbnail_url: '',
    })
    expect(place.id).toBe(123)
    expect(place.place_id).toBe('abc')
  })
})
