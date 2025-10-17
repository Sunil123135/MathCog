# Pydantic I/O Models Documentation

This document defines all Pydantic models used for input/output contracts between the cognitive layers.

## Core Data Models

### UserPreferences
User preferences collected during intake and used throughout the session.

```python
class UserPreferences(BaseModel):
    name: str | None
    location: str | None
    likes: list[str] | None
    favorite_topics: list[str] | None
    calculus_focus: Literal['differentiation','integration','limits','laplace','mixed'] | None
    plot_preference: bool | None
```

**Fields:**
- `name`: Optional user name for personalization
- `location`: Optional location/timezone information
- `likes`: Optional list of topics the user likes (e.g., physics, optimization)
- `favorite_topics`: Optional list of favorite calculus topics
- `calculus_focus`: Required focus area for the session
- `plot_preference`: Whether user wants plots in output

### ProblemSpec
Structured representation of the calculus problem to be solved.

```python
class ProblemSpec(BaseModel):
    raw_text: str
    task_type: Literal['differentiate','integrate','limit','ode_solve','laplace'] | None
    expression_latex: str | None
    domain_var: str | None
    bounds: dict | None
    initial_conditions: dict | None
```

**Fields:**
- `raw_text`: Original user input text
- `task_type`: Type of calculus operation required
- `expression_latex`: Mathematical expression in LaTeX format
- `domain_var`: Variable of integration/differentiation (e.g., 'x', 't')
- `bounds`: Dictionary with integration bounds (e.g., {"a": 0, "b": 2})
- `initial_conditions`: Dictionary with ODE initial conditions

### ReasoningStep
Individual step in the problem-solving process.

```python
class ReasoningStep(BaseModel):
    step_index: int
    description: str
    tag: Literal['calculus-diff','calculus-int','algebra-simplify','verification-numeric','verification-symbolic','tool-call','planning','error-handling']
```

**Fields:**
- `step_index`: Sequential number of the step
- `description`: Human-readable description of the step
- `tag`: Categorization tag for the type of reasoning

### ToolCall
Record of a tool execution with inputs and outputs.

```python
class ToolCall(BaseModel):
    name: Literal['sympy_compute','numeric_check','plotter']
    purpose: str
    input_payload: dict
    output_summary: str
    verification: str
```

**Fields:**
- `name`: Name of the tool that was called
- `purpose`: Human-readable purpose of the tool call
- `input_payload`: Dictionary of inputs passed to the tool
- `output_summary`: Brief summary of tool output
- `verification`: Verification method used

### SolvePlan
Strategy and tools required to solve the problem.

```python
class SolvePlan(BaseModel):
    strategy: Literal['symbolic-first','numeric-first','hybrid']
    required_tools: list[str]
    checks: list[str]
```

**Fields:**
- `strategy`: Overall approach to problem solving
- `required_tools`: List of tool names to be used
- `checks`: List of verification checks to perform

### SolveResult
Final result of the problem-solving process.

```python
class SolveResult(BaseModel):
    final_expression: str
    alternative_forms: list[str] | None
    steps: list[ReasoningStep]
    tools_used: list[ToolCall]
    verifications: list[str]
    plots: list[str] | None
    confidence: float
```

**Fields:**
- `final_expression`: Final mathematical result (LaTeX or plain text)
- `alternative_forms`: Optional list of alternative mathematical forms
- `steps`: Complete list of reasoning steps
- `tools_used`: List of all tool calls made
- `verifications`: List of verification results
- `plots`: Optional list of generated plot file paths
- `confidence`: Confidence score between 0.0 and 1.0

## Orchestrator Messages

### PreferenceIntakeRequest
Empty request to start preference collection.

```python
class PreferenceIntakeRequest(BaseModel):
    pass
```

### PreferenceIntakeResponse
Response containing collected user preferences.

```python
class PreferenceIntakeResponse(BaseModel):
    preferences: UserPreferences
    notes: str | None
```

### PerceptionOutput
Output from the perception layer.

```python
class PerceptionOutput(BaseModel):
    preferences: UserPreferences
    problem: ProblemSpec
    notes: str | None
```

### DecisionOutput
Output from the decision layer.

```python
class DecisionOutput(BaseModel):
    plan: SolvePlan
    rationale: str
```

### ActionOutput
Output from the action layer.

```python
class ActionOutput(BaseModel):
    result: SolveResult
    errors: list[str] | None
```

## Implementation Notes

1. **Type Safety**: All models use strict typing with Literal types for enums
2. **Optional Fields**: Use `| None` for optional fields, not `Optional[]`
3. **Validation**: Pydantic will automatically validate all inputs
4. **Serialization**: All models support `.dict()` and `.json()` methods
5. **Consistency**: Field names and types must match exactly across all modules

## Usage Examples

```python
# Create user preferences
prefs = UserPreferences(
    name="Alice",
    calculus_focus="differentiation",
    plot_preference=True
)

# Create problem specification
problem = ProblemSpec(
    raw_text="Find the derivative of x^2 + 3x",
    task_type="differentiate",
    expression_latex="x^2 + 3x",
    domain_var="x"
)

# Serialize for API calls
prefs_dict = prefs.dict()
problem_json = problem.json()
```
