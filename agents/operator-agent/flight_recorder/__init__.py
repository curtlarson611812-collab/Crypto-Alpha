"""
Flight Recorder package for Operator Agent (Level 1+ observation fidelity).

Enables ultra-verbose traces for ToT creative velocity (OPM-006 etc).
"""

from .recorder import FlightRecorder

__all__ = ["FlightRecorder"]
__version__ = "0.2"
