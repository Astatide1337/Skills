def rotated_name(name):
    stem, _, ext = name.rpartition(".")
    return f"{stem}-rotated.{ext}"
