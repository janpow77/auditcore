/* global window, document */
/* Einbau ohne Bauwerkzeug: alles kommt aus window.AuditcoreBookmarks. */
(() => {
  const { createBookmarks, createBrowserStore, mountBookmarkButton, mountBookmarkList, readLegacy } = window.AuditcoreBookmarks
  const offers = [
    { id: 'wohnung-101', kind: 'Wohnung', title: 'Drei Zimmer mit Balkon, Musterstadt', url: 'https://example.org/wohnung/101', source: 'Wohnungen Beispiel', deadline: '2027-03-15', details: [{ label: 'Zimmer', value: '3' }, { label: 'Fläche', value: '78 m²' }, { label: 'Warmmiete', value: '940 €' }] },
    { id: 'stelle-202', kind: 'Stelle', title: 'Sachbearbeitung Statistik (w/m/d)', url: 'https://example.org/stelle/202', source: 'Stellen Beispiel', deadline: '2027-01-31', details: [{ label: 'Arbeitgeber', value: 'Musteramt' }, { label: 'Umfang', value: 'Teilzeit, 30 Stunden' }] },
    { id: 'verfahren-303', kind: 'Verfahren', title: 'Einfamilienhaus, Aktenzeichen 0 K 303/00', url: 'https://example.org/verfahren/303', source: 'Verfahren Beispiel', deadline: '2020-02-10', details: [{ label: 'Aktenzeichen', value: '0 K 303/00' }, { label: 'Wert', value: '210.000 €' }] },
    { id: 'wohnung-104', kind: 'Wohnung', title: 'Zwei Zimmer ohne Frist, Beispielhausen', url: 'https://example.org/wohnung/104', source: 'Wohnungen Beispiel' },
  ]

  const bookmarks = createBookmarks({ app: 'beispiel', store: createBrowserStore({ app: 'beispiel' }) })
  for (const target of offers) {
    const item = document.createElement('li')
    const name = document.createElement('span')
    name.textContent = target.title
    const place = document.createElement('span')
    item.append(name, place)
    document.getElementById('offers').append(item)
    mountBookmarkButton(place, { bookmarks, target })
  }
  mountBookmarkList(document.getElementById('bookmarks'), { bookmarks })

  // Die Anwendung stellt fest, dass eine Quelle verschwunden ist; der Eintrag bleibt bestehen.
  document.getElementById('gone').addEventListener('click', () => bookmarks.markUnavailable('verfahren-303'))
  document.getElementById('back').addEventListener('click', () => bookmarks.markAvailable('verfahren-303'))

  // Ältere Liste: Die Anwendung liest sie selbst und rechnet um; der alte Bestand bleibt liegen.
  document.getElementById('legacy').addEventListener('click', async () => {
    const old = readLegacy('[{ "nr": 7, "name": "Alter Merkzettel: Garten, Beispielhausen", "link": "https://example.org/alt/7" }]')
    if (!old.ok) return
    const preview = bookmarks.previewLegacy(old.items, (item) => ({ id: `alt-${item.nr}`, title: item.name, url: item.link, source: 'Alte Merkliste' }))
    const result = await bookmarks.applyImport(preview, 'new')
    document.getElementById('legacy-result').textContent = `Übernommen: ${result.added}, schon vorhanden: ${preview.unchanged.length + preview.differing.length}, ausgelassen: ${preview.skipped.length}`
  })
})()
