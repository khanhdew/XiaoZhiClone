# XiaoZhi Voice Assistant

A WebSocket-based voice assistant server with ASR (Speech-to-Text), LLM, and TTS (Text-to-Speech) capabilities.

## Features

- 🎤 **ASR (Speech-to-Text)**: Using faster-whisper for accurate transcription
- 🤖 **LLM Integration**: OpenAI-compatible API (supports Ollama, vLLM, OpenAI, etc.)
- 🔊 **TTS (Text-to-Speech)**: Using Coqui XTTS for natural speech synthesis
- 📡 **WebSocket Streaming**: Real-time bidirectional audio streaming with Opus codec
- 🎛️ **Admin UI**: Web interface for managing LLM providers and settings

## Architecture

```
Client (Audio) → WebSocket → ASR (faster-whisper) → LLM (OpenAI API) → TTS (XTTS) → WebSocket → Client (Audio)
```

## Quick Start

### Prerequisites

- Python 3.11+
- CUDA-capable GPU (recommended)
- Ollama or other OpenAI-compatible LLM provider

### Installation

1. Clone the repository:
```bash
git clone <repository-url>
cd XiaoZhiClone
```

2. Create virtual environment:
```bash
python -m venv venv
source venv/bin/activate  # Linux/Mac
# or
.\venv\Scripts\activate  # Windows
```

3. Install dependencies:
```bash
pip install -r requirements.txt
```

4. Create environment file:
```bash
cp .env.example .env
# Edit .env with your settings
```

5. Start the server:
```bash
python main.py
```

6. Open Admin UI: http://localhost:8000

### Using Docker

```bash
# Build and run
docker-compose up -d

# With Ollama
docker-compose --profile ollama up -d
```

## Configuration

### Environment Variables

| Variable | Default | Description |
|----------|---------|-------------|
| `HOST` | 0.0.0.0 | Server host |
| `PORT` | 8000 | Server port |
| `DEBUG` | true | Debug mode |
| `ASR_MODEL_SIZE` | base | Whisper model size (tiny/base/small/medium/large-v3) |
| `ASR_DEVICE` | auto | ASR device (cuda/cpu/auto) |
| `TTS_MODEL` | xtts_v2 | TTS model |
| `TTS_DEVICE` | cuda | TTS device (cuda/cpu) |

## WebSocket Protocol

### Client → Server

```json
// Start listening
{"type": "start_listening"}

// Send audio chunk (base64 encoded)
{"type": "audio", "data": "<base64>", "format": "opus", "sample_rate": 16000}

// Stop listening and process
{"type": "stop_listening"}

// Send text directly (skip ASR)
{"type": "text", "content": "Hello!"}

// Configure session
{"type": "config", "model": "llama3.2", "language": "vi"}
```

### Server → Client

```json
// Transcription result
{"type": "transcription", "text": "Xin chào"}

// LLM response chunks
{"type": "llm_chunk", "text": "Xin", "is_final": false}
{"type": "llm_chunk", "text": "", "is_final": true}

// Audio response chunks
{"type": "audio_response", "data": "<base64>", "format": "opus", "is_final": false}

// Status updates
{"type": "status", "status": "listening|processing|speaking|idle"}

// Error
{"type": "error", "message": "Error description"}
```

## API Endpoints

### Admin API

| Method | Endpoint | Description |
|--------|----------|-------------|
| GET | `/api/admin/providers` | List all providers |
| POST | `/api/admin/providers` | Add new provider |
| PUT | `/api/admin/providers/{id}` | Update provider |
| DELETE | `/api/admin/providers/{id}` | Delete provider |
| POST | `/api/admin/providers/{id}/fetch-models` | Fetch models from provider |
| POST | `/api/admin/providers/test-connection` | Test provider connection |
| GET | `/api/admin/models` | List all models |
| POST | `/api/admin/models/set-default` | Set default model |
| GET | `/api/admin/settings` | Get settings |
| PUT | `/api/admin/settings/{key}` | Update setting |

## Test Client

```bash
# Interactive mode
python clients/test_client.py -i

# Send text
python clients/test_client.py --text "Xin chào"

# Send audio file
python clients/test_client.py --audio input.wav
```

## Project Structure

```
XiaoZhiClone/
├── main.py              # FastAPI entry point
├── config.py            # Configuration
├── requirements.txt     # Dependencies
├── Dockerfile          # Docker build
├── docker-compose.yml  # Docker Compose
│
├── api/                # REST API
│   ├── admin.py       # Admin endpoints
│   └── schemas.py     # Pydantic schemas
│
├── database/          # Database
│   ├── db.py         # SQLAlchemy setup
│   └── models.py     # ORM models
│
├── modules/           # Core modules
│   ├── asr.py        # Speech-to-Text
│   ├── llm.py        # LLM client
│   └── tts.py        # Text-to-Speech
│
├── handlers/          # WebSocket
│   └── websocket_handler.py
│
├── models/            # Message models
│   └── messages.py
│
├── utils/             # Utilities
│   └── audio.py      # Audio codec
│
├── static/            # Admin UI
│   ├── index.html
│   ├── css/
│   └── js/
│
└── clients/           # Test clients
    └── test_client.py
```

## License

MIT License
