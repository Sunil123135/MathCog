"""
Calculus Tutoring Agent - A cognitive AI system for solving calculus problems.

This package contains four cognitive layers:
- perception: Parse and understand user input
- memory: Manage user preferences and session history  
- decision: Plan solving strategies and route to tools
- action: Execute symbolic math, numeric verification, and plotting

The main entry point is main.py which orchestrates all layers.
"""

from .main import Orchestrator
from .perception import PerceptionLayer
from .memory import MemoryLayer
from .decision import DecisionLayer
from .action import ActionLayer

__version__ = "1.0.0"
__author__ = "Calculus Tutoring Agent Team"

__all__ = [
    "Orchestrator",
    "PerceptionLayer", 
    "MemoryLayer",
    "DecisionLayer",
    "ActionLayer"
]
