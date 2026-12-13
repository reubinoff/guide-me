import { describe, it, expect, vi } from 'vitest'
import { render, screen } from '../../test'
import { BackButton } from './BackButton'

describe('BackButton', () => {
  it('renders with default label', () => {
    render(<BackButton />)

    expect(screen.getByRole('button', { name: /back/i })).toBeInTheDocument()
  })

  it('renders with custom label', () => {
    render(<BackButton label="Go Back" />)

    expect(screen.getByRole('button', { name: /go back/i })).toBeInTheDocument()
  })

  it('calls onClick when clicked', async () => {
    const handleClick = vi.fn()
    const { user } = render(<BackButton onClick={handleClick} />)

    await user.click(screen.getByRole('button'))

    expect(handleClick).toHaveBeenCalledTimes(1)
  })

  it('renders arrow icon', () => {
    render(<BackButton />)

    const button = screen.getByRole('button')
    const svg = button.querySelector('svg')

    expect(svg).toBeInTheDocument()
  })
})






