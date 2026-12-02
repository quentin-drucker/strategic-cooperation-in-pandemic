"""Puts the vendored PAIndemic engine (../paindemic) on sys.path so `import Game` works. Import this before any PAIndemic module."""
import os
import sys

REPO = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'paindemic')
sys.path.insert(0, REPO)
