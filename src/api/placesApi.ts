import type { Coordinates, PlacesResponse } from '../types'
import { mockPlacesResponse } from '../mocks'
import { API_CONFIG } from './config'

interface FetchPlacesParams {
  coordinates: Coordinates
  radius?: number
}

/**
 * Fetches nearby places from the API based on user's location
 * In development mode, returns mock data with a simulated delay
 */
export async function fetchPlaces(
  params: FetchPlacesParams
): Promise<PlacesResponse> {
  const { coordinates, radius = 60 } = params

  // Use mock data in development
  if (API_CONFIG.useMock) {
    // Simulate network delay
    await new Promise((resolve) => setTimeout(resolve, 1500))

    // Return mock data with the actual coordinates
    return {
      ...mockPlacesResponse,
      query_location: coordinates,
      radius_meters: radius,
    }
  }

  // Production API call
  const queryParams = new URLSearchParams({
    latitude: coordinates.latitude.toString(),
    longitude: coordinates.longitude.toString(),
    radius: radius.toString(),
  })

  const response = await fetch(
    `${API_CONFIG.baseUrl}/places?${queryParams.toString()}`,
    {
      method: 'GET',
      headers: {
        'Content-Type': 'application/json',
      },
    }
  )

  if (!response.ok) {
    throw new Error(`Failed to fetch places: ${response.statusText}`)
  }

  return response.json() as Promise<PlacesResponse>
}
