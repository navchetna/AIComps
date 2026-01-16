# Jio Mind: Multi-Modal RAG AI Assistant

Jio Mind is a production-grade **Retrieval-Augmented Generation (RAG)** system designed to deliver **context-aware and verifiable AI responses**.  
The system integrates a **Vector Database (Qdrant)** with **Large Language Models (LLaMA-3.1-8B)** to ensure all responses are strictly grounded in locally indexed data.

---

## Architecture Overview

> High-level system architecture for the Multi-Modal RAG pipeline.

![Jio Mind Architecture](image.png)

---

## 1. System Components

### 1.1 Backend Service (Python / Flask)
**Location:** `/backend/app.py`

#### Responsibilities
- API orchestration
- Query handling
- Embedding generation
- Retrieval coordination
- Streaming responses using **Server-Sent Events (SSE)**

**Embedding Model:**  
`BAAI/bge-base-en-v1.5`

---

### 1.2 Vector Database (Qdrant)

#### Purpose
- Stores high-dimensional document embeddings
- Enables fast similarity search and ranking

**Service Endpoint:**  
`http://localhost:7000`

---

### 1.3 LLM Inference Service (vLLM)

#### Details
- **Model:** `meta-llama/Llama-3.1-8B-Instruct`
- **Inference Framework:** vLLM
- Generates answers strictly from retrieved context

---

### 1.4 Frontend Web UI
**Location:** `/frontend/`

#### Features
- Chat-based interface
- Real-time streaming responses
- Source document visualization
- Chat session management (save/load/delete)
- Markdown rendering for formatted outputs

---

## 2. Requirements

### 2.1 Infrastructure
- **Python:** 3.10 or higher
- **Qdrant Retrieval Service:** `http://localhost:7000`
- **vLLM Inference Server:** `http://localhost:8070`

---

### 2.2 Backend Dependencies

```text
flask
flask-cors
requests
sentence-transformers
torch

---

**## 5. Installation, Setup, Deployment & Access **

**### Step 5.1: Clone the repository**

- git clone <repository-url>
- cd <repo-folder>

**### Step 5.2: Backend Setup**

- cd backend
- python3 -m venv .ui-venv
- source .ui-venv/bin/activate
- pip install flask flask-cors requests sentence-transformers torch
- pip list  # verify dependencies

**### Step 5.3: Frontend Assets**

 Ensure these files exist in frontend/assets/
 ├── menu.png
 ├── user.png
 └── agent.png

**### Step 5.4: Deploy Backend (Port 5431)**

- source .ui-venv/bin/activate
- nohup python app.py > app.log 2>&1 &
- lsof -i :5431   # verify backend is running
- tail -f app.log # monitor backend logs

**### Step 5.5: Deploy Frontend (Port 5678)**

- cd frontend
- nohup python3 -m http.server 5678 > frontend.log 2>&1 &
- lsof -i :5678   # verify frontend is running

**### Step 5.6: Access Application**
- Direct Access (same machine/network):
- http://<server-ip>:5678

-  Remote Access via SSH port forwarding:
- ssh -L 5678:localhost:5678 -L 5431:localhost:5431 <username>@<server-ip>
- Then open http://localhost:5678 in your local browser

**### Step 7: Service Management**
**- Verify Backend**
- lsof -i :5431
**- Verify Frontend**
- lsof -i :5678
**-  View Backend Logs**
- tail -f backend/app.log
**- Stop any service**
- kill -9 <PID>




