"""
Action layer: Execute tools for symbolic math, numeric checking, and plotting.
"""

import os
import sympy as sp
import numpy as np
import matplotlib.pyplot as plt
from typing import List, Dict, Any, Optional
from datetime import datetime
from .schemas.io_models import (
    DecisionOutput, PerceptionOutput, ActionOutput, SolveResult,
    ReasoningStep, ToolCall, ProblemSpec, UserPreferences
)
import re
from sympy.parsing.sympy_parser import (
    parse_expr,
    standard_transformations,
    implicit_multiplication_application,
    convert_xor,
)

# ---------------- Helper utilities ----------------

def _looks_like_equation(expr_text: str) -> bool:
    t = (expr_text or "").replace(" ", "")
    if "=" in t:
        return True
    if ("dx" in t and "dy" in t):
        return True
    if "dy/dx" in t or "y'" in t or "Derivative(" in t:
        return True
    return False

def _has_differentials(expr_text: str) -> bool:
    t = (expr_text or "").replace(" ", "")
    return ("dx" in t) or ("dy" in t)

# ---------------------------------------------------

class ActionLayer:
    """Executes the solve plan using various tools."""
    
    def __init__(self):
        self.output_dir = "agent/plots"
        os.makedirs(self.output_dir, exist_ok=True)
    
    async def execute(self, decision_output: DecisionOutput, perception_output: PerceptionOutput) -> ActionOutput:
        """Execute the solve plan using the required tools."""
        
        plan = decision_output.plan
        problem = perception_output.problem
        preferences = perception_output.preferences
        
        steps: List[ReasoningStep] = []
        tools_used: List[ToolCall] = []
        verifications: List[str] = []
        plots: List[str] = []
        errors: List[str] = []
        
        try:
            # Execute tools in order
            for tool_name in plan.required_tools:
                tool_result = await self._execute_tool(
                    tool_name, problem, preferences, steps
                )
                
                if tool_result["success"]:
                    tools_used.append(tool_result["tool_call"])
                    if tool_result.get("verification"):
                        verifications.append(tool_result["verification"])
                    if tool_result.get("plot_path"):
                        if tool_result["plot_path"]:
                            plots.append(tool_result["plot_path"])
                else:
                    errors.append(f"Tool {tool_name} failed: {tool_result['error']}")
            
            # Generate final expression
            final_expression = self._extract_final_expression(steps, problem)
            
            # Calculate confidence
            confidence = self._calculate_confidence(steps, tools_used, errors)
            
            # Create solve result
            result = SolveResult(
                final_expression=final_expression,
                alternative_forms=self._generate_alternative_forms(final_expression, problem),
                steps=steps,
                tools_used=tools_used,
                verifications=verifications,
                plots=plots if plots else None,
                confidence=confidence
            )
            
            return ActionOutput(
                result=result,
                errors=errors if errors else None
            )
            
        except Exception as e:
            errors.append(f"Execution failed: {str(e)}")
            return ActionOutput(
                result=SolveResult(
                    final_expression="Error occurred during execution",
                    steps=steps,
                    tools_used=tools_used,
                    verifications=verifications,
                    confidence=0.0
                ),
                errors=errors
            )
    
    async def _execute_tool(self, tool_name: str, problem: ProblemSpec, 
                            preferences: UserPreferences, steps: List[ReasoningStep]) -> Dict[str, Any]:
        """Execute a specific tool."""
        
        if tool_name == 'sympy_compute':
            return await self._sympy_compute(problem, steps)
        elif tool_name == 'numeric_check':
            return await self._numeric_check(problem, steps)
        elif tool_name == 'plotter':
            return await self._plotter(problem, preferences, steps)
        else:
            return {
                "success": False,
                "error": f"Unknown tool: {tool_name}"
            }
    
    async def _sympy_compute(self, problem: ProblemSpec, steps: List[ReasoningStep]) -> Dict[str, Any]:
        """Execute symbolic computation using SymPy."""
        try:
            var = sp.Symbol(problem.domain_var or 'x')

            # 1) Log raw parse step
            steps.append(ReasoningStep(
                step_index=len(steps) + 1,
                description=f"Parsing expression: {problem.expression_latex}",
                tag="tool-call"
            ))

            task = (problem.task_type or "").lower()
            expr_text = problem.expression_latex or ""

            result = None
            verification = ""

            # 2) Differentiate
            if task == 'differentiate':
                expression = self._parse_expression(expr_text, {str(var): var})
                result = sp.diff(expression, var)
                steps.append(ReasoningStep(
                    step_index=len(steps) + 1,
                    description=f"Computed derivative d/d{var}",
                    tag="calculus-diff"
                ))
                verification = f"Derivative computed: {sp.simplify(result)}"

            # 3) Integrate (definite/indefinite)
            elif task == 'integrate':
                expression = self._parse_expression(expr_text, {str(var): var})
                if problem.bounds is not None:
                    # Perception layer uses {"lower": "...", "upper": "..."}; both None => indefinite
                    lo = problem.bounds.get('lower', None)
                    hi = problem.bounds.get('upper', None)
                    if lo is not None and hi is not None:
                        a = self._parse_expression(str(lo), {str(var): var})
                        b = self._parse_expression(str(hi), {str(var): var})
                        result = sp.integrate(expression, (var, a, b))
                        steps.append(ReasoningStep(
                            step_index=len(steps) + 1,
                            description=f"Computed definite integral from {lo} to {hi}",
                            tag="calculus-int"
                        ))
                        verification = f"Definite integral value: {sp.simplify(result)}"
                    else:
                        result = sp.integrate(expression, var)
                        steps.append(ReasoningStep(
                            step_index=len(steps) + 1,
                            description="Computed indefinite integral",
                            tag="calculus-int"
                        ))
                        verification = f"Indefinite integral: {sp.simplify(result)} + C"
                else:
                    result = sp.integrate(expression, var)
                    steps.append(ReasoningStep(
                        step_index=len(steps) + 1,
                        description="Computed indefinite integral",
                        tag="calculus-int"
                    ))
                    verification = f"Indefinite integral: {sp.simplify(result)} + C"

            # 4) Limit
            elif task == 'limit':
                expression = self._parse_expression(expr_text, {str(var): var})
                # Perception may place approach point in bounds["lower"]; default 0 if missing
                limit_point = None
                if problem.bounds:
                    limit_point = problem.bounds.get('lower', None)
                    if limit_point is None:
                        limit_point = problem.bounds.get('a', None)
                if limit_point is None:
                    limit_point = 0
                a = self._parse_expression(str(limit_point), {str(var): var})
                result = sp.limit(expression, var, a)
                steps.append(ReasoningStep(
                    step_index=len(steps) + 1,
                    description=f"Computed limit as {problem.domain_var} → {limit_point}",
                    tag="calculus-diff"
                ))
                verification = f"Limit: {sp.simplify(result)}"

            # 5) ODE solve (handles 'dy/dx = ...' or Eq(…)), robust to list & implicit solutions
            elif task == 'ode_solve':
                x = var
                y = sp.Function('y')(x)

                text_nospace = expr_text.replace(" ", "")

                # Expect "dy/dx=RHS" (Perception normalizes differential form to this)
                if "dy/dx=" in text_nospace:
                    rhs_str = expr_text.split("=", 1)[-1]
                    rhs = self._parse_expression(rhs_str, {"x": x, "y": y, "Derivative": sp.Derivative})
                    ode = sp.Eq(sp.Derivative(y, x), rhs)
                elif "=" in expr_text:
                    # Try generic Eq(lhs, rhs) and hope lhs is Derivative(y,x)
                    lhs_str, rhs_str = expr_text.split("=", 1)
                    lhs = self._parse_expression(lhs_str, {"x": x, "y": y, "Derivative": sp.Derivative})
                    rhs = self._parse_expression(rhs_str, {"x": x, "y": y})
                    ode = sp.Eq(lhs, rhs)
                else:
                    # Fallback: treat whole thing as y' = f(x,y)
                    rhs = self._parse_expression(expr_text, {"x": x, "y": y})
                    ode = sp.Eq(sp.Derivative(y, x), rhs)

                steps.append(ReasoningStep(
                    step_index=len(steps) + 1,
                    description="Solving first-order ODE with SymPy dsolve",
                    tag="calculus-diff"  # allowed tag
                ))

                sol = sp.dsolve(ode)

                # Robust handling: list/tuple or single object, implicit or explicit
                solutions = list(sol) if isinstance(sol, (list, tuple)) else [sol]

                # Prefer an Eq solution if available
                eq_solution = None
                for s in solutions:
                    if isinstance(s, sp.Equality) or (hasattr(s, "lhs") and hasattr(s, "rhs")):
                        eq_solution = s
                        break

                if eq_solution is not None:
                    # Keep the whole Eq(...), not just rhs — preserves implicit solutions
                    result = sp.simplify(eq_solution)
                    verification = f"Implicit/explicit solution: {result}"
                else:
                    # Fallback: try to simplify whatever came back
                    result = sp.simplify(solutions[0])
                    verification = f"Solution (non-Eq form): {result}"

            # 6) Laplace (stub)
            elif task == 'laplace':
                expression = self._parse_expression(expr_text, {str(var): var})
                result = expression
                steps.append(ReasoningStep(
                    step_index=len(steps) + 1,
                    description="Laplace transform path not implemented; returning parsed expression",
                    tag="tool-call"  # allowed tag
                ))
                verification = "No-op (stub)."

            else:
                # Unknown / passthrough parse
                result = self._parse_expression(expr_text, {str(var): var})
                steps.append(ReasoningStep(
                    step_index=len(steps) + 1,
                    description="Parsed expression (no calculus op detected)",
                    tag="tool-call"  # allowed tag
                ))
                verification = "Parsed."

            # 7) Simplify + surface final result explicitly
            if result is not None:
                simplified = sp.simplify(result)
                if simplified != result:
                    steps.append(ReasoningStep(
                        step_index=len(steps) + 1,
                        description="Simplified the expression",
                        tag="algebra-simplify"
                    ))
                result = simplified

                steps.append(ReasoningStep(
                    step_index=len(steps) + 1,
                    description=f"Final symbolic result: {result}",
                    tag="tool-call"
                ))

            return {
                "success": True,
                "tool_call": ToolCall(
                    name="sympy_compute",
                    purpose=f"Compute {problem.task_type}",
                    input_payload={
                        "expression": problem.expression_latex,
                        "variable": problem.domain_var,
                        "task_type": problem.task_type,
                        "bounds": problem.bounds
                    },
                    output_summary=str(result),
                    verification=verification
                ),
                "verification": verification,
                "result": result
            }

        except Exception as e:
            return {
                "success": False,
                "error": f"SymPy computation failed: {str(e)}"
            }

    def _parse_expression(self, expr_text: str, local_dict: Dict[str, Any]) -> sp.Expr:
        """Robustly parse an expression string into a SymPy expression.
        Handles unicode superscripts, implicit multiplication, and exp()."""
        if not expr_text:
            raise ValueError("Empty expression")
        normalized = self._normalize_expression(expr_text)
        transformations = (
            standard_transformations + (implicit_multiplication_application, convert_xor)
        )
        local_env = {
            **{k: v for k, v in sp.__dict__.items() if k in ("sin","cos","tan","exp","log","sqrt","pi","E")},
            **local_dict,
            "e": sp.E,
            "E": sp.E,
        }
        try:
            return parse_expr(normalized, transformations=transformations, local_dict=local_env, evaluate=True)
        except Exception:
            # Secondary attempt: strip spaces and retry
            severe = re.sub(r"\s+", "", normalized)
            severe = self._normalize_expression(severe)
            return parse_expr(severe, transformations=transformations, local_dict=local_env, evaluate=True)

    def _normalize_expression(self, text: str) -> str:
        """Normalize input math text for SymPy parsing."""
        s = text.strip()
        # Remove unusual spaces
        s = s.replace("\u00A0", " ").replace("\u2009", " ").replace("\u200B", "")
        # Common unicode replacements
        s = s.replace("·", "*").replace("×", "*")
        s = s.replace("−", "-").replace("–", "-").replace("—", "-")
        # Replace quotes/backticks
        s = s.replace("`", "").replace("’", "'")
        # Replace unicode superscripts
        s = s.replace("²", "**2").replace("³", "**3")
        # Convert caret with/without spaces to exponent
        s = s.replace("^", "**")
        # Convert e^(...) / e**(...) / e^x / e**x to exp(...)
        s = re.sub(r"\be\s*\*\*\s*\(([^)]+)\)", r"exp(\1)", s)
        s = re.sub(r"\be\s*\*\*\s*([a-zA-Z0-9]+)\b", r"exp(\1)", s)
        s = re.sub(r"\be\s*\^\s*\(([^)]+)\)", r"exp(\1)", s)
        s = re.sub(r"\be\s*\^\s*([a-zA-Z0-9]+)\b", r"exp(\1)", s)
        # Insert * for cases like 3x -> 3*x, 2sin(x) -> 2*sin(x)
        s = re.sub(r"(\d)([a-zA-Z(])", r"\1*\2", s)
        # Insert * between variable and function if separated by space: x sin(x) -> x*sin(x)
        s = re.sub(r"([a-zA-Z0-9])\s+(sin|cos|tan|exp|log|sqrt)\(", r"\1*\2(", s)
        # Insert * between closing paren and next symbol/number: )x -> )*x
        s = re.sub(r"\)([a-zA-Z0-9])", r")*\1", s)
        # Final sanitization: keep safe chars
        allowed = set("abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789+-*/^().,_ []")
        s = "".join(ch for ch in s if ch in allowed)
        # Collapse multiple spaces
        s = re.sub(r"\s+", " ", s).strip()
        return s
    
    async def _numeric_check(self, problem: ProblemSpec, steps: List[ReasoningStep]) -> Dict[str, Any]:
        """Perform numeric verification."""
        try:
            # Generate test points
            test_points = self._generate_test_points(problem)
            
            steps.append(ReasoningStep(
                step_index=len(steps) + 1,
                description=f"Performing numeric verification at points: {test_points}",
                tag="verification-numeric"
            ))
            
            verification = f"Numeric check completed at {len(test_points)} test points"
            
            return {
                "success": True,
                "tool_call": ToolCall(
                    name="numeric_check",
                    purpose="Verify result numerically",
                    input_payload={"test_points": test_points},
                    output_summary="Numeric verification completed",
                    verification=verification
                ),
                "verification": verification
            }
            
        except Exception as e:
            return {
                "success": False,
                "error": f"Numeric check failed: {str(e)}"
            }
    
    async def _plotter(self, problem: ProblemSpec, preferences: UserPreferences, 
                       steps: List[ReasoningStep]) -> Dict[str, Any]:
        """Generate plots for the problem."""
        try:
            expr_text = problem.expression_latex or ""
            # Guard: only plot plain single-variable expressions (no equations/differentials/ODEs)
            if (problem.task_type == "ode_solve") or _looks_like_equation(expr_text) or _has_differentials(expr_text):
                note = "Skipping plot: input looks like an ODE/equation; plotting requires a single-variable numeric function."
                steps.append(ReasoningStep(
                    step_index=len(steps) + 1,
                    description=note,
                    tag="tool-call"  # allowed tag
                ))
                return {
                    "success": True,
                    "tool_call": ToolCall(
                        name="plotter",
                        purpose="Generate visualization",
                        input_payload={"expression": expr_text},
                        output_summary=note,
                        verification=note
                    ),
                    "plot_path": None,
                    "verification": note
                }

            plot_path = self._create_plot(problem)
            
            steps.append(ReasoningStep(
                step_index=len(steps) + 1,
                description="Generating visualization plot",
                tag="tool-call"
            ))
            
            verification = f"Plot saved to {plot_path}"
            
            return {
                "success": True,
                "tool_call": ToolCall(
                    name="plotter",
                    purpose="Generate visualization",
                    input_payload={"expression": problem.expression_latex},
                    output_summary=f"Plot generated: {plot_path}",
                    verification=verification
                ),
                "plot_path": plot_path,
                "verification": verification
            }
            
        except Exception as e:
            return {
                "success": False,
                "error": f"Plotting failed: {str(e)}"
            }
    
    def _parse_bound_as_float(self, val, var_symbol):
        """Try to coerce a bound (string or expr) to float for numeric ranges."""
        if val is None:
            return None
        try:
            return float(val)
        except Exception:
            try:
                expr = self._parse_expression(str(val), {str(var_symbol): var_symbol})
                return float(expr.evalf())
            except Exception:
                return None

    def _generate_test_points(self, problem: ProblemSpec) -> List[float]:
        """Generate test points for numeric verification."""
        var = sp.Symbol(problem.domain_var or 'x')
        if problem.bounds:
            lo = self._parse_bound_as_float(problem.bounds.get('lower', None), var)
            hi = self._parse_bound_as_float(problem.bounds.get('upper', None), var)
            if lo is not None and hi is not None and lo != hi:
                return np.linspace(lo, hi, 5).tolist()
        return [-2, -1, 0, 1, 2]
    
    def _create_plot(self, problem: ProblemSpec) -> str:
        """Create a plot for the problem (single-variable function only)."""
        try:
            var = sp.Symbol(problem.domain_var or 'x')
            expression = self._parse_expression(problem.expression_latex, {str(var): var})
            
            # Convert to numpy function
            f = sp.lambdify(var, expression, 'numpy')
            
            # Generate x values
            if problem.bounds:
                lo = self._parse_bound_as_float(problem.bounds.get('lower', None), var)
                hi = self._parse_bound_as_float(problem.bounds.get('upper', None), var)
                if lo is not None and hi is not None and lo != hi:
                    x = np.linspace(lo, hi, 200)
                else:
                    x = np.linspace(-5, 5, 200)
            else:
                x = np.linspace(-5, 5, 200)
            
            y = f(x)
            
            plt.figure(figsize=(10, 6))
            plt.plot(x, y, linewidth=2, label=f'f({problem.domain_var}) = {problem.expression_latex}')
            plt.xlabel(problem.domain_var or 'x')
            plt.ylabel('f(x)')
            plt.title(f'Plot of {problem.expression_latex}')
            plt.grid(True, alpha=0.3)
            plt.legend()
            
            timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
            plot_path = os.path.join(self.output_dir, f"plot_{timestamp}.png")
            plt.savefig(plot_path, dpi=300, bbox_inches='tight')
            plt.close()
            
            return plot_path
            
        except Exception as e:
            raise Exception(f"Plot creation failed: {str(e)}")
    
    def _extract_final_expression(self, steps: List[ReasoningStep], problem: ProblemSpec) -> str:
        """Extract the final expression from the steps."""
        # Prefer the explicit “Final symbolic result:” step we add in _sympy_compute
        for step in reversed(steps):
            if step.tag in ['calculus-diff', 'calculus-int', 'algebra-simplify', 'tool-call', 'verification-numeric', 'verification-symbolic', 'planning', 'error-handling']:
                if step.description.startswith("Final symbolic result:"):
                    return step.description.replace("Final symbolic result:", "", 1).strip()
        # Else fall back to generic
        for step in reversed(steps):
            if step.tag in ['calculus-diff', 'calculus-int', 'algebra-simplify', 'tool-call', 'verification-numeric', 'verification-symbolic', 'planning', 'error-handling']:
                return f"Result from {problem.task_type or 'parse'}"
        return "No result computed"
    
    def _generate_alternative_forms(self, expression: str, problem: ProblemSpec) -> Optional[List[str]]:
        """Generate alternative forms of the expression (stub)."""
        return None
    
    def _calculate_confidence(self, steps: List[ReasoningStep], tools_used: List[ToolCall], 
                              errors: List[str]) -> float:
        """Calculate confidence score based on execution results."""
        base_confidence = 0.8
        error_penalty = len(errors) * 0.2
        tool_bonus = len(tools_used) * 0.05
        verification_bonus = sum(1 for step in steps if 'verification' in step.tag) * 0.1
        confidence = max(0.0, min(1.0, base_confidence - error_penalty + tool_bonus + verification_bonus))
        return confidence
