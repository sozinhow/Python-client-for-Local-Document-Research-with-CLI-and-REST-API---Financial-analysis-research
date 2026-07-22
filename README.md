# LDR Client

A Python client for interacting with Local Document Research (LDR) servers. Provides both command-line interface and REST API wrapper for document search and research operations.

## Features

### 🔍 Fast Search
- Quick document search across collections
- Automatic filename parsing (ID, date, title extraction)
- Results sorted by publication date and similarity score
- Support for custom search limits

### 📚 Research Client
- Deep research queries with iterative refinement
- Automatic source extraction and date sorting
- Progress tracking with status updates
- Configurable AI model and search parameters

### 🌐 API Wrapper
- FastAPI-based REST API
- Easy integration with other applications
- Automatic session management and authentication
- JSON response format

## Installation

### Requirements
- Python 3.8+
- Access to an LDR server

### Dependencies

```bash
pip install -r requirements.txt
```

## Configuration

Edit the configuration at the top of each script:

```python
BASE_URL = "http://192.168.168.20:5000"  # Your LDR server URL
USERNAME = "test"                         # Your username
PASSWORD = "test123"                      # Your password
COLLECTION_ID = "0dec8961-8248-4c96-8056-34a8c00b0a2f"  # Collection ID
MODEL = "qwen3:4b"                        # AI model for research
```

## Usage

### 1. Command-Line Interface

Run the main interactive client:

```bash
python ldr_client.py
```

**Main Menu:**
- `1` - Fast Search mode
- `2` - Research Client mode
- `3` - Exit

**Fast Search:**
- Enter your search query
- Specify result limit (default: 50)
- View parsed results with dates and similarity scores

**Research Client:**
- Enter your research query
- Wait for the AI to complete research (iterative process)
- Get extracted sources sorted by publication date

### 2. FastAPI Server

Run the Fast Search API server:

```bash
python fast_search_client.py
```

The API will be available at `http://localhost:8000`

**Endpoints:**
- `GET /` - API information
- `POST /fast-search` - Perform fast search
  ```json
  {
    "query": "your search query",
    "limit": 50
  }
  ```

**Interactive API docs:** http://localhost:8000/docs

### 3. API Wrapper

Run the research API wrapper:

```bash
python api_wrapper_sample.py
```

**Endpoint:**
- `POST /research` - Start research query
  ```json
  {
    "query": "your research question"
  }
  ```

## Response Format

### Fast Search Response

```json
{
  "query": "search query",
  "count": 10,
  "results": [
    {
      "id": "12345",
      "publication_date": "2024-01-15",
      "title": "Document Title",
      "filename": "12345_2024-01-15_Document_Title.md",
      "similarity": 0.95
    }
  ]
}
```

### Research Response

```json
{
  "research_id": "uuid",
  "sources": [
    "12345_2024-01-15_Document_Title.md",
    "67890_2024-01-10_Another_Document.md"
  ]
}
```

## File Naming Convention

The client expects documents to follow this naming pattern:
```
{ID}_{YYYY-MM-DD}_{Title_with_underscores}.md
```

Example: `12345_2024-01-15_Machine_Learning_Overview.md`

## Features in Detail

### Automatic Authentication
- Handles CSRF tokens automatically
- Maintains session across requests
- Auto-relogin on session expiration

### Smart Sorting
- Results sorted by publication date (newest first)
- Secondary sort by similarity score
- Handles missing or malformed dates gracefully

### Error Handling
- Graceful error recovery
- Detailed error messages
- Timeout protection

## Technical Details

- **Session Management**: Uses `requests.Session()` for persistent connections
- **CSRF Protection**: Automatically extracts and includes CSRF tokens
- **Authentication**: Form-based login with BeautifulSoup parsing
- **API Format**: JSON request/response
- **Timeout Settings**: Configurable for slow networks

## Troubleshooting

### Connection Issues
- Verify the `BASE_URL` is correct and accessible
- Check if the LDR server is running
- Ensure network connectivity

### Authentication Failures
- Verify `USERNAME` and `PASSWORD` are correct
- Check if the account is active on the server

### Search Returns No Results
- Verify the `COLLECTION_ID` is correct
- Check if the collection contains documents
- Try different search queries

## License

[Choose your license]

## Contributing

Contributions are welcome! Please feel free to submit a Pull Request.

## Author

[Your Name/GitHub Username]
