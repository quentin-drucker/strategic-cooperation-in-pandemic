"""Puts the vendored PAIndemic engine (../paindemic) and the repo root on sys.path so `import Game` and `import agents`
work. Import this before any PAIndemic module."""
import os
import sys

REPO = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'paindemic')
sys.path.insert(0, REPO)
sys.path.insert(0, os.path.join(REPO, '..'))
