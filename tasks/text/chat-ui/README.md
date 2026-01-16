# UI Development and Backend Integration : Multi-Modal RAG AI Assistant

This implementation is a production-grade **Retrieval-Augmented Generation (RAG)** system designed to deliver **context-aware and verifiable AI responses**. The system integrates a **Vector Database (Qdrant)** with **Large Language Models (Llama-3.1-8B)** to ensure all responses are strictly grounded in locally indexed data.

---

## UI Screen

> ![Jio Mind Architecture](image.png)


---

## 1. System Components

### 1.1 Backend Service (Python / Flask)
**Location:** `/backend/app.py`
**Responsibilities:**
* API orchestration and query handling
* Embedding generation using `BAAI/bge-base-en-v1.5`
* Retrieval coordination with Qdrant
* Streaming responses using **Server-Sent Events (SSE)**

### 1.2 Vector Database (Qdrant)
**Purpose:**
* Stores high-dimensional document embeddings
* Enables fast similarity search and ranking
**Service Endpoint:** `http://localhost:7000`

### 1.3 LLM Inference Service (vLLM)
**Details:**
* **Model:** `meta-llama/Llama-3.1-8B-Instruct`
* **Inference Framework:** vLLM
* Generates answers strictly from retrieved context

### 1.4 Frontend Web UI
**Location:** `/frontend/`
**Features:**
* Real-time streaming chat interface
* Source document visualization via interactive tables
* Local session management (save/load/delete)

---

## 2. Requirements

### 2.1 Infrastructure
* **Python:** 3.10 or higher
* **Qdrant Retrieval Service:** `http://localhost:7000`
* **vLLM Inference Server:** `http://localhost:8070`

### 2.2 Backend Dependencies
The following must be installed in your environment:
* `flask`
* `flask-cors`
* `requests`
* `sentence-transformers`
* `torch`

---

## 3. Installation, Setup, Deployment & Access

### 3.1 Clone and Environment Setup
* `git clone <repository-url>`
* `cd <repo-folder>/backend`
* `python3 -m venv .ui-venv`
* `source .ui-venv/bin/activate`
* `pip install flask flask-cors requests sentence-transformers torch`

### 3.2 Asset Verification
Ensure these files exist in `frontend/assets/`:
* `menu.png`
* `user.png`
* `agent.png`

### 3.3 Backend Deployment (Port 5431)
* `source .ui-venv/bin/activate`
* `nohup python app.py > app.log 2>&1 &`
* `lsof -i :5431` # Verify backend is running
* `tail -f app.log` # Monitor backend logs

### 3.4 Frontend Deployment (Port 5678)
* `cd ../frontend`
* `nohup python3 -m http.server 5678 > frontend.log 2>&1 &`
* `lsof -i :5678` # Verify frontend is running

### 3.5 Accessing the Application
* **Direct Access:** Navigate to `http://<server-ip>:5678`
* **Remote Access (SSH Tunnel):**
  `ssh -L 5678:localhost:5678 -L 5431:localhost:5431 <username>@<server-ip>`
  Then open `http://localhost:5678` in your browser.

### 3.6 Service Management
* **Verify Backend:** `lsof -i :5431`
* **Verify Frontend:** `lsof -i :5678`
* **View Logs:** `tail -f backend/app.log`
* **Stop Services:** `kill -9 <PID>`

---

**© 2026 Intel. All rights reserved.**
