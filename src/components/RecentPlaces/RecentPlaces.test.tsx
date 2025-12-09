import { describe, it, expect, vi, beforeEach } from 'vitest'
import { render, screen, waitFor } from '@testing-library/react'
import { RecentPlaces } from './RecentPlaces'
import type { RecentPlace } from '../../api'

// Mock the useRecentPlaces hook
vi.mock('../../hooks/useRecentPlaces', () => ({
  useRecentPlaces: vi.fn(),
}))

// Mock i18n
vi.mock('react-i18next', () => ({
  useTranslation: () => ({
    t: (key: string) => key,
  }),
}))

import { useRecentPlaces } from '../../hooks/useRecentPlaces'

describe('RecentPlaces', () => {
  const mockRecentPlaces: RecentPlace[] = [
    { place_id: 1, place_name: 'Eiffel Tower' },
    { place_id: 2, place_name: 'Louvre Museum' },
    { place_id: 3, place_name: 'Arc de Triomphe' },
  ]

  beforeEach(() => {
    vi.clearAllMocks()
  })

  it('should render loading state', () => {
    vi.mocked(useRecentPlaces).mockReturnValue({
      places: [],
      isLoading: true,
      error: null,
      fetchPlaces: vi.fn(),
      reset: vi.fn(),
    })

    render(<RecentPlaces />)

    expect(screen.getByText('menu.recentPlaces')).toBeInTheDocument()
    // Skeleton loaders should be present
    const skeletons = screen.getAllByRole('generic')
    expect(skeletons.length).toBeGreaterThan(0)
  })

  it('should render places list', async () => {
    vi.mocked(useRecentPlaces).mockReturnValue({
      places: mockRecentPlaces,
      isLoading: false,
      error: null,
      fetchPlaces: vi.fn(),
      reset: vi.fn(),
    })

    render(<RecentPlaces />)

    await waitFor(() => {
      expect(screen.getByText('menu.recentPlaces')).toBeInTheDocument()
      expect(screen.getByText('Eiffel Tower')).toBeInTheDocument()
      expect(screen.getByText('Louvre Museum')).toBeInTheDocument()
      expect(screen.getByText('Arc de Triomphe')).toBeInTheDocument()
    })
  })

  it('should render empty state when no places', () => {
    vi.mocked(useRecentPlaces).mockReturnValue({
      places: [],
      isLoading: false,
      error: null,
      fetchPlaces: vi.fn(),
      reset: vi.fn(),
    })

    render(<RecentPlaces />)

    expect(screen.getByText('menu.recentPlaces')).toBeInTheDocument()
    expect(screen.getByText('menu.noRecentPlaces')).toBeInTheDocument()
  })

  it('should render error state', () => {
    vi.mocked(useRecentPlaces).mockReturnValue({
      places: [],
      isLoading: false,
      error: 'Failed to load',
      fetchPlaces: vi.fn(),
      reset: vi.fn(),
    })

    render(<RecentPlaces />)

    expect(screen.getByText('menu.recentPlaces')).toBeInTheDocument()
    expect(screen.getByText('menu.recentPlacesError')).toBeInTheDocument()
  })

  it('should fetch places on mount', () => {
    const mockFetchPlaces = vi.fn()
    vi.mocked(useRecentPlaces).mockReturnValue({
      places: [],
      isLoading: false,
      error: null,
      fetchPlaces: mockFetchPlaces,
      reset: vi.fn(),
    })

    render(<RecentPlaces />)

    expect(mockFetchPlaces).toHaveBeenCalledWith(10)
    expect(mockFetchPlaces).toHaveBeenCalledTimes(1)
  })

  it('should render all places with proper structure', () => {
    vi.mocked(useRecentPlaces).mockReturnValue({
      places: mockRecentPlaces,
      isLoading: false,
      error: null,
      fetchPlaces: vi.fn(),
      reset: vi.fn(),
    })

    const { container } = render(<RecentPlaces />)

    const list = container.querySelector('ul')
    expect(list).toBeInTheDocument()

    const listItems = container.querySelectorAll('li')
    expect(listItems).toHaveLength(3)
  })

  it('should render Clock icon in header', () => {
    vi.mocked(useRecentPlaces).mockReturnValue({
      places: mockRecentPlaces,
      isLoading: false,
      error: null,
      fetchPlaces: vi.fn(),
      reset: vi.fn(),
    })

    const { container } = render(<RecentPlaces />)

    const header = container.querySelector('[class*="header"]')
    expect(header).toBeInTheDocument()

    // Clock icon should be in the header
    const icon = header?.querySelector('svg')
    expect(icon).toBeInTheDocument()
  })

  it('should render thumbnail images for each place', () => {
    vi.mocked(useRecentPlaces).mockReturnValue({
      places: mockRecentPlaces,
      isLoading: false,
      error: null,
      fetchPlaces: vi.fn(),
      reset: vi.fn(),
    })

    const { container } = render(<RecentPlaces />)

    const listItems = container.querySelectorAll('li')
    listItems.forEach((item) => {
      const image = item.querySelector('img')
      expect(image).toBeInTheDocument()
    })
  })
})

