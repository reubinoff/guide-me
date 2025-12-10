import { useState, useCallback } from 'react'
import { fetchRecentPlaces, type RecentPlace } from '../api'

interface UseRecentPlacesReturn {
  places: RecentPlace[]
  isLoading: boolean
  error: string | null
  fetchPlaces: (count?: number) => Promise<void>
  reset: () => void
}

export function useRecentPlaces(): UseRecentPlacesReturn {
  const [places, setPlaces] = useState<RecentPlace[]>([])
  const [isLoading, setIsLoading] = useState(false)
  const [error, setError] = useState<string | null>(null)

  const fetchPlaces = useCallback(async (count: number = 10) => {
    setIsLoading(true)
    setError(null)

    try {
      const recentPlaces = await fetchRecentPlaces({ count })
      setPlaces(recentPlaces)
    } catch (err) {
      const message = err instanceof Error ? err.message : 'Failed to fetch recent places'
      setError(message)
      setPlaces([])
    } finally {
      setIsLoading(false)
    }
  }, [])

  const reset = useCallback(() => {
    setPlaces([])
    setError(null)
    setIsLoading(false)
  }, [])

  return {
    places,
    isLoading,
    error,
    fetchPlaces,
    reset,
  }
}


