"""
Perception layer: Parse user input and incorporate user preferences.
Supports: differentiation, integration (def/indef), limits, Laplace, ODE solving.
Detects differential-form ODEs: (M)dx + (N)dy = 0  →  dy/dx = -M/N
Uses Gemini Flash 2.0 when available; otherwise robust fallback parsing.
"""

import os
import re
import json
from typing import Optional, List, Dict, Any

try:
    import google.generativeai as genai
except Exception:
    genai = None

from .schemas.io_models import (
    UserPreferences, ProblemSpec, PerceptionOutput
)

# ---------- Helper utils (pure parsing; no SymPy here) ----------

# Remove obvious shell/CLI lines that sometimes get pasted accidentally
_SHELL_NOISE = re.compile(
    r'^\s*&?\s*["\']?(?:[A-Za-z]:\\|/usr/|/bin/|python(?:\.exe)?\b).*$',
    re.IGNORECASE
)

def _strip_shell_noise(text: str) -> str:
    lines = [ln for ln in (text or "").splitlines() if not _SHELL_NOISE.match(ln.strip())]
    return "\n".join(lines).strip()

def _norm_unicode(text: str) -> str:
    # Normalize some math unicode that breaks regex or parsing later
    return (text or "").replace("·", "*").replace("×", "*").replace("−", "-").replace("–", "-").replace("—", "-")

_INTEGRAL_LTX = re.compile(
    r"""\\int\s*
        (?:_\{\s*([^}]*)\s*\})?      # _{lower}
        (?:\^\{\s*([^}]*)\s*\})?     # ^{upper}
        \s*(.*?)                     # integrand
        \s*d\s*([a-zA-Z])            # d var
    """,
    re.VERBOSE | re.IGNORECASE | re.DOTALL
)

_INTEGRAL_PLAIN = re.compile(
    r"""(?:integrate|int|∫)\s*
        (?:from\s*([^\s]+)\s*to\s*([^\s]+)\s*)?  # optional bounds
        (.*?)\s*d\s*([a-zA-Z])                   # integrand and variable
    """,
    re.VERBOSE | re.IGNORECASE | re.DOTALL
)

_LIMIT_LTX = re.compile(r"""\\lim_\{\s*([a-zA-Z])\s*\\to\s*([^}]*)\s*\}\s*(.+)""", re.IGNORECASE | re.DOTALL)
_LIMIT_PLAIN = re.compile(r"""limit\s+as\s+([a-zA-Z])\s*[-]?>\s*([^\s:]+)\s*:?\s*(.+)""", re.IGNORECASE | re.DOTALL)

_LAPLACE_LTX = re.compile(r"""\\mathcal\{L\}\s*\{\s*(.+?)\s*\}""", re.IGNORECASE | re.DOTALL)
_LAPLACE_PLAIN = re.compile(r"""(?:laplace\s+of\s+|L\{\s*)(.+?)(?:\s*\})""", re.IGNORECASE | re.DOTALL)

# ODE signals
_ODE_HINTS = [
    r"\bdy\s*/\s*dx\b", r"\by'\b", r"Derivative\s*\(", r"\bdifferential\b", r"\bode\b",
    r"\bdx/dt\b", r"\bdy/dt\b", r"\s=\s"
]

# Initial conditions: y(0)=1, y(pi)=0, y'(0)=2
_IC_PATTERN = re.compile(
    r"""([A-Za-z]\w*)\s*\(\s*([^)]*?)\s*\)\s*=\s*([^\s,;]+)""",
    re.IGNORECASE
)

# Detect domain variable from dx, dt, dθ etc.
_DVAR_FROM_D = re.compile(r"""d\s*([a-zA-Z])\b""")

def _strip_code_fences(text: str) -> str:
    t = text or ""
    if t.strip().startswith("```"):
        t = re.sub(r"^```[a-zA-Z]*\n?", "", t.strip())
        t = re.sub(r"\n?```$", "", t)
        return t.strip()
    return t

def _infer_task_type(u: str) -> Optional[str]:
    s = u.lower()
    if any(k in s for k in ["differentiate", "derivative", "d/dx", "d/dt", "∂/∂", "grad", "div", "curl"]):
        return "differentiate"
    if "laplace" in s or r"\mathcal{l}" in s or "l{" in s or "ℒ{" in s:
        return "laplace"
    if any(k in s for k in ["limit", "lim_{", " lim("]) or r"\lim_" in s:
        return "limit"
    if any(k in s for k in ["integrate", "integral", "∫", "int "]):
        return "integrate"
    # ODE detection last (broadest)
    if any(re.search(p, u, re.IGNORECASE) for p in _ODE_HINTS):
        return "ode_solve"
    return None

def _extract_domain_var(u: str) -> Optional[str]:
    m = _DVAR_FROM_D.search(u)
    if m:
        return m.group(1)
    for v in ["x", "t", "s", "u", "θ", "phi"]:
        if re.search(rf"\b{v}\b", u):
            return v
    return "x"

def _extract_integral(u: str) -> Dict[str, Any]:
    text = _strip_code_fences(_norm_unicode(u))
    m = _INTEGRAL_LTX.search(text)
    if m:
        lower, upper, integrand, var = m.groups()
        definite = lower is not None and upper is not None
        return {
            "bounds": {"lower": lower.strip() if lower else None, "upper": upper.strip() if upper else None},
            "integrand": integrand.strip(), "var": var.strip(), "definite": bool(definite)
        }
    m = _INTEGRAL_PLAIN.search(text)
    if m:
        lower, upper, integrand, var = m.groups()
        definite = lower is not None and upper is not None
        return {
            "bounds": {"lower": lower.strip() if lower else None, "upper": upper.strip() if upper else None},
            "integrand": integrand.strip(), "var": var.strip(), "definite": bool(definite)
        }
    var_guess = _extract_domain_var(text)
    return {"bounds": {"lower": None, "upper": None}, "integrand": None, "var": var_guess, "definite": False}

def _extract_limit(u: str) -> Dict[str, Any]:
    text = _strip_code_fences(_norm_unicode(u))
    m = _LIMIT_LTX.search(text)
    if m:
        var, to, expr = m.groups()
        return {"var": var.strip(), "approaches": to.strip(), "expr": expr.strip()}
    m = _LIMIT_PLAIN.search(text)
    if m:
        var, to, expr = m.groups()
        return {"var": var.strip(), "approaches": to.strip(), "expr": expr.strip()}
    return {"var": _extract_domain_var(text), "approaches": None, "expr": None}

def _extract_laplace(u: str) -> Dict[str, Any]:
    text = _strip_code_fences(_norm_unicode(u))
    m = _LAPLACE_LTX.search(text)
    if m:
        return {"expr": m.group(1).strip(), "time_var": _extract_domain_var(text)}
    m = _LAPLACE_PLAIN.search(text)
    if m:
        return {"expr": m.group(1).strip(), "time_var": _extract_domain_var(text)}
    return {"expr": None, "time_var": _extract_domain_var(text)}

def _extract_ics(u: str) -> Optional[List[Dict[str, str]]]:
    ics = []
    for var, at, val in _IC_PATTERN.findall(u):
        ics.append({"var": var.strip(), "at": at.strip(), "value": val.strip()})
    return ics or None

# Detect & normalize M dx + N dy = 0 → dy/dx = -(M)/(N)
_DIFF_FORM_PATTERN = re.compile(
    r"^\s*\(?\s*(.+?)\s*\)?\s*dx\s*\+\s*\(?\s*(.+?)\s*\)?\s*dy\s*=\s*0\s*$",
    re.IGNORECASE | re.DOTALL
)

def _normalize_differential_form_to_ode_text(u: str) -> Optional[str]:
    text = _strip_code_fences(_norm_unicode(u))
    m = _DIFF_FORM_PATTERN.match(text)
    if not m:
        return None
    M_str, N_str = m.group(1).strip(), m.group(2).strip()
    return f"dy/dx = -(({M_str})/({N_str}))"

# ---------- Perception Layer ----------

class PerceptionLayer:
    """Handles parsing and understanding of user input."""
    
    def __init__(self):
        self.api_key = os.getenv('GEMINI_API_KEY')
        self.model_name = os.getenv('GEMINI_MODEL', 'gemini-2.0-flash')
        self.use_gemini = bool(self.api_key and genai is not None)
        
        if self.use_gemini:
            genai.configure(api_key=self.api_key)
            self.model = genai.GenerativeModel(self.model_name)
        else:
            self.model = None
        
    async def process(self, user_input: str, preferences: UserPreferences) -> PerceptionOutput:
        """Parse user input and create ProblemSpec for all calculus tasks."""
        raw = (user_input or "").strip()
        # 0) strip shell/CLI noise and normalize common unicode
        cleaned = _strip_shell_noise(_norm_unicode(raw)) or raw

        # 1) If input is a differential form, normalize early
        diff_form_ode = _normalize_differential_form_to_ode_text(cleaned)
        
        # 2) If Gemini unavailable, fallback immediately
        if not self.use_gemini:
            problem_spec = self._fallback_parse(cleaned, pre_normalized_ode=diff_form_ode)
            return PerceptionOutput(
                preferences=preferences,
                problem=problem_spec,
                notes="Running without GEMINI_API_KEY; used fallback parsing."
            )
        
        # 3) Load prompts (optional)
        try:
            with open('agent/prompts/system_prompt.txt', 'r', encoding='utf-8') as f:
                system_prompt = f.read()
        except FileNotFoundError:
            system_prompt = ""
        
        try:
            with open('agent/prompts/task_solver_template.txt', 'r', encoding='utf-8') as f:
                task_template = f.read()
        except FileNotFoundError:
            task_template = ""
        
        # 4) Build prompt
        prefs_blob = json.dumps({
            "name": preferences.name,
            "location": preferences.location,
            "likes": preferences.likes,
            "favorite_topics": preferences.favorite_topics,
            "calculus_focus": preferences.calculus_focus,
            "plot_preference": preferences.plot_preference,
        }, ensure_ascii=False)
        
        prompt = (
            "You are a calculus task parser. Extract a strict JSON object with keys:\n"
            "{\n"
            '  "task_type": "differentiate | integrate | limit | laplace | ode_solve",\n'
            '  "expression_latex": "<original expression or problem text>",\n'
            '  "domain_var": "<primary variable, e.g., x>",\n'
            '  "bounds": {"lower": "<str|null>", "upper": "<str|null>"},\n'
            '  "initial_conditions": [{"var":"y","at":"0","value":"1"}, ...] | null\n'
            "}\n\n"
            "Rules:\n"
            "- Detect integrals: \\int_{a}^{b} f(x) dx or 'integrate from a to b f(x) dx'.\n"
            "- Detect limits: \\lim_{x\\to a} f(x) or 'limit as x->a of f(x)'.\n"
            "- Detect Laplace: \\mathcal{L}{f(t)} or L{f(t)}.\n"
            "- Detect ODEs: dy/dx, y', Derivative(y(x),x); capture y(0)=1 style ICs.\n"
            "- Keep expression_latex exactly as the user wrote it (no rewriting).\n"
            "- If bounds are missing for integrals, set both to null.\n"
            "- If no initial conditions, set to null.\n"
            "- Output only valid JSON, no commentary.\n\n"
            f"System Context:\n{system_prompt}\n\n"
            f"User preferences JSON:\n{prefs_blob}\n\n"
            f"Task:\n{cleaned}\n\n"
            f"Additional instructions:\n{task_template}\n"
        )
        
        try:
            response = self.model.generate_content(
                prompt,
                generation_config=genai.types.GenerationConfig(
                    temperature=float(os.getenv('TEMPERATURE', '0.2')),
                    top_k=int(os.getenv('TOP_K', '1')),
                    top_p=float(os.getenv('TOP_P', '0.9')),
                    max_output_tokens=2048
                )
            )
            problem_spec = self._parse_response(response.text, cleaned)

            # If user gave differential form, override for solving convenience
            if diff_form_ode and (problem_spec.task_type in (None, "ode_solve")):
                problem_spec.task_type = "ode_solve"
                problem_spec.expression_latex = diff_form_ode  # "dy/dx = -M/N"
            
            # Patch incomplete fields
            problem_spec = self._repair_if_incomplete(problem_spec)

            validation_result = self._validate_problem_spec(problem_spec)
            if not validation_result["valid"]:
                return PerceptionOutput(
                    preferences=preferences,
                    problem=problem_spec,
                    notes=f"Missing information: {', '.join(validation_result['missing'])}. Please provide: {validation_result['clarification']}"
                )
            
            return PerceptionOutput(
                preferences=preferences,
                problem=problem_spec,
                notes=None
            )
            
        except Exception as e:
            # Fallback parsing if Gemini fails
            problem_spec = self._fallback_parse(cleaned, pre_normalized_ode=diff_form_ode)
            return PerceptionOutput(
                preferences=preferences,
                problem=problem_spec,
                notes=f"Used fallback parsing due to API error: {str(e)}"
            )
    
    def _parse_response(self, response_text: str, user_input: str) -> ProblemSpec:
        """Parse Gemini response to extract ProblemSpec."""
        try:
            start_idx = response_text.find('{')
            end_idx = response_text.rfind('}') + 1
            if start_idx != -1 and end_idx > start_idx:
                json_str = response_text[start_idx:end_idx]
                parsed = json.loads(json_str)
                return ProblemSpec(
                    raw_text=user_input,
                    task_type=parsed.get('task_type'),
                    expression_latex=parsed.get('expression_latex') or user_input,
                    domain_var=parsed.get('domain_var') or _extract_domain_var(user_input),
                    bounds=parsed.get('bounds'),
                    initial_conditions=parsed.get('initial_conditions')
                )
        except (json.JSONDecodeError, KeyError, TypeError):
            pass
        
        # If JSON parse fails entirely, drop to fallback
        return self._fallback_parse(user_input)
    
    def _fallback_parse(self, user_input: str, pre_normalized_ode: Optional[str] = None) -> ProblemSpec:
        """
        Robust fallback parsing for all tasks (no external APIs).
        Also normalizes differential-form ODEs if detected.
        """
        text = _strip_code_fences(_norm_unicode(user_input))
        task_type = _infer_task_type(text)
        domain_var = _extract_domain_var(text)
        bounds: Optional[Dict[str, Optional[str]]] = None
        initial_conditions = None
        expression = user_input

        # Prefer normalized ODE if detected
        if pre_normalized_ode:
            task_type = "ode_solve"
            expression = pre_normalized_ode

        if task_type == "integrate":
            info = _extract_integral(text)
            domain_var = info["var"] or domain_var
            if info["definite"]:
                bounds = {"lower": info["bounds"]["lower"], "upper": info["bounds"]["upper"]}
            else:
                bounds = {"lower": None, "upper": None}

        elif task_type == "limit":
            info = _extract_limit(text)
            domain_var = info["var"] or domain_var
            # Make approach point available via bounds['lower'] for the Action layer
            bounds = {"lower": info["approaches"], "upper": None}

        elif task_type == "laplace":
            info = _extract_laplace(text)
            domain_var = info["time_var"] or domain_var

        elif task_type == "ode_solve":
            initial_conditions = _extract_ics(text)

        return ProblemSpec(
            raw_text=user_input,
            task_type=task_type,
            expression_latex=expression,  # if differential form, becomes "dy/dx = -M/N"
            domain_var=domain_var,
            bounds=bounds,
            initial_conditions=initial_conditions
        )
    
    def _repair_if_incomplete(self, problem_spec: ProblemSpec) -> ProblemSpec:
        """
        Patch missing fields with local heuristics.
        Also: if a differential form was given but expression_latex wasn't normalized, normalize it.
        """
        if not problem_spec.task_type:
            problem_spec.task_type = _infer_task_type(problem_spec.raw_text)
        if not problem_spec.domain_var:
            problem_spec.domain_var = _extract_domain_var(problem_spec.raw_text)
        if problem_spec.task_type == "integrate" and not problem_spec.bounds:
            info = _extract_integral(problem_spec.raw_text)
            if info["definite"]:
                problem_spec.bounds = {"lower": info["bounds"]["lower"], "upper": info["bounds"]["upper"]}
            else:
                problem_spec.bounds = {"lower": None, "upper": None}
        if problem_spec.task_type == "limit":
            # ensure bounds contains approach point for Action layer
            lim = _extract_limit(problem_spec.raw_text)
            if not problem_spec.bounds:
                problem_spec.bounds = {"lower": lim["approaches"], "upper": None}
        if problem_spec.task_type == "ode_solve" and not problem_spec.initial_conditions:
            problem_spec.initial_conditions = _extract_ics(problem_spec.raw_text)

        # Ensure differential form is normalized to dy/dx = -M/N for expression_latex
        if problem_spec.task_type == "ode_solve":
            maybe_ode = _normalize_differential_form_to_ode_text(problem_spec.expression_latex)
            if maybe_ode:
                problem_spec.expression_latex = maybe_ode
            else:
                maybe_ode2 = _normalize_differential_form_to_ode_text(problem_spec.raw_text)
                if maybe_ode2:
                    problem_spec.expression_latex = maybe_ode2

        return problem_spec

    def _validate_problem_spec(self, problem_spec: ProblemSpec) -> dict:
        """Validate that ProblemSpec has required information."""
        missing = []
        clarification = []
        
        if not problem_spec.task_type:
            missing.append("task_type")
            clarification.append("what type of calculus problem this is")
        
        if not problem_spec.expression_latex or problem_spec.expression_latex.strip() == "":
            missing.append("expression_latex")
            clarification.append("the mathematical expression to work with")
        
        if problem_spec.task_type == 'integrate' and not problem_spec.bounds:
            clarification.append("whether this is a definite or indefinite integral (bounds)")
        
        if problem_spec.task_type == 'ode_solve' and not problem_spec.initial_conditions:
            # Not strictly required, but useful to flag for numeric plotting / unique solution
            clarification.append("initial conditions for the differential equation (optional but recommended)")
        
        return {
            "valid": len(missing) == 0,
            "missing": missing,
            "clarification": " and ".join(clarification)
        }
