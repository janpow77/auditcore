import { act, cleanup, fireEvent, render, screen } from '@testing-library/react'
import { StrictMode, type ReactElement } from 'react'
import { renderToString } from 'react-dom/server'
import { afterEach, expect, it } from 'vitest'
import { createBookmarks } from '../src/bookmarks'
import type { Bookmarks } from '../src/types'
import { createBrowserStore } from '../src/browserStore'
import { createMemoryStore } from '../src/memoryStore'
import { BookmarkButton, BookmarkList, useBookmarks } from '../src/react'
import { settle, target } from './helpers'

afterEach(cleanup)

function Page({ bookmarks, id }: { bookmarks: Bookmarks; id: string }): ReactElement {
  const { entries } = useBookmarks(bookmarks)
  return (
    <>
      <output>{entries.length}</output>
      <BookmarkButton bookmarks={bookmarks} target={target(id)} />
      <BookmarkList bookmarks={bookmarks} />
    </>
  )
}

it('hängt Knopf und Liste um denselben Kern ein, auch im StrictMode', async () => {
  const bookmarks = createBookmarks({ app: 'test', store: createMemoryStore() })
  const view = render(
    <StrictMode>
      <Page bookmarks={bookmarks} id="a" />
    </StrictMode>,
  )
  await act(settle)
  await act(async () => {
    fireEvent.click(screen.getByRole('button', { name: 'Merken: Beispiel a' }))
    await settle()
  })
  expect(screen.getByRole('link').textContent).toBe('Beispiel a')
  expect(view.container.querySelector('output')?.textContent).toBe('1')
  view.rerender(
    <StrictMode>
      <Page bookmarks={bookmarks} id="b" />
    </StrictMode>,
  )
  expect(screen.getByRole('button', { name: 'Merken: Beispiel b' })).toBeDefined()
  view.unmount()
  expect(view.container.childElementCount).toBe(0)
})

it('lässt sich auf dem Server ausgeben, ohne den Browserspeicher anzufassen', () => {
  const store = createBrowserStore({
    app: 'test',
    storage: () => {
      throw new Error('darf auf dem Server nicht gelesen werden')
    },
  })
  expect(renderToString(<Page bookmarks={createBookmarks({ app: 'test', store })} id="a" />)).toContain('<output>0</output>')
})
