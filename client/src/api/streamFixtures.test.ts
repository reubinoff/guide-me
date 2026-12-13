import { describe, expect, it } from 'vitest'
import { IncompleteGuideStreamError } from './placesApi'

describe('stream fixtures', () => {
  it('exposes IncompleteGuideStreamError for premature EOF handling', () => {
    const err = new IncompleteGuideStreamError()
    expect(err.name).toBe('IncompleteGuideStreamError')
  })

  it('parses framed snapshots into the final markdown text', () => {
    const lines = [
      '{"type":"snapshot","text":"Hello"}',
      '{"type":"snapshot","text":"Hello world"}',
      '{"type":"complete","text":"Hello world"}',
    ]
    let latest = ''
    let completed = false
    for (const line of lines) {
      const event = JSON.parse(line) as { type: string; text?: string }
      if (event.type === 'snapshot' || event.type === 'complete') {
        latest = event.text ?? latest
      }
      if (event.type === 'complete') {
        completed = true
      }
    }
    expect(completed).toBe(true)
    expect(latest).toBe('Hello world')
  })
})
