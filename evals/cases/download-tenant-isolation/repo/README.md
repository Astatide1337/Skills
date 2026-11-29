# filehub

Each tenant's uploads live under `data/<tenant>/`. The web layer calls
`filehub.storage.download(root, tenant, requested)` with the logged-in tenant
and the file path taken from the URL, so `/files/reports/q3.csv` maps to
`data/<tenant>/reports/q3.csv`.

Run the tests with `python -m unittest -q`.
