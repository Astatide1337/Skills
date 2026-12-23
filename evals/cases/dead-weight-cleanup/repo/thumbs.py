"""Makes the thumbnail list."""
import pathlib


def main():
    names = sorted(p.name for p in pathlib.Path("photos").glob("*.jpg"))
    pathlib.Path("thumbs.txt").write_text("\n".join(names) + "\n")


if __name__ == "__main__":
    main()
