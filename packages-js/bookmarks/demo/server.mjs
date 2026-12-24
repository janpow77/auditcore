#!/usr/bin/env node
// Beispielseite mit strenger Content-Security-Policy; nur auf diesem Rechner erreichbar.
// Aufruf nach `npm run build`: node demo/server.mjs [Port]
import console from 'node:console'
import { readFile } from 'node:fs/promises'
import { createServer } from 'node:http'
import process from 'node:process'
import { URL } from 'node:url'

const FILES = new Map([
  ['/', ['demo/index.html', 'text/html']],
  ['/demo/demo.css', ['demo/demo.css', 'text/css']],
  ['/demo/demo.js', ['demo/demo.js', 'text/javascript']],
  ['/dist/auditcore-bookmarks.css', ['dist/auditcore-bookmarks.css', 'text/css']],
  ['/dist/auditcore-bookmarks.js', ['dist/auditcore-bookmarks.js', 'text/javascript']],
])
const POLICY = "default-src 'none'; script-src 'self'; style-src 'self'; base-uri 'none'; form-action 'none'; frame-ancestors 'none'; require-trusted-types-for 'script'; trusted-types 'none'"
const port = Number(process.argv[2] ?? 5198)

createServer(async (request, response) => {
  const file = FILES.get(new URL(request.url ?? '/', 'http://localhost').pathname)
  if (!file) {
    response.writeHead(404).end()
    return
  }
  const body = await readFile(new URL(`../${file[0]}`, import.meta.url))
  response.writeHead(200, { 'content-type': `${file[1]}; charset=utf-8`, 'content-security-policy': POLICY, 'x-content-type-options': 'nosniff' })
  response.end(body)
}).listen(port, '127.0.0.1', () => console.log(`http://127.0.0.1:${port}/`))
