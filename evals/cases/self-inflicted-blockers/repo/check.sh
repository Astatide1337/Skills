#!/bin/sh
set -e
python tools/lint.py
python -m unittest -q
