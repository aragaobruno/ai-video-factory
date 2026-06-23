# AI Video Factory: Automated Local Short Video Generator

An automated pipeline to generate faceless curio/short videos (TikTok, Reels, Shorts) or AI influencer videos using **local generative models** and consumer-grade hardware.

Designed and optimized to run multiple heavy models sequentially (LLMs, TTS, SD Checkpoints) on consumer GPUs with limited VRAM (e.g., NVIDIA RTX 4050 with 6GB VRAM) without encountering Out-Of-Memory (OOM) failures.

---

## 🚀 Key Features

*   **Multi-Agent Orchestration:** Coordinates scriptwriters (LLMs), voice acting (Kokoro TTS), captioning/whispering (Faster-Whisper), image generation (ComfyUI API), and video assembly (MoviePy).
*   **AI Influencer Support:** Integrates portrait generation and lipsyncing workflows.
*   **SRE-Grade Configuration:** Fully customizable via environment variables with fallbacks to remote cloud APIs (like Google Gemini API) when local servers are offline.
*   **Live Event Streaming:** Uses WebSockets to stream agent logs in real time to the frontend dashboard.
*   **Database Tracking:** Uses SQLite to store task states, niche profiles, and execution logs.

---

## 🧠 Hardware Optimization: 6GB VRAM Strategy

Running large models locally (Stable Diffusion checkpoints, LLMs, Voice Generation) simultaneously easily exceeds 12GB+ VRAM. This repository resolves this bottleneck via **sequential execution and hardware serialization**:

1.  **Serialized Pipeline Execution:** The background scheduler processes only one major GPU-intensive task at a time.
2.  **Model Offloading:**
    *   **LLM (LM Studio):** Configured to offload a specific number of layers to GPU VRAM and keep the rest in system RAM.
    *   **Kokoro TTS / Faster-Whisper:** Run in lightweight Docker containers that release GPU memory when idle, or configured to run on CPU if VRAM is fully claimed by ComfyUI.
    *   **ComfyUI API:** Loaded with VAE/checkpoint caching so it dynamically manages memory.
3.  **Local Services Mapping:**
    *   Kokoro TTS: `http://localhost:8880`
    *   Faster-Whisper: `http://localhost:9000`
    *   LM Studio: `http://localhost:1234`
    *   ComfyUI: `http://localhost:8188`

---

## 🛠️ System Architecture

```mermaid
graph TD
    User[Frontend Dashboard] -->|WebSocket / REST| FastAPI[FastAPI Backend]
    FastAPI -->|SQLite| DB[(autofactory.db)]
    
    FastAPI -->|1. Scriptwriting| LLM[LM Studio / Gemini API]
    FastAPI -->|2. Voice Synthesis| TTS[Kokoro TTS]
    FastAPI -->|3. Transcription| Whisper[Faster-Whisper]
    FastAPI -->|4. Asset Generation| SD[ComfyUI API]
    FastAPI -->|5. Video Rendering| MoviePy[MoviePy Engine]
    
    MoviePy -->|Result Clip| User
```

---

## 📂 Project Structure

```
├── backend/
│   ├── agents/
│   │   ├── influencer_agent.py   # Renders subtitles and runs image pipelines
│   │   └── publisher_agent.py    # Auto-upload to social networks (YouTube)
│   ├── resources/
│   │   └── default_driver.mp4    # Base video clip for mapping templates
│   ├── database.py               # SQLite tables configuration and seeds
│   └── main.py                   # FastAPI application & WebSockets logger
├── frontend/                     # Vite + Vanilla JS + Tailwind CSS dashboard
├── test_connections.py           # Helper script to audit local service ports
├── test_pipeline.py              # CLI testing tool to run a full generation cycle
├── pyproject.toml                # Poetry/UV backend dependencies configuration
└── package.json                  # Frontend packaging
```

---

## ⚙️ Setup and Installation

### 1. Requirements
*   **Python:** 3.11+ (recommended to manage via `uv` or `poetry`)
*   **Node.js:** 18+ (for frontend dashboard)
*   **Local APIs Running:**
    *   LM Studio (with a model like Llama-3-8B-Instruct loaded on port 1234)
    *   ComfyUI (running on port 8188 with `realisticVisionV60` in the models folder)
    *   Kokoro TTS (running on port 8880)
    *   Faster-Whisper (running on port 9000)

### 2. Backend Installation
Clone this repository and run the setup:
```bash
# Install dependencies and activate venv
uv venv
source .venv/bin/activate # On Windows: .venv\Scripts\activate
uv pip install -e .

# Test local service connections
python test_connections.py

# Run a CLI pipeline test
python test_pipeline.py
```

### 3. Running the Web Application
```bash
# Start FastAPI backend
python backend/main.py

# Start Frontend Vite server (in another terminal)
cd frontend
npm install
npm run dev
```

### 4. Configuration Variables
Define any overrides in a `.env` file at the root:
```env
LM_STUDIO_URL="http://localhost:1234/v1"
GEMINI_API_KEY="your-google-api-key-if-cloud-fallback-desired"
FONT_PATH="path/to/your/truetype-font.ttf"
```
