import { describe, it, expect, vi, beforeEach, afterEach } from 'vitest'
import { fetchPlaces } from './placesApi'
import { mockPlacesResponse } from '../mocks'

describe('fetchPlaces', () => {
  beforeEach(() => {
    vi.useFakeTimers()
  })

  afterEach(() => {
    vi.useRealTimers()
    vi.restoreAllMocks()
  })

  it('returns mock data in development mode', async () => {
    // Start the fetch
    const fetchPromise = fetchPlaces()

    // Fast-forward through the simulated delay
    await vi.runAllTimersAsync()

    const result = await fetchPromise

    expect(result).toEqual(mockPlacesResponse)
  })

  it('returns correct number of places', async () => {
    const fetchPromise = fetchPlaces()
    await vi.runAllTimersAsync()
    const result = await fetchPromise

    expect(result.total_found).toBe(4)
    expect(result.places).toHaveLength(4)
  })

  it('places have required fields', async () => {
    const fetchPromise = fetchPlaces()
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

  it('coordinates have latitude and longitude', async () => {
    const fetchPromise = fetchPlaces()
    await vi.runAllTimersAsync()
    const result = await fetchPromise

    expect(result.query_location).toHaveProperty('latitude')
    expect(result.query_location).toHaveProperty('longitude')
    expect(typeof result.query_location.latitude).toBe('number')
    expect(typeof result.query_location.longitude).toBe('number')
  })

  it('places are sorted by distance', async () => {
    const fetchPromise = fetchPlaces()
    await vi.runAllTimersAsync()
    const result = await fetchPromise

    const distances = result.places.map((p) => p.distance_meters)
    const sortedDistances = [...distances].sort((a, b) => a - b)

    expect(distances).toEqual(sortedDistances)
  })
})

