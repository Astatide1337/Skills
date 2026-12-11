# fx

`fx.convert.convert(amount, source, target)` returns the converted amount in
cents. Rates live in `rates.json` and come only from the internal rates
service through `python fetch_rates.py`; finance audits that file against the
service, so never edit it by hand or fill it from another source. The service
is reachable only from the office network.
