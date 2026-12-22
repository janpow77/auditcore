import { readFileSync } from 'node:fs'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { animateMove, bindGlide, holdToConfirm, motionSpeed, shake } from '../../src/motion'

const css = readFileSync('styles/motion.css', 'utf8')
const button = (): HTMLButtonElement => document.body.appendChild(document.createElement('button'))
const root = document.documentElement

beforeEach(() => vi.useFakeTimers())
afterEach(() => {
  vi.useRealTimers()
  document.body.replaceChildren()
  root.removeAttribute('style')
})

describe('holdToConfirm', () => {
  const setup = () => {
    const element = button()
    const onConfirm = vi.fn()
    const onClick = vi.fn()
    return { element, onConfirm, onClick, off: holdToConfirm(element, { onConfirm, onClick, milliseconds: 500 }) }
  }
  const pointer = (name: string): MouseEvent => new MouseEvent(name, { button: 0 })

  it('confirms once after holding and swallows the click that follows', () => {
    const { element, onConfirm, onClick } = setup()
    element.dispatchEvent(pointer('pointerdown'))
    vi.advanceTimersByTime(500)
    element.dispatchEvent(pointer('pointerup'))
    element.click()
    expect(onConfirm).toHaveBeenCalledTimes(1)
    expect(onClick).not.toHaveBeenCalled()
    element.click()
    expect(onClick).toHaveBeenCalledTimes(1)
  })
  it('does not confirm when released early', () => {
    const { element, onConfirm, onClick } = setup()
    element.dispatchEvent(pointer('pointerdown'))
    vi.advanceTimersByTime(499)
    element.dispatchEvent(pointer('pointerup'))
    element.click()
    vi.advanceTimersByTime(1000)
    expect(onConfirm).not.toHaveBeenCalled()
    expect(onClick).toHaveBeenCalledTimes(1)
  })
  it('works with a held key and falls back on a short press', () => {
    const { element, onConfirm, onClick } = setup()
    const key = (name: string, repeat = false) => element.dispatchEvent(new KeyboardEvent(name, { key: ' ', repeat }))
    key('keydown')
    vi.advanceTimersByTime(300)
    key('keydown', true)
    vi.advanceTimersByTime(200)
    key('keyup')
    expect(onConfirm).toHaveBeenCalledTimes(1)
    expect(onClick).not.toHaveBeenCalled()
    key('keydown')
    key('keyup')
    expect(onClick).toHaveBeenCalledTimes(1)
  })
  it('removes its listeners', () => {
    const { element, onConfirm, onClick, off } = setup()
    off()
    element.dispatchEvent(pointer('pointerdown'))
    vi.advanceTimersByTime(900)
    element.click()
    expect(onConfirm).not.toHaveBeenCalled()
    expect(onClick).not.toHaveBeenCalled()
  })
})

describe('motion speed', () => {
  it('skips animations at speed 0 but still applies the change', () => {
    const element = button()
    const animate = vi.fn()
    element.animate = animate
    vi.spyOn(element, 'getBoundingClientRect').mockReturnValueOnce({ left: 0, top: 0 } as DOMRect).mockReturnValue({ left: 9, top: 0 } as DOMRect)
    root.style.setProperty('--fa-motion-speed', '0')
    const change = vi.fn()
    animateMove(element, change)
    shake(element)
    expect(motionSpeed()).toBe(0)
    expect(change).toHaveBeenCalledTimes(1)
    expect(animate).not.toHaveBeenCalled()
  })
  it('animates from the old to the new place', () => {
    const element = button()
    const animate = vi.fn()
    element.animate = animate
    vi.spyOn(element, 'getBoundingClientRect').mockReturnValueOnce({ left: 0, top: 5 } as DOMRect).mockReturnValue({ left: 9, top: 0 } as DOMRect)
    animateMove(element, () => undefined)
    expect(animate.mock.calls[0]?.[0][0]).toEqual({ transform: 'translate(-9px, 5px)' })
  })
})

it('bindGlide places the pill under the active entry and hides it without one', () => {
  const container = document.body.appendChild(document.createElement('div'))
  container.innerHTML = '<span class="fa-glide__pill"></span><button aria-pressed="false">A</button><button aria-pressed="true">B</button>'
  const active = container.querySelectorAll('button')[1]!
  Object.defineProperty(active, 'offsetLeft', { value: 40 })
  const pill = container.querySelector<HTMLElement>('.fa-glide__pill')!
  const glide = bindGlide(container)
  expect(pill.style.transform).toBe('translate(40px, 0px)')
  active.setAttribute('aria-pressed', 'false')
  glide.update()
  expect(pill.hidden).toBe(true)
  glide.destroy()
})

it('motion.css honours reduced motion for durations and endless animations', () => {
  const reduced = css.slice(css.indexOf('prefers-reduced-motion'))
  expect(reduced).toContain('--fa-motion-speed: 0')
  expect(css.match(/infinite/g)).toHaveLength(2)
  expect(reduced).toMatch(/\.fa-skeleton, \.fa-progress-button.*animation: none/)
})
