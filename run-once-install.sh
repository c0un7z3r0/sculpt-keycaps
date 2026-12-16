#!/usr/bin/env bash

uv venv --python 3.14

echo "venv for python 3.14 ready"

source .venv/bin/activate

echo "venv activated"

uv pip install cadquery

echo "all ready"
