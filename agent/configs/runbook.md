# Runbook: Calculus Tutoring Agent

## System Overview

The Calculus Tutoring Agent is a cognitive AI system with four layers:
- **Perception**: Parse user input and extract problem specifications
- **Memory**: Manage user preferences and session history
- **Decision**: Plan solving strategy and select tools
- **Action**: Execute symbolic math, numeric verification, and plotting

## Quick Start

### Prerequisites
- Python 3.8+
- Required packages: `google-generativeai`, `sympy`, `numpy`, `matplotlib`, `pydantic`
- Gemini API key

### Installation
```bash
pip install google-generativeai sympy numpy matplotlib pydantic
```

### Environment Setup
```bash
# Set required environment variable
export GEMINI_API_KEY="your_api_key_here"

# Optional: Set other parameters
export TEMPERATURE="0.2"
export GEMINI_MODEL="gemini-2.0-flash"
```

### Running the System
```bash
cd agent
python main.py
```

## Testing Scenarios

### 1. Differentiation Test
**Input**: `y = (3x^3 + 5x^2 - 2x + 4) e^{2x}`

**Expected Output**:
- Steps with reasoning tags
- Final derivative expression
- Symbolic verification
- Numeric spot check
- Optional plot if requested

**Validation**:
- Product rule and chain rule applied correctly
- All steps tagged appropriately
- Verification matches expected result

### 2. Definite Integral Test
**Input**: `∫_0^2 x^2 e^{3x} dx`

**Expected Output**:
- Integration by parts steps
- Definite integral result
- Numeric cross-check at endpoints
- Plot showing function and area

**Validation**:
- Integration by parts applied correctly
- Bounds evaluated properly
- Numeric verification within tolerance

### 3. ODE IVP Test
**Input**: `y'' + 4y' + 13y = 5e^{-2t} + 3 cos(5t), y(0)=1, y'(0)=0`

**Expected Output**:
- Homogeneous solution
- Particular solution
- Initial condition application
- Verification by substitution

**Validation**:
- Characteristic equation solved
- Particular solution found
- Initial conditions satisfied
- Solution verified

### 4. Preference-First Gate Test
**Input**: Start with no preferences

**Expected Behavior**:
- System asks for preferences first
- Collects name, location, topics, calculus focus, plot preference
- Saves preferences to memory
- Proceeds with problem solving

**Validation**:
- All preference fields collected
- Preferences saved and retrievable
- Problem solving uses preferences

## Rollback Procedures

### 1. API Key Issues
**Problem**: `ValueError: GEMINI_API_KEY environment variable not set`

**Solution**:
```bash
# Check if key is set
echo $GEMINI_API_KEY

# Set the key
export GEMINI_API_KEY="your_actual_key"

# Restart the application
python main.py
```

### 2. Model Response Issues
**Problem**: Gemini returns invalid or unparseable responses

**Solution**:
- System automatically falls back to basic parsing
- Check API key validity
- Verify model availability
- Check rate limits

### 3. Tool Execution Failures
**Problem**: SymPy, numeric check, or plotting fails

**Solution**:
- Check package installations
- Verify input expressions
- Check file permissions for plot output
- Review error logs

### 4. Memory Issues
**Problem**: Preferences not saving or loading

**Solution**:
```bash
# Check memory file
ls -la agent/memory.json

# Reset memory (if needed)
rm agent/memory.json
# System will recreate on next run
```

## Monitoring and Logging

### Key Metrics
- API call success rate
- Response time per layer
- Tool execution success rate
- User preference accuracy
- Problem solving confidence scores

### Log Locations
- Console output for real-time monitoring
- `agent/memory.json` for session history
- `agent/plots/` for generated visualizations

### Health Checks
```python
# Check API connectivity
from perception import PerceptionLayer
perception = PerceptionLayer()
# Should not raise ValueError

# Check memory functionality
from memory import MemoryLayer
memory = MemoryLayer()
prefs = memory.get_preferences()
# Should return None or UserPreferences object

# Check tool availability
import sympy as sp
import numpy as np
import matplotlib.pyplot as plt
# Should import without errors
```

## Troubleshooting Guide

### Common Issues

#### 1. "Module not found" errors
**Cause**: Missing dependencies
**Solution**: Install required packages
```bash
pip install -r requirements.txt
```

#### 2. API timeout errors
**Cause**: Network issues or API limits
**Solution**: 
- Check internet connection
- Verify API key
- Increase timeout if needed
- Check API usage limits

#### 3. Plot generation fails
**Cause**: Missing display or file permissions
**Solution**:
- Ensure `agent/plots/` directory exists
- Check write permissions
- Use `matplotlib.use('Agg')` for headless operation

#### 4. Memory corruption
**Cause**: Invalid JSON in memory file
**Solution**:
```bash
# Backup and reset memory
cp agent/memory.json agent/memory.json.backup
rm agent/memory.json
# System will recreate on next run
```

### Performance Optimization

#### 1. Reduce API calls
- Cache common expressions
- Reuse parsed results
- Batch similar operations

#### 2. Optimize tool execution
- Pre-compile SymPy expressions
- Use vectorized NumPy operations
- Cache plot templates

#### 3. Memory management
- Limit session history size
- Clean up old plot files
- Compress stored data

## Maintenance Tasks

### Daily
- Monitor API usage and costs
- Check error logs
- Verify system responsiveness

### Weekly
- Clean up old plot files
- Review memory file size
- Update dependencies if needed

### Monthly
- Rotate API keys
- Review and update prompts
- Analyze usage patterns
- Performance optimization

## Emergency Procedures

### System Down
1. Check API key validity
2. Verify network connectivity
3. Check system resources
4. Review error logs
5. Restart application

### Data Loss
1. Check memory file integrity
2. Restore from backup if available
3. Recreate user preferences
4. Continue with new session

### Security Incident
1. Rotate API keys immediately
2. Review access logs
3. Check for unauthorized usage
4. Update security measures
5. Notify relevant parties

## Contact Information

- **System Administrator**: [Your Name]
- **API Support**: Google AI Studio
- **Documentation**: This runbook
- **Issues**: GitHub repository issues


