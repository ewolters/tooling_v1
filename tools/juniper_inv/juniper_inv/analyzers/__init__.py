"""
Analyzers for comparing and examining inventories.
"""

from .diff import InventoryDiffer
from .stats import InventoryStats

__all__ = ["InventoryDiffer", "InventoryStats"]
