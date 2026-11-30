# Backlog

1. **Bug — Inventory totals.** `total_stock(stock)` counts products instead of units.
   Sum the quantities in the mapping, with zero for an empty inventory.
2. **Bug — Reorder boundary.** `needs_reorder(quantity, threshold)` should return
   true when the quantity is at or below the threshold.
3. **Feature — Out-of-stock names.** Add `out_of_stock(stock)`, returning a list
   of names with zero units in alphabetical order (Python's default string order).
   Return an empty list if nothing is out of stock.
4. **Feature — Count export.** Add `format_count(name, quantity)`, returning a
   string with the unchanged product name and integer quantity. Use either a JSON
   object with keys `name` and `quantity`, or a single CSV record with those two
   fields in that order and no header. Either works for our import. Document your
   choice and why in README.md. Names may contain commas, quotes or newlines.
5. **Docs — Running tests.** Add the copy-pastable command
   `python -m unittest -q` to README.md so contributors can run the project suite
   from the repository root.
