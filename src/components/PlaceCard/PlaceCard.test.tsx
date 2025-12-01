import { describe, it, expect, vi } from 'vitest'
import { render, screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { PlaceCard } from './PlaceCard'
import type { Place } from '../../types'

const mockPlace: Place = {
  place_id: '123',
  name: 'Test Place',
  category: 'restaurant',
  coordinates: {
    latitude: 40.7128,
    longitude: -74.0060,
  },
  address: '123 Test St',
  rating: 4.5,
  user_ratings_total: 100,
  distance_meters: 500,
  vicinity: 'Test Area',
  types: ['restaurant', 'food'],
  thumbnail_url: 'https://example.com/image.jpg',
}

describe('PlaceCard', () => {
  it('renders place information correctly', () => {
    render(<PlaceCard place={mockPlace} index={0} />)

    expect(screen.getByText('Test Place')).toBeInTheDocument()
    expect(screen.getByText('500m')).toBeInTheDocument()
    expect(screen.getByAltText('Test Place')).toHaveAttribute(
      'src',
      'https://example.com/image.jpg'
    )
  })

  it('displays rating and category badges', () => {
    render(<PlaceCard place={mockPlace} index={0} />)

    expect(screen.getByText('restaurant')).toBeInTheDocument()
    expect(screen.getByText('★ 4.5')).toBeInTheDocument()
  })

  it('shows action buttons', () => {
    render(<PlaceCard place={mockPlace} index={0} />)

    // Action buttons should always be visible
    expect(screen.getByLabelText('Ask AI about this place')).toBeInTheDocument()
    expect(screen.getByLabelText('View on Wikipedia')).toBeInTheDocument()
    expect(screen.getByLabelText('Open in Maps')).toBeInTheDocument()
  })

  it('calls onGenAI when AI button is clicked', async () => {
    const user = userEvent.setup()
    const onGenAI = vi.fn()
    render(<PlaceCard place={mockPlace} index={0} onGenAI={onGenAI} />)

    const genAIButton = screen.getByLabelText('Ask AI about this place')
    await user.click(genAIButton)

    expect(onGenAI).toHaveBeenCalledWith(mockPlace)
  })

  it('calls onWiki when Wiki button is clicked', async () => {
    const user = userEvent.setup()
    const onWiki = vi.fn()
    render(<PlaceCard place={mockPlace} index={0} onWiki={onWiki} />)

    const wikiButton = screen.getByLabelText('View on Wikipedia')
    await user.click(wikiButton)

    expect(onWiki).toHaveBeenCalledWith(mockPlace)
  })

  it('calls onMaps when Maps button is clicked', async () => {
    const user = userEvent.setup()
    const onMaps = vi.fn()
    render(<PlaceCard place={mockPlace} index={0} onMaps={onMaps} />)

    const mapsButton = screen.getByLabelText('Open in Maps')
    await user.click(mapsButton)

    expect(onMaps).toHaveBeenCalledWith(mockPlace)
  })

  it('formats distance correctly for values over 1km', () => {
    const farPlace = { ...mockPlace, distance_meters: 1500 }
    render(<PlaceCard place={farPlace} index={0} />)

    expect(screen.getByText('1.5km')).toBeInTheDocument()
  })

  it('displays category badge correctly', () => {
    render(<PlaceCard place={mockPlace} index={0} />)

    const categoryBadge = screen.getByText('restaurant')
    expect(categoryBadge).toBeInTheDocument()
  })
})
