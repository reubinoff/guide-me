import { useState, useCallback } from 'react'
import type { PlacesResponse } from '../types'
import { fetchPlaces } from '../api'

interface UsePlacesState {
  data: PlacesResponse | null
  isLoading: boolean
  error: Error | null
}

interface UsePlacesReturn extends UsePlacesState {
  fetchData: () => Promise<void>
  reset: () => void
}

export function usePlaces(): UsePlacesReturn {
  const [state, setState] = useState<UsePlacesState>({
    data: null,
    isLoading: false,
    error: null,
  })

  const fetchData = useCallback(async () => {
    setState((prev) => ({ ...prev, isLoading: true, error: null }))

    try {
      const response = await fetchPlaces()
      setState({ data: response, isLoading: false, error: null })
    } catch (err) {
      const error = err instanceof Error ? err : new Error('Unknown error')
      setState((prev) => ({ ...prev, isLoading: false, error }))
    }
  }, [])

  const reset = useCallback(() => {
    setState({ data: null, isLoading: false, error: null })
  }, [])

  return {
    ...state,
    fetchData,
    reset,
  }
}

