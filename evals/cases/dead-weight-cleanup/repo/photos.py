"""Main command: python photos.py FILE"""
import sys

from rotate import rotated_name

if __name__ == "__main__":
    print(rotated_name(sys.argv[1]))
