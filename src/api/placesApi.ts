import type { PlacesResponse } from '../types'
import { mockPlacesResponse } from '../mocks'
import { API_CONFIG } from './config'

/**
 * Fetches nearby places from the API
 * In development mode, returns mock data with a simulated delay
 */
export async function fetchPlaces(): Promise<PlacesResponse> {
  // Use mock data in development
  if (API_CONFIG.useMock) {
    // Simulate network delay
    await new Promise((resolve) => setTimeout(resolve, 1500))
    return mockPlacesResponse
  }

  // Production API call
  const response = await fetch(`${API_CONFIG.baseUrl}/places`, {
    method: 'GET',
    headers: {
      'Content-Type': 'application/json',
    },
  })

  if (!response.ok) {
    throw new Error(`Failed to fetch places: ${response.statusText}`)
  }

  return response.json() as Promise<PlacesResponse>
}

