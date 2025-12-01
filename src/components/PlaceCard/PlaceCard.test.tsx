import { describe, it, expect, vi } from 'vitest'
import { render, screen, waitFor } from '@testing-library/react'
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
    const onToggle = vi.fn()
    render(<PlaceCard place={mockPlace} isOpen={false} onToggle={onToggle} />)

    expect(screen.getByText('Test Place')).toBeInTheDocument()
    expect(screen.getByText('500m')).toBeInTheDocument()
    expect(screen.getByAltText('Test Place')).toHaveAttribute(
      'src',
      'https://example.com/image.jpg'
    )
  })

  it('shows expand icon initially', () => {
    const onToggle = vi.fn()
    render(<PlaceCard place={mockPlace} isOpen={false} onToggle={onToggle} />)

    expect(screen.getByText('▶')).toBeInTheDocument()
  })

  it('calls onToggle when place is clicked', async () => {
    const user = userEvent.setup()
    const onToggle = vi.fn()
    render(<PlaceCard place={mockPlace} isOpen={false} onToggle={onToggle} />)

    // Click to toggle submenu
    const placeItem = screen.getByText('Test Place').closest('div')
    if (placeItem) {
      await user.click(placeItem)
    }

    expect(onToggle).toHaveBeenCalledWith(mockPlace.place_id)
  })

  it('shows submenu when isOpen is true', () => {
    const onToggle = vi.fn()
    render(<PlaceCard place={mockPlace} isOpen={true} onToggle={onToggle} />)

    // Submenu should be visible
    expect(screen.getByLabelText('Ask AI about this place')).toBeInTheDocument()
    expect(screen.getByLabelText('View on Wikipedia')).toBeInTheDocument()
    expect(screen.getByLabelText('Open in Maps')).toBeInTheDocument()

    // Expand icon should show down arrow
    expect(screen.getByText('▼')).toBeInTheDocument()
  })

  it('calls onGenAI when AI button is clicked', async () => {
    const user = userEvent.setup()
    const onGenAI = vi.fn()
    const onToggle = vi.fn()
    render(<PlaceCard place={mockPlace} isOpen={true} onToggle={onToggle} onGenAI={onGenAI} />)

    // Click AI button
    const genAIButton = screen.getByLabelText('Ask AI about this place')
    await user.click(genAIButton)

    expect(onGenAI).toHaveBeenCalledWith(mockPlace)
    expect(onToggle).toHaveBeenCalledWith(mockPlace.place_id)
  })

  it('calls onWiki when Wiki button is clicked', async () => {
    const user = userEvent.setup()
    const onWiki = vi.fn()
    const onToggle = vi.fn()
    render(<PlaceCard place={mockPlace} isOpen={true} onToggle={onToggle} onWiki={onWiki} />)

    // Click Wiki button
    const wikiButton = screen.getByLabelText('View on Wikipedia')
    await user.click(wikiButton)

    expect(onWiki).toHaveBeenCalledWith(mockPlace)
    expect(onToggle).toHaveBeenCalledWith(mockPlace.place_id)
  })

  it('calls onMaps when Maps button is clicked', async () => {
    const user = userEvent.setup()
    const onMaps = vi.fn()
    const onToggle = vi.fn()
    render(<PlaceCard place={mockPlace} isOpen={true} onToggle={onToggle} onMaps={onMaps} />)

    // Click Maps button
    const mapsButton = screen.getByLabelText('Open in Maps')
    await user.click(mapsButton)

    expect(onMaps).toHaveBeenCalledWith(mockPlace)
    expect(onToggle).toHaveBeenCalledWith(mockPlace.place_id)
  })

  it('calls onToggle to close menu after clicking a button', async () => {
    const user = userEvent.setup()
    const onGenAI = vi.fn()
    const onToggle = vi.fn()
    render(<PlaceCard place={mockPlace} isOpen={true} onToggle={onToggle} onGenAI={onGenAI} />)

    // Click AI button
    const genAIButton = screen.getByLabelText('Ask AI about this place')
    await user.click(genAIButton)

    // onToggle should be called to close the menu
    expect(onToggle).toHaveBeenCalledWith(mockPlace.place_id)
  })
})

