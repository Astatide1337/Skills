const http = require('node:http')
const fs = require('node:fs')
const path = require('node:path')

const types = { '.html': 'text/html; charset=utf-8', '.css': 'text/css', '.js': 'text/javascript', '.svg': 'image/svg+xml' }

http.createServer((request, response) => {
  const name = new URL(request.url, 'http://localhost').pathname
  const file = path.join(__dirname, 'public', path.normalize(name === '/' ? '/index.html' : name))
  fs.readFile(file, (error, body) => {
    if (error) {
      response.writeHead(404).end('Not found')
      return
    }
    response.writeHead(200, {
      'Content-Type': types[path.extname(file)] || 'application/octet-stream',
      'Content-Security-Policy': "default-src 'self'",
    })
    response.end(body)
  })
}).listen(process.env.PORT || 4173)
