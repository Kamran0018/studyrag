# StudyRAG — QA & Test Automation Suite

Automated Quality Assurance (QA) and End-to-End Test Suite for **StudyRAG**, a Django-based Retrieval-Augmented Generation (RAG) document Q&A application.

---

## 🧪 QA Test Coverage Overview

The test suite uses **Pytest** and **pytest-django** to validate authentication, file upload boundary conditions, multi-user document isolation, RAG Q&A accuracy, page-level citations, evidence confidence scoring, and input validation.

### 1. End-to-End QA Suite (`tests/test_qa_suite.py` — 30 Test Cases)

| Category | Test IDs | What is Tested |
| :--- | :--- | :--- |
| **Authentication** | `AUTH-01` – `AUTH-06` | Valid login, wrong password error, unauthenticated redirect, blank username/password validation, logout session invalidation |
| **Upload & Boundaries** | `UP-01` – `UP-10` | Valid PDF/DOCX upload, unsupported `.txt` rejection, 10 MB boundary (`+1 byte`, `-1 byte`, exact `10 MB`), empty submission, zero-byte PDF, corrupt PDF recovery, multi-file upload |
| **Document Management** | `DOC-01` – `DOC-04` | Persistence across refresh & re-login, per-user private document isolation, switching active documents |
| **RAG Chat & Grounding** | `CHAT-01` – `CHAT-05` | Grounded answers from PDF/DOCX, multi-document isolation, missing-info handling, sequential chat history |
| **Citations, Scoring & Summary** | `CITE-01`, `SCORE-01`, `SUM-01` | Page-accurate PDF citations, numeric Evidence Confidence Score (`0–100`), document briefing/summary generation |
| **Input Validation** | `VAL-01` – `VAL-02` | Blank question blocking, whitespace-only question rejection |

### 2. Module & Integration Tests (`tests/`)
- `tests/test_accounts.py` — User registration, login, and profile flows
- `tests/test_chatbot.py` — Chat views, briefing regeneration, and citation detail APIs
- `tests/test_chunker.py` — Document text chunking logic
- `tests/test_loader.py` — PDF & DOCX extraction
- `tests/test_groq.py` — Multi-key LLM API pooling & `429` rate-limit failover

---

## 🚀 Running the Tests

### 1. Setup Environment
```bash
# Activate virtual environment (Windows)
.\venv\Scripts\activate

# Install dependencies
pip install -r requirements.txt
```

### 2. Run Full Test Suite
```bash
pytest -v
```

### 3. Run the 30-Case QA Suite Only
```bash
pytest tests/test_qa_suite.py -v
```

### 4. Run Django System Check
```bash
python manage.py check
```

---

## 📂 QA Project Structure

```text
Studyrag/
├── tests/
│   ├── conftest.py          # Isolated temporary MEDIA_ROOT fixture
│   ├── test_qa_suite.py     # 30-case E2E QA suite (AUTH, UP, DOC, CHAT, CITE, SCORE, SUM, VAL)
│   ├── test_accounts.py     # Account & auth tests
│   ├── test_chatbot.py      # Chatbot & citation API tests
│   ├── test_chunker.py      # Chunking unit tests
│   ├── test_groq.py         # LLM API failover & rate-limit tests
│   └── test_loader.py       # PDF/DOCX loader tests
├── accounts/                # Authentication app under test
├── chatbot/                 # Document upload & chat app under test
├── rag/                     # RAG pipeline under test
├── pytest.ini               # Pytest & Django settings configuration
└── requirements.txt         # Project & QA dependencies
```
