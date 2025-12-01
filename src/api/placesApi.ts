import type { Coordinates, PlacesResponse } from '../types'
import { API_CONFIG } from './config'

interface FetchPlacesParams {
  coordinates: Coordinates
  radius?: number
}

/**
 * Fetches nearby places from the API based on user's location
 */
export async function fetchPlaces(
  params: FetchPlacesParams
): Promise<PlacesResponse> {
  const { coordinates, radius } = params

  const queryParams = new URLSearchParams({
    latitude: coordinates.latitude.toString(),
    longitude: coordinates.longitude.toString(),
  })

  if (radius !== undefined) {
    queryParams.set('radius', radius.toString())
  }

  const response = await fetch(
    `${API_CONFIG.baseUrl}/location/nearby?${queryParams.toString()}`,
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
