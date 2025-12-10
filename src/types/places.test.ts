import { describe, it, expect } from 'vitest'
import type { Place, PlacesResponse, Coordinates } from './places'
import { mockPlacesResponse } from '../mocks'

describe('Places Types', () => {
  it('mockPlacesResponse conforms to PlacesResponse type', () => {
    const response: PlacesResponse = mockPlacesResponse

    expect(response.query_location).toBeDefined()
    expect(response.query_address).toBeDefined()
    expect(response.radius_meters).toBeDefined()
    expect(response.places).toBeDefined()
    expect(response.total_found).toBeDefined()
  })

  it('places conform to Place type', () => {
    const place: Place = mockPlacesResponse.places[0]

    expect(place.place_id).toBe('ChIJ22Z1AcwpAxURvfR5WxkrUbI')
    expect(place.name).toBe('Caliph Omar')
    expect(place.category).toBe('mosque')
    expect(place.rating).toBe(4.7)
    expect(place.user_ratings_total).toBe(12)
    expect(place.distance_meters).toBe(20.23)
  })

  it('coordinates conform to Coordinates type', () => {
    const coords: Coordinates = mockPlacesResponse.query_location

    expect(coords.latitude).toBe(31.775231)
    expect(coords.longitude).toBe(35.231013)
  })

  it('all places have valid types array', () => {
    mockPlacesResponse.places.forEach((place) => {
      expect(Array.isArray(place.types)).toBe(true)
      expect(place.types.length).toBeGreaterThan(0)
    })
  })

  it('query address matches expected location', () => {
    expect(mockPlacesResponse.query_address).toBe('Ha-Yehudim St 124, Jerusalem')
  })

  it('radius is a positive number', () => {
    expect(mockPlacesResponse.radius_meters).toBeGreaterThan(0)
    expect(mockPlacesResponse.radius_meters).toBe(60)
  })
})






