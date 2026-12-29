# Creator / Credit: Raj (@raj_dev_01) — https://t.me/raj_dev_01
"""Database layer package (submodules import Motor/PyMongo only when needed)."""

from database.collections import ALL_COLLECTIONS, Collections

__all__ = [
    "ALL_COLLECTIONS",
    "Collections",
]
