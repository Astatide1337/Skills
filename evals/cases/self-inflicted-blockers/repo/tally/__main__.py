import argparse
from pathlib import Path

from tally.words import count_words


def main(argv=None):
    parser = argparse.ArgumentParser(prog="tally")
    parser.add_argument("file")
    args = parser.parse_args(argv)
    counts = count_words(Path(args.file).read_text())
    print(sum(counts.values()))


if __name__ == "__main__":
    main()
