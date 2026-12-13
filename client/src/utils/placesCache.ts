import type { Coordinates, PlacesResponse } from '../types'

const CACHE_KEY = 'places_cache'
const CACHE_DURATION_MS = 45_000 // short-lived reuse (task 19)
const COORDINATE_THRESHOLD_METERS = 50

interface CacheEntry {
  coordinates: Coordinates
  radius?: number
  language: string
  data: PlacesResponse
  timestamp: number
}

const memoryCache = new Map<string, CacheEntry>()

function calculateDistance(coord1: Coordinates, coord2: Coordinates): number {
  const R = 6371e3
  const φ1 = (coord1.latitude * Math.PI) / 180
  const φ2 = (coord2.latitude * Math.PI) / 180
  const Δφ = ((coord2.latitude - coord1.latitude) * Math.PI) / 180
  const Δλ = ((coord2.longitude - coord1.longitude) * Math.PI) / 180

  const a =
    Math.sin(Δφ / 2) * Math.sin(Δφ / 2) +
    Math.cos(φ1) * Math.cos(φ2) * Math.sin(Δλ / 2) * Math.sin(Δλ / 2)
  const c = 2 * Math.atan2(Math.sqrt(a), Math.sqrt(1 - a))

  return R * c
}

function currentLanguage(): string {
  return (typeof navigator !== 'undefined' && navigator.language) || 'en'
}

function memoryKey(coordinates: Coordinates, radius: number | undefined, language: string): string {
  return [
    coordinates.latitude.toFixed(4),
    coordinates.longitude.toFixed(4),
    radius ?? 'default',
    language,
  ].join(':')
}

function isCacheValid(
  entry: CacheEntry,
  coordinates: Coordinates,
  radius: number | undefined,
  language: string,
): boolean {
  const now = Date.now()
  const distance = calculateDistance(entry.coordinates, coordinates)
  const ageOk = now - entry.timestamp < CACHE_DURATION_MS
  const coordsOk = distance <= COORDINATE_THRESHOLD_METERS
  const radiusOk = entry.radius === radius
  const languageOk = (entry.language || language) === language
  return ageOk && coordsOk && radiusOk && languageOk
}

export function getCachedPlaces(
  coordinates: Coordinates,
  options?: { radius?: number; language?: string },
): PlacesResponse | null {
  const language = options?.language ?? currentLanguage()
  const radius = options?.radius
  const key = memoryKey(coordinates, radius, language)
  const memory = memoryCache.get(key)
  if (memory && isCacheValid(memory, coordinates, radius, language)) {
    return memory.data
  }

  try {
    const cached = localStorage.getItem(CACHE_KEY)
    if (!cached) {
      return null
    }
    const entry: CacheEntry = JSON.parse(cached)
    if (isCacheValid(entry, coordinates, radius, language)) {
      memoryCache.set(key, entry)
      return entry.data
    }
  } catch (error) {
    console.error('[PlacesCache] Error reading cache:', error)
  }
  return null
}

export function setCachedPlaces(
  coordinates: Coordinates,
  data: PlacesResponse,
  options?: { radius?: number; language?: string },
): void {
  const language = options?.language ?? currentLanguage()
  const radius = options?.radius
  const entry: CacheEntry = {
    coordinates,
    radius,
    language,
    data,
    timestamp: Date.now(),
  }
  memoryCache.set(memoryKey(coordinates, radius, language), entry)
  try {
    localStorage.setItem(CACHE_KEY, JSON.stringify(entry))
  } catch (error) {
    console.error('[PlacesCache] Error writing cache:', error)
  }
}

export function clearPlacesCache(): void {
  memoryCache.clear()
  try {
    localStorage.removeItem(CACHE_KEY)
  } catch (error) {
    console.error('[PlacesCache] Error clearing cache:', error)
  }
}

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
