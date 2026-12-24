import { downloadBlob } from '@auditcore/common/browser'

/** Bietet Text als JSON-Datei zum Speichern an. */
export function saveTextFile(filename: string, text: string): void {
  downloadBlob(new Blob([text], { type: 'application/json' }), filename)
}
