import io
from unittest.mock import patch

import docx
import pytest
from django.contrib.auth import get_user_model
from django.core.files.uploadedfile import SimpleUploadedFile

User = get_user_model()
from django.test import Client
from django.urls import reverse

from chatbot.models import ChatMessage, Document


def make_pdf_bytes(pages_text: list[str], target_size: int | None = None) -> bytes:
    """Create a minimal valid PDF with one page per string in pages_text."""
    objects: list[bytes] = []

    # 1: Catalog, 2: Pages, 3: Font
    num_pages = len(pages_text)
    kids = " ".join(f"{4 + i * 2} 0 R" for i in range(num_pages))
    objects.append(b"1 0 obj\n<< /Type /Catalog /Pages 2 0 R >>\nendobj\n")
    objects.append(f"2 0 obj\n<< /Type /Pages /Kids [{kids}] /Count {num_pages} >>\nendobj\n".encode())
    objects.append(b"3 0 obj\n<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>\nendobj\n")

    for i, text in enumerate(pages_text):
        page_obj_num = 4 + i * 2
        content_obj_num = 5 + i * 2
        safe_text = (
            text.replace("\\", "\\\\")
            .replace("(", "\\(")
            .replace(")", "\\)")
            .encode("latin-1", errors="replace")
            .decode("latin-1")
        )
        stream = f"BT\n/F1 12 Tf\n72 720 Td\n({safe_text}) Tj\nET\n".encode("latin-1")
        objects.append(
            f"{page_obj_num} 0 obj\n<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] "
            f"/Resources << /Font << /F1 3 0 R >> >> /Contents {content_obj_num} 0 R >>\nendobj\n".encode()
        )
        objects.append(
            f"{content_obj_num} 0 obj\n<< /Length {len(stream)} >>\nstream\n".encode()
            + stream
            + b"endstream\nendobj\n"
        )

    buf = io.BytesIO()
    buf.write(b"%PDF-1.4\n")
    offsets = [0]
    for obj in objects:
        offsets.append(buf.tell())
        buf.write(obj)

    xref_pos = buf.tell()
    buf.write(f"xref\n0 {len(objects) + 1}\n".encode())
    buf.write(b"0000000000 65535 f \n")
    for off in offsets[1:]:
        buf.write(f"{off:010d} 00000 n \n".encode())

    buf.write(
        f"trailer\n<< /Size {len(objects) + 1} /Root 1 0 R >>\nstartxref\n{xref_pos}\n%%EOF\n".encode()
    )
    raw = buf.getvalue()

    if target_size is not None:
        if len(raw) > target_size:
            raise ValueError(f"Base PDF size {len(raw)} already exceeds target_size {target_size}")
        padding = target_size - len(raw)
        raw = raw + (b"%" * padding)

    return raw


def make_docx_bytes(paragraphs: list[str]) -> bytes:
    doc = docx.Document()
    for p in paragraphs:
        doc.add_paragraph(p)
    buf = io.BytesIO()
    doc.save(buf)
    return buf.getvalue()


def _mock_briefing(document):
    full_text = "\n".join(c.text for c in document.chunks.all())
    return {
        "summary": f"Summary for {document.title}: {full_text[:150]}",
        "key_concepts": ["Workshop", "Details"],
        "key_definitions": [],
        "suggested_questions": ["What is the workshop fee?"],
    }


def _mock_answer(document, question, language="english"):
    chunks = list(document.chunks.all().order_by("chunk_index"))
    full_text = "\n".join(c.text for c in chunks)
    q_lower = question.lower()

    if "instructor" in q_lower and "instructor" not in full_text.lower():
        return {
            "answer": "The instructor's name is not available in the provided document.",
            "sources": [],
            "evidence": {"score": 15, "strength": "Limited"},
        }

    if "fee" in q_lower:
        for c in chunks:
            if "750" in c.text:
                return {
                    "answer": "The workshop fee is ₹750.",
                    "sources": [{"page": c.page, "chunk_index": c.chunk_index, "snippet": c.text}],
                    "evidence": {"score": 92, "strength": "Strong"},
                }
            if "900" in c.text:
                return {
                    "answer": "The workshop fee is ₹900.",
                    "sources": [{"page": c.page, "chunk_index": c.chunk_index, "snippet": c.text}],
                    "evidence": {"score": 92, "strength": "Strong"},
                }

    if "city" in q_lower and "patna" in full_text.lower():
        return {
            "answer": "The workshop city is Patna.",
            "sources": [{"page": chunks[0].page, "chunk_index": 0, "snippet": chunks[0].text}],
            "evidence": {"score": 95, "strength": "Strong"},
        }

    return {
        "answer": f"Grounded answer for: {question}",
        "sources": [{"page": chunks[0].page, "chunk_index": 0, "snippet": chunks[0].text}] if chunks else [],
        "evidence": {"score": 80, "strength": "Strong"},
    }


@pytest.mark.django_db
class TestQASuite:
    def setup_method(self):
        self.user_a = User.objects.create_user(username="user_a", email="user_a@example.com", password="Password123!")
        self.user_b = User.objects.create_user(username="user_b", email="user_b@example.com", password="Password123!")
        self.upload_url = reverse("document_upload")
        self.login_url = reverse("accounts:login")
        self.logout_url = reverse("accounts:logout")

    # ─── AUTH-01 to AUTH-06 ────────────────────────────────────────────────────

    def test_auth_01_valid_login_opens_workspace(self):
        client = Client()
        resp = client.post(self.login_url, {"username": "user_a", "password": "Password123!"}, follow=True)
        assert resp.status_code == 200
        ws = client.get(self.upload_url)
        assert ws.status_code == 200
        assert b'type="file"' in ws.content

    def test_auth_02_wrong_password_shows_error_and_stays_logged_out(self):
        client = Client()
        resp = client.post(self.login_url, {"username": "user_a", "password": "WrongPassword!"})
        assert resp.status_code == 200
        assert not resp.wsgi_request.user.is_authenticated
        assert b"Please enter a correct username and password" in resp.content or b"error" in resp.content.lower()

    def test_auth_03_unauthenticated_workspace_redirects_to_login(self):
        client = Client()
        resp = client.get(self.upload_url)
        assert resp.status_code == 302
        assert self.login_url in resp.url

    def test_auth_04_blank_username_validation(self):
        client = Client()
        resp = client.post(self.login_url, {"username": "", "password": "Password123!"})
        assert resp.status_code == 200
        assert not resp.wsgi_request.user.is_authenticated

    def test_auth_05_blank_password_validation(self):
        client = Client()
        resp = client.post(self.login_url, {"username": "user_a", "password": ""})
        assert resp.status_code == 200
        assert not resp.wsgi_request.user.is_authenticated

    def test_auth_06_logout_invalidates_session(self):
        client = Client()
        client.force_login(self.user_a)
        client.get(self.logout_url)
        resp = client.get(self.upload_url)
        assert resp.status_code == 302
        assert self.login_url in resp.url

    # ─── UP-01 to UP-10 ────────────────────────────────────────────────────────

    @patch("chatbot.views.generate_document_briefing", side_effect=_mock_briefing)
    def test_up_01_valid_pdf_upload(self, _mock_br):
        client = Client()
        client.force_login(self.user_a)
        pdf = SimpleUploadedFile("notes.pdf", make_pdf_bytes(["Workshop fee is 750."]), content_type="application/pdf")
        resp = client.post(self.upload_url, {"file": pdf}, follow=True)
        assert resp.status_code == 200
        assert Document.objects.filter(user=self.user_a, title="notes.pdf").exists()

    @patch("chatbot.views.generate_document_briefing", side_effect=_mock_briefing)
    def test_up_02_valid_docx_upload(self, _mock_br):
        client = Client()
        client.force_login(self.user_a)
        doc_file = SimpleUploadedFile(
            "notes.docx",
            make_docx_bytes(["The workshop city is Patna."]),
            content_type="application/vnd.openxmlformats-officedocument.wordprocessingml.document",
        )
        resp = client.post(self.upload_url, {"file": doc_file}, follow=True)
        assert resp.status_code == 200
        assert Document.objects.filter(user=self.user_a, title="notes.docx").exists()

    def test_up_03_unsupported_txt_rejected(self):
        client = Client()
        client.force_login(self.user_a)
        txt = SimpleUploadedFile("notes.txt", b"Hello world", content_type="text/plain")
        resp = client.post(self.upload_url, {"file": txt}, follow=True)
        assert resp.status_code == 200
        assert not Document.objects.filter(user=self.user_a, title="notes.txt").exists()

    def test_up_04_one_byte_over_limit_rejected(self):
        client = Client()
        client.force_login(self.user_a)
        limit = 10 * 1024 * 1024
        pdf = SimpleUploadedFile("over.pdf", make_pdf_bytes(["Over limit"], target_size=limit + 1), content_type="application/pdf")
        resp = client.post(self.upload_url, {"file": pdf}, follow=True)
        assert resp.status_code == 200
        assert not Document.objects.filter(user=self.user_a, title="over.pdf").exists()

    @patch("chatbot.views.generate_document_briefing", side_effect=_mock_briefing)
    def test_up_05_one_byte_under_limit_accepted(self, _mock_br):
        client = Client()
        client.force_login(self.user_a)
        limit = 10 * 1024 * 1024
        pdf = SimpleUploadedFile("under.pdf", make_pdf_bytes(["Under limit"], target_size=limit - 1), content_type="application/pdf")
        resp = client.post(self.upload_url, {"file": pdf}, follow=True)
        assert resp.status_code == 200
        assert Document.objects.filter(user=self.user_a, title="under.pdf").exists()

    @patch("chatbot.views.generate_document_briefing", side_effect=_mock_briefing)
    def test_up_06_exact_max_limit_accepted(self, _mock_br):
        client = Client()
        client.force_login(self.user_a)
        limit = 10 * 1024 * 1024
        pdf = SimpleUploadedFile("exact.pdf", make_pdf_bytes(["Exact limit"], target_size=limit), content_type="application/pdf")
        resp = client.post(self.upload_url, {"file": pdf}, follow=True)
        assert resp.status_code == 200
        assert Document.objects.filter(user=self.user_a, title="exact.pdf").exists()

    def test_up_07_no_file_selected_blocked(self):
        client = Client()
        client.force_login(self.user_a)
        before = Document.objects.count()
        resp = client.post(self.upload_url, {}, follow=True)
        assert resp.status_code == 200
        assert Document.objects.count() == before

    def test_up_08_zero_byte_pdf_rejected(self):
        client = Client()
        client.force_login(self.user_a)
        pdf = SimpleUploadedFile("empty.pdf", b"", content_type="application/pdf")
        resp = client.post(self.upload_url, {"file": pdf}, follow=True)
        assert resp.status_code == 200
        assert not Document.objects.filter(user=self.user_a, title="empty.pdf").exists()

    def test_up_09_corrupt_pdf_shows_error_and_workspace_usable(self):
        client = Client()
        client.force_login(self.user_a)
        pdf = SimpleUploadedFile("corrupt.pdf", b"not a valid pdf content %%%%", content_type="application/pdf")
        resp = client.post(self.upload_url, {"file": pdf}, follow=True)
        assert resp.status_code == 200
        assert not Document.objects.filter(user=self.user_a, title="corrupt.pdf").exists()
        assert b'type="file"' in client.get(self.upload_url).content

    @patch("chatbot.views.generate_document_briefing", side_effect=_mock_briefing)
    def test_up_10_two_pdfs_different_filenames(self, _mock_br):
        client = Client()
        client.force_login(self.user_a)
        pdf1 = SimpleUploadedFile("a.pdf", make_pdf_bytes(["Doc A"]), content_type="application/pdf")
        pdf2 = SimpleUploadedFile("b.pdf", make_pdf_bytes(["Doc B"]), content_type="application/pdf")
        client.post(self.upload_url, {"file": pdf1})
        client.post(self.upload_url, {"file": pdf2})
        ws = client.get(self.upload_url)
        assert b"a.pdf" in ws.content
        assert b"b.pdf" in ws.content

    # ─── DOC-01 to DOC-04 ──────────────────────────────────────────────────────

    @patch("chatbot.views.generate_document_briefing", side_effect=_mock_briefing)
    def test_doc_01_and_02_persists_across_refresh_and_relogin(self, _mock_br):
        client = Client()
        client.post(self.login_url, {"username": "user_a", "password": "Password123!"})
        pdf = SimpleUploadedFile("persist.pdf", make_pdf_bytes(["Persistent doc"]), content_type="application/pdf")
        client.post(self.upload_url, {"file": pdf})
        # DOC-01: refresh
        assert b"persist.pdf" in client.get(self.upload_url).content
        # DOC-02: logout & relogin
        client.get(self.logout_url)
        client.post(self.login_url, {"username": "user_a", "password": "Password123!"})
        assert b"persist.pdf" in client.get(self.upload_url).content

    @patch("chatbot.views.generate_document_briefing", side_effect=_mock_briefing)
    def test_doc_03_user_isolation(self, _mock_br):
        c_a = Client()
        c_a.force_login(self.user_a)
        pdf = SimpleUploadedFile("secret_a.pdf", make_pdf_bytes(["Private A"]), content_type="application/pdf")
        c_a.post(self.upload_url, {"file": pdf})

        c_b = Client()
        c_b.force_login(self.user_b)
        ws_b = c_b.get(self.upload_url)
        assert b"secret_a.pdf" not in ws_b.content

    @patch("chatbot.views.generate_document_briefing", side_effect=_mock_briefing)
    def test_doc_04_switch_active_document(self, _mock_br):
        client = Client()
        client.force_login(self.user_a)
        client.post(self.upload_url, {"file": SimpleUploadedFile("PDF_A.pdf", make_pdf_bytes(["A"]), content_type="application/pdf")})
        client.post(self.upload_url, {"file": SimpleUploadedFile("PDF_B.pdf", make_pdf_bytes(["B"]), content_type="application/pdf")})
        doc_a = Document.objects.get(user=self.user_a, title="PDF_A.pdf")
        doc_b = Document.objects.get(user=self.user_a, title="PDF_B.pdf")
        assert b"PDF_A.pdf" in client.get(reverse("document_chat", args=[doc_a.id])).content
        assert b"PDF_B.pdf" in client.get(reverse("document_chat", args=[doc_b.id])).content

    # ─── CHAT-01 to CHAT-05, CITE-01, SCORE-01, SUM-01, VAL-01, VAL-02 ─────────

    @patch("chatbot.views.generate_document_briefing", side_effect=_mock_briefing)
    @patch("chatbot.views.answer_document_question", side_effect=_mock_answer)
    def test_chat_01_to_05_cite_score_sum_val(self, _mock_ans, _mock_br):
        client = Client()
        client.force_login(self.user_a)

        # Upload PDF A (fee ₹750 on page 2)
        pdf_a = SimpleUploadedFile(
            "PDF_A.pdf",
            make_pdf_bytes(["Welcome to the workshop.", "The workshop fee is Rs 750."]),
            content_type="application/pdf",
        )
        client.post(self.upload_url, {"file": pdf_a})
        doc_a = Document.objects.get(user=self.user_a, title="PDF_A.pdf")

        # Upload PDF B (fee ₹900)
        pdf_b = SimpleUploadedFile(
            "PDF_B.pdf",
            make_pdf_bytes(["The workshop fee is Rs 900."]),
            content_type="application/pdf",
        )
        client.post(self.upload_url, {"file": pdf_b})
        doc_b = Document.objects.get(user=self.user_a, title="PDF_B.pdf")

        # Upload DOCX (city Patna)
        docx_c = SimpleUploadedFile(
            "city.docx",
            make_docx_bytes(["The workshop city is Patna."]),
            content_type="application/vnd.openxmlformats-officedocument.wordprocessingml.document",
        )
        client.post(self.upload_url, {"file": docx_c})
        doc_c = Document.objects.get(user=self.user_a, title="city.docx")

        chat_a_url = reverse("document_chat", args=[doc_a.id])
        chat_b_url = reverse("document_chat", args=[doc_b.id])
        chat_c_url = reverse("document_chat", args=[doc_c.id])

        # CHAT-01, CITE-01, SCORE-01
        r1 = client.post(chat_a_url, {"question": "What is the workshop fee?"}, HTTP_X_REQUESTED_WITH="XMLHttpRequest")
        d1 = r1.json()
        assert d1["success"] is True
        assert "750" in d1["answer"]
        assert d1["sources"][0]["page"] == "2"
        score = d1["evidence"]["score"]
        assert isinstance(score, (int, float)) and 0 <= score <= 100

        # CHAT-02
        r2 = client.post(chat_b_url, {"question": "What is the workshop fee?"}, HTTP_X_REQUESTED_WITH="XMLHttpRequest")
        assert "900" in r2.json()["answer"]

        # CHAT-03
        r3 = client.post(chat_c_url, {"question": "What is the workshop city?"}, HTTP_X_REQUESTED_WITH="XMLHttpRequest")
        assert "Patna" in r3.json()["answer"]

        # CHAT-04
        r4 = client.post(chat_a_url, {"question": "Who is the instructor?"}, HTTP_X_REQUESTED_WITH="XMLHttpRequest")
        assert "not available" in r4.json()["answer"].lower()

        # CHAT-05: Two questions sequentially, both preserved
        assert ChatMessage.objects.filter(document=doc_a).count() == 2
        page_html = client.get(chat_a_url).content.decode("utf-8")
        assert "What is the workshop fee?" in page_html
        assert "Who is the instructor?" in page_html

        # SUM-01: Summary / briefing
        client.post(reverse("document_regenerate_briefing", args=[doc_a.id]))
        doc_a.refresh_from_db()
        assert doc_a.briefing["summary"]
        assert "750" in doc_a.briefing["summary"]

        # VAL-01: Blank question
        before_count = ChatMessage.objects.filter(document=doc_a).count()
        r_blank = client.post(chat_a_url, {"question": ""}, HTTP_X_REQUESTED_WITH="XMLHttpRequest")
        assert r_blank.status_code == 400
        assert ChatMessage.objects.filter(document=doc_a).count() == before_count

        # VAL-02: Spaces-only question
        r_spaces = client.post(chat_a_url, {"question": "    "}, HTTP_X_REQUESTED_WITH="XMLHttpRequest")
        assert r_spaces.status_code == 400
        assert ChatMessage.objects.filter(document=doc_a).count() == before_count
