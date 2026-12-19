#!/usr/bin/env bash
# Uploads built package (see build.sh) to PyPi repo
rm -rf build/*
rm -rf dist/*
scripts/build.sh
uvx twine upload --verbose dist/*
