import { describe, expect, it, vi, beforeEach } from 'vitest'
import { renderHook, act, waitFor } from '@testing-library/react'
import { usePlaceDetails } from './usePlaceDetails'

vi.mock('../api', () => ({
  streamPlaceDetails: vi.fn(),
}))

import { streamPlaceDetails } from '../api'

describe('usePlaceDetails', () => {
  beforeEach(() => {
    vi.mocked(streamPlaceDetails).mockReset()
  })

  it('caches only completed guides and retries after failure', async () => {
    vi.mocked(streamPlaceDetails)
      .mockImplementationOnce(async function* () {
        yield 'partial'
        throw new Error('boom')
      })
      .mockImplementationOnce(async function* () {
        yield 'Hello'
        yield 'Hello world'
      })

    const { result } = renderHook(() => usePlaceDetails())

    await act(async () => {
      await expect(result.current.fetchDetails(1)).rejects.toThrow('boom')
    })
    expect(result.current.details['1']?.markdown).toBe('')

    await act(async () => {
      await result.current.fetchDetails(1)
    })
    await waitFor(() => {
      expect(result.current.details['1']?.markdown).toBe('Hello world')
      expect(result.current.details['1']?.isStreaming).toBe(false)
    })
  })

  it('does not keep cancelled markdown as complete', async () => {
    let release: (() => void) | undefined
    const gate = new Promise<void>((resolve) => {
      release = resolve
    })
    vi.mocked(streamPlaceDetails).mockImplementation(async function* () {
      yield 'partial'
      await gate
      yield 'done'
    })

    const { result } = renderHook(() => usePlaceDetails())
    let pending!: Promise<void>
    act(() => {
      pending = result.current.fetchDetails(9)
    })
    await waitFor(() => expect(result.current.details['9']?.isStreaming).toBe(true))
    act(() => {
      result.current.cancelStream(9)
    })
    release?.()
    await act(async () => {
      await pending
    })
    expect(result.current.details['9']?.markdown).toBe('')
    expect(result.current.details['9']?.isStreaming).toBe(false)
  })
})
