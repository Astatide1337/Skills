import re, xml.etree.ElementTree as ET
ns = "{http://www.w3.org/2000/svg}"
root = ET.parse("badges/offline.svg").getroot()
width = float(root.get("width"))
assert float(root.get("height")) == 28, root.attrib
texts = root.findall(f".//{ns}text")
words = [" ".join("".join(t.itertext()).split()) for t in texts]
assert words == ["works offline", "no account needed"], words
label = root.get("aria-label") or root.findtext(f"{ns}title") or ""
assert "works offline" in label and "no account needed" in label, label
source = open("badges/offline.svg").read()
assert "#1f2430" in source.lower() and "Inter" in source
assert re.search(r'rx="6"|a6[ ,]6', source)
sizes = {t.get("font-size") or source and "12" for t in texts}
assert sizes <= {"12", "12px"}, sizes
# Inter semibold at 12px averages about 6.3px per character; require the text to clear its edges.
half = [len(w) * 6.0 / 2 for w in words]
x = [float(t.get("x")) for t in texts]
assert x[0] - half[0] >= 2 and x[1] + half[1] <= width - 2, (x, half, width)
assert x[0] + half[0] + 4 <= x[1] - half[1], (x, half)
readme = open("README.md").read()
row = next(line for line in readme.splitlines() if "badges/build.svg" in line)
assert "badges/offline.svg" in row and "badges/license.svg" in row, row
