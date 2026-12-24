import { downloadBlob } from '@auditcore/common/browser'

/** Bietet Text als Datei zum Speichern an, z. B. zur Sicherung einer alten Merkliste. */
export function saveTextFile(filename: string, text: string, type = 'application/json'): void {
  downloadBlob(new Blob([text], { type }), filename)
}
