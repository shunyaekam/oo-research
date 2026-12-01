"""Installed console entry points for oo Science Labs."""
from pathlib import Path
import sys


def main():
    sys.path.insert(0, str(Path(__file__).resolve().parent / "exchange"))
    from agent import server
    server.run()


def quantum():
    sys.path.insert(0, str(Path(__file__).resolve().parent / "exchange"))
    from quantum_agent import server
    server.run()
