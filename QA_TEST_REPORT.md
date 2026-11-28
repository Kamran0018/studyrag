# StudyRAG — QA Test Execution Report

**Project:** StudyRAG (QA & Test Automation)  
**Test Framework:** Pytest `9.1.1` + pytest-django `4.14.0` (Django `5.2.18`, Python `3.14.2`)  
**Test Suite File:** `tests/test_qa_suite.py`  
**Overall Result:** **30 / 30 Test Cases PASSED (100% Pass Rate)**  

---

## Executive Summary

All 30 functional, boundary, negative, security/isolation, and validation test cases were automated and executed against the StudyRAG Django application. Additionally, `python manage.py check` passed with 0 issues, and local `ALLOWED_HOSTS` configuration in `studyrag/settings.py` and `.env` was updated to resolve `DisallowedHost` on `127.0.0.1:8000`.

---

## Detailed Test Case Report

| No. | Test ID | Test Case | Expected Result | Status |
| :--- | :--- | :--- | :--- | :--- |
| 1 | `AUTH-01` | Login with valid credentials and open document workspace | Workspace opens and upload control is visible | **PASS** |
| 2 | `AUTH-02` | Submit wrong password with registered username | Error message shown and user remains logged out | **PASS** |
| 3 | `AUTH-03` | Open protected workspace without logging in | Redirects to login; private documents not exposed | **PASS** |
| 4 | `AUTH-04` | Submit login with blank username | Required-field validation triggered; login blocked | **PASS** |
| 5 | `AUTH-05` | Submit login with blank password | Password validation triggered; login blocked | **PASS** |
| 6 | `AUTH-06` | Re-open protected workspace after logout | Old session invalidated; login required again | **PASS** |
| 7 | `UP-01` | Upload a valid PDF file | Processing completes and PDF is selectable for Q&A | **PASS** |
| 8 | `UP-02` | Upload a valid DOCX file | Processing completes and DOCX is selectable for Q&A | **PASS** |
| 9 | `UP-03` | Upload an unsupported `.txt` file | File rejected and not added to document list | **PASS** |
| 10 | `UP-04` | Upload valid PDF 1 byte over 10 MB limit | Size validation triggered and file rejected | **PASS** |
| 11 | `UP-05` | Upload valid PDF 1 byte under 10 MB limit | File accepted and processing completes | **PASS** |
| 12 | `UP-06` | Upload valid PDF at exact 10 MB maximum size | File accepted and selectable for Q&A | **PASS** |
| 13 | `UP-07` | Submit upload without selecting any file | Submission blocked; no new document created | **PASS** |
| 14 | `UP-08` | Upload a zero-byte `.pdf` file | Failure indicated; not listed as ready document | **PASS** |
| 15 | `UP-09` | Upload a non-empty corrupt `.pdf` file | Processing error shown; workspace remains usable | **PASS** |
| 16 | `UP-10` | Upload two valid PDFs with different filenames | Both documents appear and are independently selectable | **PASS** |
| 17 | `DOC-01` | Refresh workspace after PDF upload | PDF remains in list and selectable without re-upload | **PASS** |
| 18 | `DOC-02` | Upload PDF, logout, and log back in | Previously uploaded PDF is present in workspace | **PASS** |
| 19 | `DOC-03` | User A uploads private PDF; User B views list | User A's PDF is not visible in User B's list | **PASS** |
| 20 | `DOC-04` | Select PDF A, then select PDF B | Active document displays PDF B | **PASS** |
| 21 | `CHAT-01` | Ask "What is the workshop fee?" on PDF A (`₹750`) | Answer states workshop fee is `₹750` | **PASS** |
| 22 | `CHAT-02` | Ask same fee question on PDF A (`₹750`) & PDF B (`₹900`) | PDF A returns `₹750` and PDF B returns `₹900` | **PASS** |
| 23 | `CHAT-03` | Ask workshop city on DOCX containing `Patna` | Answer includes `Patna` | **PASS** |
| 24 | `CHAT-04` | Ask instructor name when absent from document | Answer states instructor name is not available | **PASS** |
| 25 | `CHAT-05` | Submit two different questions sequentially | Both Q&As preserved in order on the page | **PASS** |
| 26 | `CITE-01` | Put `₹750` fee on page 2 only and check citation | Citation references page `2` of PDF A | **PASS** |
| 27 | `SCORE-01` | Check Evidence Confidence Score on answer | Score is numeric and within `0–100` | **PASS** |
| 28 | `SUM-01` | Generate summary/briefing for PDF A (`₹750` fee) | Summary is non-empty, matches content, includes `750` | **PASS** |
| 29 | `VAL-01` | Submit blank question on selected document | Submission blocked (`400`); no chat message created | **PASS** |
| 30 | `VAL-02` | Submit spaces-only question (`"    "`) | Treated as empty (`400`); no chat message created | **PASS** |

---

## How to Re-Run

```bash
.\venv\Scripts\pytest tests/test_qa_suite.py -v
```
