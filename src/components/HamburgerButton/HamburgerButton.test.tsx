import { describe, it, expect, vi } from 'vitest'
import { render, screen } from '../../test'
import { HamburgerButton } from './HamburgerButton'

describe('HamburgerButton', () => {
  it('renders with menu icon when closed', () => {
    render(<HamburgerButton isOpen={false} onClick={vi.fn()} />)

    const button = screen.getByRole('button', { name: /open menu/i })
    expect(button).toBeInTheDocument()
    expect(button).toHaveAttribute('aria-expanded', 'false')
  })

  it('renders with close icon when open', () => {
    render(<HamburgerButton isOpen={true} onClick={vi.fn()} />)

    const button = screen.getByRole('button', { name: /close menu/i })
    expect(button).toBeInTheDocument()
    expect(button).toHaveAttribute('aria-expanded', 'true')
  })

  it('calls onClick when clicked', async () => {
    const handleClick = vi.fn()
    const { user } = render(<HamburgerButton isOpen={false} onClick={handleClick} />)

    await user.click(screen.getByRole('button'))

    expect(handleClick).toHaveBeenCalledTimes(1)
  })

  it('accepts custom aria-label', () => {
    render(<HamburgerButton isOpen={false} onClick={vi.fn()} ariaLabel="Custom label" />)

    expect(screen.getByRole('button', { name: /custom label/i })).toBeInTheDocument()
  })

  it('has proper accessibility attributes', () => {
    render(<HamburgerButton isOpen={false} onClick={vi.fn()} />)

    const button = screen.getByRole('button')
    expect(button).toHaveAttribute('type', 'button')
    expect(button).toHaveAttribute('aria-label')
    expect(button).toHaveAttribute('aria-expanded')
  })
})






