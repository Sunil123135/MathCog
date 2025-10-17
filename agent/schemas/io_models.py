"""
Pydantic models for input/output contracts between cognitive layers.
"""

from typing import Literal, Optional, List, Dict, Any
from pydantic import BaseModel


class UserPreferences(BaseModel):
    """User preferences collected during intake and used throughout the session."""
    name: Optional[str] = None
    location: Optional[str] = None
    likes: Optional[List[str]] = None
    favorite_topics: Optional[List[str]] = None
    calculus_focus: Optional[Literal['differentiation','integration','limits','laplace','mixed']] = None
    plot_preference: Optional[bool] = None


class ProblemSpec(BaseModel):
    """Structured representation of the calculus problem to be solved."""
    raw_text: str
    task_type: Optional[Literal['differentiate','integrate','limit','ode_solve','laplace']] = None
    expression_latex: Optional[str] = None
    domain_var: Optional[str] = None
    bounds: Optional[Dict[str, Any]] = None
    initial_conditions: Optional[Dict[str, Any]] = None


class ReasoningStep(BaseModel):
    """Individual step in the problem-solving process."""
    step_index: int
    description: str
    tag: Literal['calculus-diff','calculus-int','algebra-simplify','verification-numeric','verification-symbolic','tool-call','planning','error-handling']


class ToolCall(BaseModel):
    """Record of a tool execution with inputs and outputs."""
    name: Literal['sympy_compute','numeric_check','plotter']
    purpose: str
    input_payload: Dict[str, Any]
    output_summary: str
    verification: str


class SolvePlan(BaseModel):
    """Strategy and tools required to solve the problem."""
    strategy: Literal['symbolic-first','numeric-first','hybrid']
    required_tools: List[str]
    checks: List[str]


class SolveResult(BaseModel):
    """Final result of the problem-solving process."""
    final_expression: str
    alternative_forms: Optional[List[str]] = None
    steps: List[ReasoningStep]
    tools_used: List[ToolCall]
    verifications: List[str]
    plots: Optional[List[str]] = None
    confidence: float


# Orchestrator Messages

class PreferenceIntakeRequest(BaseModel):
    """Empty request to start preference collection."""
    pass


class PreferenceIntakeResponse(BaseModel):
    """Response containing collected user preferences."""
    preferences: UserPreferences
    notes: Optional[str] = None


class PerceptionOutput(BaseModel):
    """Output from the perception layer."""
    preferences: UserPreferences
    problem: ProblemSpec
    notes: Optional[str] = None


class DecisionOutput(BaseModel):
    """Output from the decision layer."""
    plan: SolvePlan
    rationale: str


class ActionOutput(BaseModel):
    """Output from the action layer."""
    result: SolveResult
    errors: Optional[List[str]] = None
