import { describe, it, expect, vi, beforeEach } from 'vitest'
import { render, screen, waitFor, fireEvent } from '@testing-library/react'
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
    {
      place_id: 1,
      provider_id: 'google-place-1',
      provider: 'google',
      place_name: 'Eiffel Tower',
      address: 'Paris, France',
      latitude: 48.8584,
      longitude: 2.2945,
    },
    {
      place_id: 2,
      provider_id: 'google-place-2',
      provider: 'google',
      place_name: 'Louvre Museum',
      address: 'Paris, France',
      latitude: 48.8606,
      longitude: 2.3376,
    },
    {
      place_id: 3,
      provider_id: 'google-place-3',
      provider: 'google',
      place_name: 'Arc de Triomphe',
      address: 'Paris, France',
      latitude: 48.8738,
      longitude: 2.2950,
    },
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

  it('should call onPlaceClick when a place is clicked', () => {
    const mockOnPlaceClick = vi.fn()
    vi.mocked(useRecentPlaces).mockReturnValue({
      places: mockRecentPlaces,
      isLoading: false,
      error: null,
      fetchPlaces: vi.fn(),
      reset: vi.fn(),
    })

    render(<RecentPlaces onPlaceClick={mockOnPlaceClick} />)

    const firstPlace = screen.getByText('Eiffel Tower')
    fireEvent.click(firstPlace.closest('li')!)

    expect(mockOnPlaceClick).toHaveBeenCalledTimes(1)
    expect(mockOnPlaceClick).toHaveBeenCalledWith(mockRecentPlaces[0])
  })

  it('should make items clickable when onPlaceClick is provided', () => {
    vi.mocked(useRecentPlaces).mockReturnValue({
      places: mockRecentPlaces,
      isLoading: false,
      error: null,
      fetchPlaces: vi.fn(),
      reset: vi.fn(),
    })

    const { container } = render(<RecentPlaces onPlaceClick={vi.fn()} />)

    const listItems = container.querySelectorAll('li')
    listItems.forEach((item) => {
      expect(item).toHaveAttribute('role', 'button')
      expect(item).toHaveAttribute('tabIndex', '0')
    })
  })

  it('should not make items clickable when onPlaceClick is not provided', () => {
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
      expect(item).not.toHaveAttribute('role')
      expect(item).not.toHaveAttribute('tabIndex')
    })
  })
})

