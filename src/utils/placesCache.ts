import type { Coordinates, PlacesResponse } from '../types'

const CACHE_KEY = 'places_cache'
const CACHE_TTL_MS = 60 * 60 * 1000 // 1 hour in milliseconds
const COORDINATE_THRESHOLD_METERS = 100 // Consider coordinates as "same" if within 100 meters

interface CacheEntry {
  coordinates: Coordinates
  data: PlacesResponse
  timestamp: number
}

/**
 * Calculate distance between two coordinates using Haversine formula
 * @returns distance in meters
 */
function calculateDistanceMeters(
  coord1: Coordinates,
  coord2: Coordinates
): number {
  const R = 6371000 // Earth's radius in meters
  const lat1Rad = (coord1.latitude * Math.PI) / 180
  const lat2Rad = (coord2.latitude * Math.PI) / 180
  const deltaLat = ((coord2.latitude - coord1.latitude) * Math.PI) / 180
  const deltaLon = ((coord2.longitude - coord1.longitude) * Math.PI) / 180

  const a =
    Math.sin(deltaLat / 2) * Math.sin(deltaLat / 2) +
    Math.cos(lat1Rad) *
      Math.cos(lat2Rad) *
      Math.sin(deltaLon / 2) *
      Math.sin(deltaLon / 2)
  const c = 2 * Math.atan2(Math.sqrt(a), Math.sqrt(1 - a))

  return R * c
}

/**
 * Check if cache entry is still valid (not expired and coordinates match)
 */
function isCacheValid(
  entry: CacheEntry,
  currentCoordinates: Coordinates
): boolean {
  const now = Date.now()
  const isNotExpired = now - entry.timestamp < CACHE_TTL_MS
  const distance = calculateDistanceMeters(entry.coordinates, currentCoordinates)
  const isNearby = distance <= COORDINATE_THRESHOLD_METERS

  if (isNotExpired && isNearby) {
    console.log(
      `[PlacesCache] Cache hit - distance: ${distance.toFixed(1)}m, age: ${Math.round((now - entry.timestamp) / 1000)}s`
    )
    return true
  }

  if (!isNotExpired) {
    console.log(
      `[PlacesCache] Cache expired - age: ${Math.round((now - entry.timestamp) / 1000)}s`
    )
  } else if (!isNearby) {
    console.log(
      `[PlacesCache] Cache miss - coordinates changed by ${distance.toFixed(1)}m`
    )
  }

  return false
}

/**
 * Get cached places data if available and valid
 */
export function getCachedPlaces(
  coordinates: Coordinates
): PlacesResponse | null {
  try {
    const cached = localStorage.getItem(CACHE_KEY)
    if (!cached) {
      console.log('[PlacesCache] No cache found')
      return null
    }

    const entry: CacheEntry = JSON.parse(cached)
    if (isCacheValid(entry, coordinates)) {
      return entry.data
    }

    return null
  } catch (error) {
    console.error('[PlacesCache] Error reading cache:', error)
    return null
  }
}

/**
 * Store places data in cache
 */
export function setCachedPlaces(
  coordinates: Coordinates,
  data: PlacesResponse
): void {
  try {
    const entry: CacheEntry = {
      coordinates,
      data,
      timestamp: Date.now(),
    }
    localStorage.setItem(CACHE_KEY, JSON.stringify(entry))
    console.log('[PlacesCache] Cache updated')
  } catch (error) {
    console.error('[PlacesCache] Error writing cache:', error)
  }
}

/**
 * Clear the places cache
 */
export function clearPlacesCache(): void {
  try {
    localStorage.removeItem(CACHE_KEY)
    console.log('[PlacesCache] Cache cleared')
  } catch (error) {
    console.error('[PlacesCache] Error clearing cache:', error)
  }
}

/**
 * Get cache info for debugging
 */
export function getCacheInfo(): {
  exists: boolean
  age: number | null
  coordinates: Coordinates | null
} {
  try {
    const cached = localStorage.getItem(CACHE_KEY)
    if (!cached) {
      return { exists: false, age: null, coordinates: null }
    }

    const entry: CacheEntry = JSON.parse(cached)
    return {
      exists: true,
      age: Date.now() - entry.timestamp,
      coordinates: entry.coordinates,
    }
  } catch {
    return { exists: false, age: null, coordinates: null }
  }
}






