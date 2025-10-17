# Environment Configuration

## Required Environment Variables

### GEMINI_API_KEY
- **Description**: API key for Google Gemini Flash 2.0
- **Type**: String
- **Required**: Yes
- **Example**: `AIzaSyB...` (40+ character string)
- **Security**: Store securely, never commit to version control

### GEMINI_MODEL
- **Description**: Gemini model to use
- **Type**: String
- **Default**: `gemini-2.0-flash`
- **Required**: No
- **Options**: `gemini-2.0-flash`, `gemini-1.5-pro`

### TIMEOUT_MS
- **Description**: Request timeout in milliseconds
- **Type**: Integer
- **Default**: `60000` (60 seconds)
- **Required**: No

### RETRY
- **Description**: Number of retry attempts for failed requests
- **Type**: Integer
- **Default**: `2`
- **Required**: No

### TEMPERATURE
- **Description**: Model temperature for response generation
- **Type**: Float
- **Default**: `0.2` (low for mathematical precision)
- **Required**: No
- **Range**: 0.0 to 1.0

### TOP_K
- **Description**: Top-k sampling parameter
- **Type**: Integer
- **Default**: `1`
- **Required**: No

### TOP_P
- **Description**: Top-p sampling parameter
- **Type**: Float
- **Default**: `0.9`
- **Required**: No
- **Range**: 0.0 to 1.0

## Setup Instructions

1. **Get Gemini API Key**:
   - Visit [Google AI Studio](https://makersuite.google.com/app/apikey)
   - Create a new API key
   - Copy the key (starts with `AIzaSy`)

2. **Set Environment Variables**:
   
   **Windows (PowerShell)**:
   ```powershell
   $env:GEMINI_API_KEY="your_api_key_here"
   $env:GEMINI_MODEL="gemini-2.0-flash"
   $env:TEMPERATURE="0.2"
   ```
   
   **Windows (Command Prompt)**:
   ```cmd
   set GEMINI_API_KEY=your_api_key_here
   set GEMINI_MODEL=gemini-2.0-flash
   set TEMPERATURE=0.2
   ```
   
   **Linux/macOS**:
   ```bash
   export GEMINI_API_KEY="your_api_key_here"
   export GEMINI_MODEL="gemini-2.0-flash"
   export TEMPERATURE="0.2"
   ```

3. **Create .env file** (optional):
   ```env
   GEMINI_API_KEY=your_api_key_here
   GEMINI_MODEL=gemini-2.0-flash
   TIMEOUT_MS=60000
   RETRY=2
   TEMPERATURE=0.2
   TOP_K=1
   TOP_P=0.9
   ```

## Security Notes

- Never commit API keys to version control
- Use environment variables or secure secret management
- Rotate API keys regularly
- Monitor API usage and costs
- Set up rate limiting if needed

## API Usage Patterns

The system uses the following call pattern:

```python
# System prompt from prompts/system_prompt.txt
system_prompt = load_system_prompt()

# User instruction with preferences and task
user_instruction = format_task_template(
    preferences=user_preferences,
    task=user_input
)

# Call Gemini API
response = model.generate_content(
    user_instruction,
    generation_config=GenerationConfig(
        temperature=float(os.getenv('TEMPERATURE', '0.2')),
        top_k=int(os.getenv('TOP_K', '1')),
        top_p=float(os.getenv('TOP_P', '0.9')),
        max_output_tokens=2048
    )
)
```

## Error Handling

- **API Key Missing**: System will raise `ValueError` with clear message
- **API Timeout**: Will retry up to `RETRY` times, then fallback to simplified parsing
- **Rate Limiting**: Will implement exponential backoff
- **Invalid Response**: Will use fallback parsing methods

## Monitoring

- Log all API calls with metadata (masked keys)
- Track token usage per layer
- Monitor response times and success rates
- Alert on unusual patterns or errors
