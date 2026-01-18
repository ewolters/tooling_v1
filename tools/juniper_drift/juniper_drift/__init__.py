"""
Juniper Drift - Detect architectural entropy over time.

Compares snapshots from juniper-audit, juniper-inv, and juniper-notes
to identify silent decay, trending issues, and architectural drift.

Key concepts:
- Snapshot: Point-in-time capture from audit/inv/notes
- DriftVector: A specific type of change being tracked
- DriftReport: Analysis of changes between snapshots
- DriftScore: Quantified measure of architectural health
"""

__version__ = "0.1.0"
