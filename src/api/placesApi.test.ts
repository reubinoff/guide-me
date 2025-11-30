import { describe, it, expect, vi, beforeEach, afterEach } from 'vitest'
import { fetchPlaces } from './placesApi'
import { mockPlacesResponse } from '../mocks'
import type { Coordinates } from '../types'

describe('fetchPlaces', () => {
  const testCoordinates: Coordinates = {
    latitude: 31.775231,
    longitude: 35.231013,
  }

  beforeEach(() => {
    vi.useFakeTimers()
  })

  afterEach(() => {
    vi.useRealTimers()
    vi.restoreAllMocks()
  })

  it('returns mock data in development mode', async () => {
    const fetchPromise = fetchPlaces({ coordinates: testCoordinates })
    await vi.runAllTimersAsync()
    const result = await fetchPromise

    expect(result.places).toEqual(mockPlacesResponse.places)
  })

  it('uses provided coordinates in response', async () => {
    const customCoords: Coordinates = {
      latitude: 32.0853,
      longitude: 34.7818,
    }

    const fetchPromise = fetchPlaces({ coordinates: customCoords })
    await vi.runAllTimersAsync()
    const result = await fetchPromise

    expect(result.query_location).toEqual(customCoords)
  })

  it('uses custom radius when provided', async () => {
    const fetchPromise = fetchPlaces({
      coordinates: testCoordinates,
      radius: 100,
    })
    await vi.runAllTimersAsync()
    const result = await fetchPromise

    expect(result.radius_meters).toBe(100)
  })

  it('uses default radius of 60 when not provided', async () => {
    const fetchPromise = fetchPlaces({ coordinates: testCoordinates })
    await vi.runAllTimersAsync()
    const result = await fetchPromise

    expect(result.radius_meters).toBe(60)
  })

  it('returns correct number of places', async () => {
    const fetchPromise = fetchPlaces({ coordinates: testCoordinates })
    await vi.runAllTimersAsync()
    const result = await fetchPromise

    expect(result.total_found).toBe(4)
    expect(result.places).toHaveLength(4)
  })

  it('places have required fields', async () => {
    const fetchPromise = fetchPlaces({ coordinates: testCoordinates })
    await vi.runAllTimersAsync()
    const result = await fetchPromise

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
})
