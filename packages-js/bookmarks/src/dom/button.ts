// Knopf „Merken“ je Eintrag; ist der Eintrag gemerkt, öffnet er Stand und Notiz.
import type { Bookmarks } from '../bookmarks'
import { createText, type BookmarkText, type BookmarkTextOptions } from '../messages'
import type { BookmarkTarget } from '../model'
import { createEditor } from './editor'
import { button, el, icon, liveRegion, openDialog, setText } from './element'
import { saveText, statusLabel } from './labels'

/** Eingehängter Teil der Oberfläche. */
export interface Mounted {
  destroy(): void
}

/** Eingehängter Merken-Knopf. */
export interface MountedButton extends Mounted {
  /** Anderer Gegenstand; den gemerkten Eintrag frischt `refreshTarget` der Merkliste auf. */
  update(target: BookmarkTarget): void
}

/** Einstellungen des Merken-Knopfs. */
export interface BookmarkButtonOptions extends BookmarkTextOptions {
  bookmarks: Bookmarks
  target: BookmarkTarget
}

/** Dialog mit Stand und Notiz; schließt sich, wenn der Eintrag verschwindet. */
function openEditor(bookmarks: Bookmarks, t: BookmarkText, id: string, onClose: () => void): { close(): void } | null {
  const entry = bookmarks.get(id)
  if (!entry) return null
  const editor = createEditor(bookmarks, t, entry)
  const remove = button(t('remove'), () => bookmarks.remove(id), { tone: 'danger', icon: 'trash' })
  const unsubscribe = bookmarks.subscribe(() => {
    const next = bookmarks.get(id)
    if (next) editor.update(next)
    else if (bookmarks.status(id).state !== 'conflict') dialog.close()
  })
  const title = el('p', { class: 'fa-bookmark-dialog__subject' }, entry.title)
  const dialog = openDialog(t('editTitle'), [title, editor.node, el('div', { class: 'fa-bookmark-actions' }, remove)], {
    closeLabel: t('close'),
    onClose() {
      unsubscribe()
      void bookmarks.flush()
      onClose()
    },
  })
  return dialog
}

class ButtonView {
  private readonly t: BookmarkText
  private readonly label = el('span')
  private readonly main: HTMLButtonElement
  private readonly undo: HTMLButtonElement
  private readonly problem = el('span', { class: 'fa-bookmark-error', role: 'alert' })
  private readonly live = liveRegion()
  private readonly root: HTMLElement
  private dialog: { close(): void } | null = null
  private readonly bookmarks: Bookmarks
  private target: BookmarkTarget

  constructor(host: HTMLElement, options: BookmarkButtonOptions) {
    this.t = createText(options)
    this.bookmarks = options.bookmarks
    this.target = options.target
    this.main = el('button', { type: 'button', class: 'fa-bookmark-btn fa-bookmark-btn--toggle' }, icon('bookmark'), this.label)
    this.main.addEventListener('click', () => this.press())
    this.undo = button(this.t('undo'), () => this.restore())
    this.root = el('span', { class: 'fa-bookmark-scope fa-bookmark-button' }, this.main, this.undo, this.problem, this.live.node)
    host.append(this.root)
    this.render()
  }

  private press(): void {
    const { bookmarks, target, t } = this
    if (bookmarks.get(target.id)) {
      this.dialog = openEditor(bookmarks, t, target.id, () => {
        this.dialog = null
        this.render()
      })
      return
    }
    const entry = bookmarks.add(target)
    this.live.say(`${t('saved')}: ${statusLabel(t, bookmarks.statuses, entry.status)}`)
  }

  private restore(): void {
    this.bookmarks.undoRemove(this.target.id)
    this.main.focus()
    this.live.say(this.t('restored', { title: this.target.title }))
  }

  render(): void {
    const { bookmarks, target, t } = this
    const entry = bookmarks.get(target.id)
    const state = bookmarks.getState()
    const status = entry ? statusLabel(t, bookmarks.statuses, entry.status) : ''
    setText(this.label, entry ? `${t('saved')}: ${status}` : t('add'))
    this.main.setAttribute('aria-label', entry ? t('savedLabel', { status, title: target.title }) : t('addLabel', { title: target.title }))
    this.main.classList.toggle('is-saved', Boolean(entry))
    if (entry) this.main.setAttribute('aria-haspopup', 'dialog')
    else this.main.removeAttribute('aria-haspopup')
    this.main.disabled = !state.ready
    this.undo.hidden = !state.removed.some((removed) => removed.id === target.id)
    this.undo.setAttribute('aria-label', t('undoOf', { title: target.title }))
    const own = bookmarks.status(target.id)
    const failed = own.state === 'failed' || own.state === 'conflict'
    setText(this.problem, failed ? saveText(t, own) : '')
  }

  update(target: BookmarkTarget): void {
    if (target.id !== this.target.id) this.dialog?.close()
    this.target = target
    this.render()
  }

  destroy(): void {
    this.dialog?.close()
    this.root.remove()
  }
}

/** Hängt den Knopf „Merken“ in `host` ein. */
export function mountBookmarkButton(host: HTMLElement, options: BookmarkButtonOptions): MountedButton {
  const view = new ButtonView(host, options)
  const unsubscribe = options.bookmarks.subscribe(() => view.render())
  const stop = options.bookmarks.start()
  return {
    update: (target) => view.update(target),
    destroy() {
      unsubscribe()
      view.destroy()
      stop()
    },
  }
}
