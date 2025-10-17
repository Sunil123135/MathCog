"""
Decision layer: Build solve plans and choose strategies.
Routes between symbolic-first, numeric-first, and hybrid approaches.
"""

from typing import List
from .schemas.io_models import (
    PerceptionOutput, SolvePlan, DecisionOutput, UserPreferences, ProblemSpec
)


class DecisionLayer:
    """Handles planning and routing decisions for problem solving."""
    
    def __init__(self):
        self.allowed_tools = ['sympy_compute', 'numeric_check', 'plotter']
    
    async def plan(self, perception_output: PerceptionOutput) -> DecisionOutput:
        """Generate a solve plan based on problem and preferences."""
        
        problem = perception_output.problem
        preferences = perception_output.preferences
        
        # Determine strategy
        strategy = self._choose_strategy(problem, preferences)
        
        # Select required tools
        required_tools = self._select_tools(problem, preferences, strategy)
        
        # Define checks
        checks = self._define_checks(problem, preferences, strategy)
        
        # Generate rationale
        rationale = self._generate_rationale(problem, preferences, strategy, required_tools)
        
        plan = SolvePlan(
            strategy=strategy,
            required_tools=required_tools,
            checks=checks
        )
        
        return DecisionOutput(
            plan=plan,
            rationale=rationale
        )
    
    def _choose_strategy(self, problem: ProblemSpec, preferences: UserPreferences) -> str:
        """Choose the solving strategy based on problem type and complexity."""
        
        task_type = problem.task_type
        
        # Default to symbolic-first for most calculus problems
        if task_type in ['differentiate', 'integrate']:
            return 'symbolic-first'
        
        # Use hybrid for complex problems
        if task_type in ['limit', 'laplace', 'ode_solve']:
            return 'hybrid'
        
        # Check for special functions or complexity indicators
        expression = problem.expression_latex or ""
        if any(func in expression.lower() for func in ['sin', 'cos', 'tan', 'log', 'ln', 'exp', 'sqrt']):
            return 'hybrid'
        
        # Check for discontinuities or special cases
        if any(indicator in expression.lower() for indicator in ['abs', '|', 'piecewise', 'step']):
            return 'hybrid'
        
        # Default fallback
        return 'symbolic-first'
    
    def _select_tools(self, problem: ProblemSpec, preferences: UserPreferences, strategy: str) -> List[str]:
        """Select required tools based on problem and strategy."""
        
        tools = ['sympy_compute']  # Always need symbolic computation
        
        # Add numeric check based on strategy
        if strategy in ['numeric-first', 'hybrid']:
            tools.append('numeric_check')
        
        # Add plotter if requested or if bounds are provided
        if preferences.plot_preference or problem.bounds:
            tools.append('plotter')
        
        # Ensure tools are valid
        return [tool for tool in tools if tool in self.allowed_tools]
    
    def _define_checks(self, problem: ProblemSpec, preferences: UserPreferences, strategy: str) -> List[str]:
        """Define verification checks based on problem and strategy."""
        
        checks = ['self-verify-symbolic']  # Always verify symbolically
        
        # Add numeric spot check for hybrid and numeric-first strategies
        if strategy in ['numeric-first', 'hybrid']:
            checks.append('numeric-spot-check')
        
        # Add dimension check for physics problems
        if preferences.likes and any(topic in preferences.likes for topic in ['physics', 'engineering']):
            checks.append('dimension-check')
        
        # Add bounds check for definite integrals
        if problem.task_type == 'integrate' and problem.bounds:
            checks.append('bounds-check')
        
        # Add initial condition check for ODEs
        if problem.task_type == 'ode_solve' and problem.initial_conditions:
            checks.append('initial-condition-check')
        
        return checks
    
    def _generate_rationale(self, problem: ProblemSpec, preferences: UserPreferences, 
                          strategy: str, tools: List[str]) -> str:
        """Generate rationale for the chosen plan."""
        
        rationale_parts = []
        
        # Strategy rationale
        if strategy == 'symbolic-first':
            rationale_parts.append("Using symbolic-first approach for clean mathematical derivation")
        elif strategy == 'numeric-first':
            rationale_parts.append("Using numeric-first approach for complex or discontinuous functions")
        else:  # hybrid
            rationale_parts.append("Using hybrid approach combining symbolic derivation with numeric verification")
        
        # Tool rationale
        if 'sympy_compute' in tools:
            rationale_parts.append("sympy_compute for symbolic mathematics")
        
        if 'numeric_check' in tools:
            rationale_parts.append("numeric_check for verification")
        
        if 'plotter' in tools:
            if preferences.plot_preference:
                rationale_parts.append("plotter for visualization as requested")
            else:
                rationale_parts.append("plotter for bounds visualization")
        
        # Problem-specific rationale
        if problem.task_type == 'integrate' and problem.bounds:
            rationale_parts.append("definite integral requires bounds verification")
        
        if problem.task_type == 'ode_solve':
            rationale_parts.append("differential equation requires initial condition verification")
        
        return "; ".join(rationale_parts)
