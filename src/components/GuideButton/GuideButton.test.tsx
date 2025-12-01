import { describe, it, expect, vi } from 'vitest'
import { render, screen } from '../../test'
import { GuideButton } from './GuideButton'

describe('GuideButton', () => {
  it('renders with default label', () => {
    render(<GuideButton />)

    expect(screen.getByRole('button', { name: /guide-me/i })).toBeInTheDocument()
  })

  it('renders with custom label', () => {
    render(<GuideButton label="Start Tour" />)

    expect(screen.getByRole('button', { name: /start tour/i })).toBeInTheDocument()
  })

  it('calls onClick when clicked', async () => {
    const handleClick = vi.fn()
    const { user } = render(<GuideButton onClick={handleClick} />)

    await user.click(screen.getByRole('button'))

    expect(handleClick).toHaveBeenCalledTimes(1)
  })

  it('shows loading spinner when isLoading is true', () => {
    render(<GuideButton isLoading />)

    expect(screen.getByLabelText(/loading/i)).toBeInTheDocument()
    expect(screen.queryByText(/guide-me/i)).not.toBeInTheDocument()
  })

  it('is disabled when isLoading is true', () => {
    render(<GuideButton isLoading />)

    expect(screen.getByRole('button')).toBeDisabled()
  })

  it('is disabled when disabled prop is true', () => {
    render(<GuideButton disabled />)

    expect(screen.getByRole('button')).toBeDisabled()
  })

  it('does not call onClick when disabled', async () => {
    const handleClick = vi.fn()
    const { user } = render(<GuideButton onClick={handleClick} disabled />)

    await user.click(screen.getByRole('button'))

    expect(handleClick).not.toHaveBeenCalled()
  })
})





