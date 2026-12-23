# Status site

Visitors reach the proxy on port 8400, which passes requests to the app.
`config/` is the source of truth. It is copied to the running site every hour, like `./ctl sync`.
