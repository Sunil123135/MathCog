# Calculus Tutoring Agent

A cognitive AI system for solving calculus problems with four distinct layers: perception, memory, decision, and action. Built with Gemini Flash 2.0 API and designed to pass the Prompt Evaluation Assistant Prompt Test.

## Features

- **Cognitive Architecture**: Four-layer system mimicking human problem-solving
- **Preference-Driven**: Collects and persists user preferences before any solving
- **Robust Perception**: Gemini-backed parsing with resilient local fallback when API is unavailable
- **Differential-Form ODE Normalization**: Automatically converts `(M) dx + (N) dy = 0` → `dy/dx = -(M)/(N)`
- **Symbolic Math (SymPy)**: Differentiation, (in)definite integration, limits, and ODE solving with `dsolve`
- **Numeric Verification**: Lightweight numeric checks on generated test points
- **Visualization with Guardrails**: Plots only single-variable functions; safely skips ODEs/equations
- **Clear Final Result Extraction**: Explicit "Final symbolic result" surfaced from tool steps
- **Confidence Scoring**: Weighted by errors, tools used, and verification steps
- **Contract-First Design**: All I/O defined with Pydantic models

## Quick Start

### 1. Install Dependencies

```bash
pip install -r agent/requirements.txt
```

### 2. Set Environment Variables

```bash
# Required
export GEMINI_API_KEY="your_gemini_api_key_here"  # If omitted, fallback parsing is used

# Optional
export TEMPERATURE="0.2"
export GEMINI_MODEL="gemini-2.0-flash"
export TOP_K="1"
export TOP_P="0.9"
```

### 3. Run the System

```bash
python -m agent.main
```

### 4. Test the System

```bash
python test_agent.py
```

## System Architecture

### Cognitive Layers

1. **Perception Layer** (`perception.py`)
   - Parses user input using Gemini Flash 2.0 (when available)
   - Robust local fallback parsing when Gemini is unavailable or fails
   - Detects tasks: differentiate, integrate (def/indef), limits, Laplace, ODE
   - Normalizes differential forms `(M) dx + (N) dy = 0` → `dy/dx = -(M)/(N)`
   - Extracts: domain variable, bounds, and optional initial conditions
   - Repairs incomplete specs and validates required fields

2. **Memory Layer** (`memory.py`)
   - Persists user preferences
   - Manages session history
   - Provides conversation continuity

3. **Decision Layer** (`decision.py`)
   - Plans solving strategies
   - Selects appropriate tools
   - Routes between symbolic/numeric approaches

4. **Action Layer** (`action.py`)
   - Executes symbolic math (SymPy) per task type
   - Simplifies and surfaces explicit final results
   - Performs numeric verification on test points
   - Generates plots with safety checks (skips ODEs/equations)

### Orchestrator (`main.py`)
Coordinates all layers in the proper sequence:
1. Preference Intake (mandatory, interactive prompts)
2. Perception (Gemini → fallback; includes ODE normalization)
3. Decision Making (plans required tools)
4. Action Execution (symbolic compute → optional numeric check → optional plot)

## Usage Examples

### Basic Differentiation
```
Enter your calculus problem: Find the derivative of x^2 + 3x + 5
```

### Definite Integration
```
Enter your calculus problem: Integrate x^2 from 0 to 2
```

### ODE with Initial Conditions
```
Enter your calculus problem: Solve y' + 2y = 0, y(0) = 1

### Differential Form ODE (auto-normalized)
```
Enter your calculus problem: (2x) dx + (3y) dy = 0
```

### Limit
```
Enter your calculus problem: limit as x->0: (sin x)/x
```
```

## Configuration

### Environment Variables
See `agent/configs/env.md` for complete configuration options.

### Prompt Templates
- `agent/prompts/system_prompt.txt` - Main system prompt (designed to pass Prompt Test)
- `agent/prompts/preference_intake.txt` - User preference collection
- `agent/prompts/task_solver_template.txt` - Problem parsing template
- `agent/prompts/tool_protocol.txt` - Tool usage guidelines

### Pydantic Models
All I/O contracts defined in `agent/schemas/io_models.py` and documented in `agent/schemas/io_models.md`.

## Testing

### Acceptance Tests
The system includes comprehensive test cases:

1. **Differentiation Test**: Product rule and chain rule
2. **Definite Integral Test**: Integration by parts with bounds
3. **ODE IVP Test**: Differential equations with initial conditions
4. **Preference-First Gate**: Ensures preferences are collected first

### Prompt Test Compliance
The system prompt is designed to pass all 9 criteria:
- ✓ Explicit reasoning
- ✓ Structured output
- ✓ Tool separation
- ✓ Conversation loop
- ✓ Instructional framing
- ✓ Internal self-checks
- ✓ Reasoning type awareness
- ✓ Fallbacks
- ✓ Overall clarity: Excellent

## File Structure

```
agent/
├── main.py                 # Main orchestrator
├── perception.py           # Perception layer
├── memory.py              # Memory layer
├── decision.py            # Decision layer
├── action.py              # Action layer
├── schemas/
│   ├── io_models.py       # Pydantic models
│   └── io_models.md       # Model documentation
├── prompts/
│   ├── system_prompt.txt  # Main system prompt
│   ├── preference_intake.txt
│   ├── task_solver_template.txt
│   └── tool_protocol.txt
├── configs/
│   ├── env.md            # Environment configuration
│   └── runbook.md        # Operations runbook
└── requirements.txt      # Python dependencies
```

## Step-by-Step Flows

### Perception Flow (`perception.py`)
- 1) Clean input: strip shell/CLI noise and normalize common math Unicode.
- 2) Normalize ODEs: `(M) dx + (N) dy = 0` → `dy/dx = -(M)/(N)` when detected.
- 3) Parse strategy:
  - If GEMINI_API_KEY is set: call Gemini to extract a strict JSON spec.
  - Otherwise: use local regex-based parsing for integrals, limits, Laplace, and ODEs.
- 4) Extract fields: `task_type`, `expression_latex`, `domain_var`, `bounds`, `initial_conditions`.
- 5) Repair: fill missing bounds for integrals, approach point for limits, infer domain variable, collect ICs.
- 6) Validate: if required info is missing, return a clarification message.

### Action Flow (`action.py`)
- 1) Execute required tools in order (e.g., `sympy_compute` → `numeric_check` → `plotter`).
- 2) SymPy compute:
  - Differentiate: `sp.diff` on the parsed expression.
  - Integrate: `sp.integrate` definite (bounds) or indefinite.
  - Limit: `sp.limit` at approach point (carried in `bounds.lower`).
  - ODE: build `Eq(Derivative(y,x), rhs)` from `dy/dx = rhs` and solve with `sp.dsolve` (preserve implicit Eq when returned).
  - Laplace: stub (parses and returns expression).
- 3) Simplify: `sp.simplify` and record "Final symbolic result: ..." in steps.
- 4) Numeric check: evaluate at 5 test points in bounds when possible, else `[-2, -1, 0, 1, 2]`.
- 5) Plotting rules:
  - Only plot plain single-variable functions.
  - Skip if input looks like an ODE/equation or contains differentials; record skip note.
  - Save plots under `agent/plots/plot_YYYYMMDD_HHMMSS.png`.
- 6) Return: final expression, verifications, optional plots, and confidence score.

### Orchestrator CLI (`main.py`)
- 1) Preference intake (interactive): reuse saved preferences or prompt for name, location, likes, focus, topics, and plotting preference.
- 2) Processing loop: for each problem, run Perception → Decision → Action. If clarification is needed, print message and continue.
- 3) Output: print steps, final answer, verifications, plot paths, any errors, and confidence.

## Error Handling

The system includes comprehensive error handling:
- API timeouts and retries
- Fallback parsing when Gemini fails
- Tool execution error recovery
- Memory corruption protection
- Graceful degradation

### Plotting Guardrails
- Skip plotting if the input is an equation/ODE or includes differentials (e.g., `dy/dx`, `=`, `dx`, `dy`).
- Only create plots for numeric single-variable expressions.

## Monitoring

- API usage tracking
- Response time monitoring
- Tool execution success rates
- User preference accuracy
- Confidence score tracking

## Security

- API keys stored as environment variables
- No sensitive data in logs
- Secure memory file handling
- Input validation with Pydantic

## Contributing

1. Follow the contract-first design pattern
2. Update Pydantic models before implementation
3. Maintain prompt test compliance
4. Add tests for new features
5. Update documentation

## License

This project is designed for educational and research purposes.

## Support

For issues and questions:
1. Check the runbook (`agent/configs/runbook.md`)
2. Review error logs
3. Verify environment setup
4. Run the test suite
