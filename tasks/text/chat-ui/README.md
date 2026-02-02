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
=======
Jio Mind: Multi-Modal RAG AI Assistant

Jio Mind is a production-grade Retrieval-Augmented Generation (RAG) system designed to provide context-aware, verifiable AI responses. By integrating Qdrant Vector Database with high-performance Large Language Models (Llama-3.1-8B), this application ensures that AI responses are strictly grounded in local datasets.

![alt text](image.png)

1. Project Overview & Logic
The primary goal of this application is to solve the problem of AI "hallucination." It does this through a two-step process:

Retrieval Step: When a user asks a question, the system converts that question into a high-dimensional vector. It then searches the Qdrant Vector Database for the top 3 most relevant document segments.

Generation Step: These segments are passed to the LLM as "Truth Context." The LLM is instructed to generate a formatted response only using the provided information.

2. Component Architecture
Backend (Python/Flask)
Location: /backend/app.py

Embedding Model: BAAI/bge-base-en-v1.5 (Running via SentenceTransformers).

Orchestration: Manages the communication flow between the user, the Vector DB, and the LLM.

Streaming: Uses Server-Sent Events (SSE) to deliver text chunks to the UI as they are generated.

Vector Database (Qdrant)
Function: Stores and indexes high-dimensional embeddings of your documents.

Connection: The backend interacts with a retrieval service on port 7000 that queries the Qdrant collections.

LLM Service (vLLM/Llama)
Model: meta-llama/Llama-3.1-8B-Instruct.

Role: Acts as the reasoning engine that transforms raw retrieved data into a human-readable, formatted answer.

Frontend (Modern Web UI)
Location: /frontend/

UI Features:

Source References: A dynamic dropdown table that displays the exact document text and filenames retrieved from Qdrant.

Chat History: Full Save/Load/History management using browser localStorage.

Markdown Rendering: Uses marked.js to render bold text, lists, and code blocks.

3. Requirements & Dependencies
Infrastructure
Python: 3.8 or higher.

Qdrant Retrieval Service: Running on http://localhost:7000.

vLLM Inference Server: Running on http://localhost:8070.

Python Packages (backend/requirements.txt)
Plaintext

flask
flask-cors
requests
sentence-transformers
torch
4. Installation Steps
Step 1: Clone and Navigate
Bash

git clone <your-repo-link>
cd <repo-folder>
Step 2: Backend Environment Setup
Create a virtual environment to ensure dependency isolation.

Bash

cd backend
python3 -m venv .ui-venv
source .ui-venv/bin/activate
pip install flask flask-cors requests sentence-transformers torch
Step 3: Frontend Assets
Ensure your frontend/assets/ folder contains the following icons:

menu.png

user.png

agent.png

5. Detailed Deployment Guide
The application is designed to run as two independent background services.

A. Deploying the Backend
This service handles the logic, embeddings, and API requests. It runs on port 5431.

Bash

cd backend
source .ui-venv/bin/activate
# Start the server in the background and log output
nohup python app.py > app.log 2>&1 &
B. Deploying the Frontend
This serves the UI to the users. It runs on port 5678.

Bash

cd frontend
# Use Python's built-in HTTP server for background hosting
nohup python3 -m http.server 5678 > frontend.log 2>&1 &
6. Access and Verification
How to Access
Direct Access: If on the same network, navigate to http://<server-ip>:5678.

Port Forwarding: If working remotely, run this command on your local terminal:

Bash

ssh -L 5678:localhost:5678 -L 5431:localhost:5431 <username>@<server-ip>
Then, open http://localhost:5678 in your local browser.

Service Management Commands
Task	Command
Verify Backend	lsof -i :5431
Verify Frontend	lsof -i :5678
Check Backend Logs	tail -f backend/app.log
Stop a Service	kill -9 <PID>

Export to Sheets

7. Security & Limitations
Data Privacy: All retrieval happens locally via Qdrant.

Context Constraints: The assistant is strictly tuned to only answer based on retrieved documents. If the answer is not in the vector DB, it will inform the user.

© 2026 Intel. All rights reserved.