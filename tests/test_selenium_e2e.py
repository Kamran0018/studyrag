from pathlib import Path
from unittest.mock import patch

import pytest
from django.contrib.auth import get_user_model
from selenium import webdriver
from selenium.webdriver.chrome.options import Options
from selenium.webdriver.common.by import By
from selenium.webdriver.support import expected_conditions as EC
from selenium.webdriver.support.ui import WebDriverWait

from tests.test_qa_suite import make_pdf_bytes, _mock_answer, _mock_briefing

User = get_user_model()


@pytest.fixture
def chrome_driver():
    options = Options()
    options.add_argument("--headless=new")
    options.add_argument("--no-sandbox")
    options.add_argument("--disable-dev-shm-usage")
    options.add_argument("--window-size=1280,900")
    driver = webdriver.Chrome(options=options)
    driver.implicitly_wait(5)
    yield driver
    driver.quit()


@pytest.mark.django_db(transaction=True)
class TestSeleniumE2E:
    def setup_method(self):
        self.user = User.objects.create_user(
            username="selenium_qa",
            email="selenium_qa@example.com",
            password="Password123!",
        )

    def test_selenium_unauthenticated_redirects_to_login(self, live_server, chrome_driver):
        chrome_driver.get(f"{live_server.url}/chatbot/upload/")
        WebDriverWait(chrome_driver, 5).until(EC.url_contains("/accounts/login/"))
        assert "/accounts/login/" in chrome_driver.current_url

    def test_selenium_login_and_workspace_loads(self, live_server, chrome_driver):
        chrome_driver.get(f"{live_server.url}/accounts/login/")
        chrome_driver.find_element(By.NAME, "username").send_keys("selenium_qa")
        chrome_driver.find_element(By.NAME, "password").send_keys("Password123!")
        chrome_driver.find_element(By.CSS_SELECTOR, "button[type='submit']").click()

        chrome_driver.get(f"{live_server.url}/chatbot/upload/")
        file_input = WebDriverWait(chrome_driver, 5).until(
            EC.presence_of_element_located((By.CSS_SELECTOR, "input[type='file']"))
        )
        assert file_input is not None

    def test_selenium_invalid_login_stays_on_login(self, live_server, chrome_driver):
        chrome_driver.get(f"{live_server.url}/accounts/login/")
        chrome_driver.find_element(By.NAME, "username").send_keys("selenium_qa")
        chrome_driver.find_element(By.NAME, "password").send_keys("WrongPass!")
        chrome_driver.find_element(By.CSS_SELECTOR, "button[type='submit']").click()

        assert "/accounts/login/" in chrome_driver.current_url

    @patch("chatbot.views.generate_document_briefing", side_effect=_mock_briefing)
    @patch("chatbot.views.answer_document_question", side_effect=_mock_answer)
    def test_selenium_pdf_upload_and_chat_flow(self, _mock_ans, _mock_br, live_server, chrome_driver, tmp_path: Path):
        pdf_path = tmp_path / "selenium_workshop.pdf"
        pdf_path.write_bytes(make_pdf_bytes(["Welcome.", "The workshop fee is Rs 750."]))

        # Login
        chrome_driver.get(f"{live_server.url}/accounts/login/")
        chrome_driver.find_element(By.NAME, "username").send_keys("selenium_qa")
        chrome_driver.find_element(By.NAME, "password").send_keys("Password123!")
        chrome_driver.find_element(By.CSS_SELECTOR, "button[type='submit']").click()

        # Upload PDF
        chrome_driver.get(f"{live_server.url}/chatbot/upload/")
        file_input = WebDriverWait(chrome_driver, 5).until(
            EC.presence_of_element_located((By.CSS_SELECTOR, "input[type='file']"))
        )
        file_input.send_keys(str(pdf_path))
        chrome_driver.find_element(By.CSS_SELECTOR, "form button[type='submit']").click()

        # Verify redirected to chat page
        WebDriverWait(chrome_driver, 10).until(EC.url_contains("/chatbot/document/"))
        assert "selenium_workshop.pdf" in chrome_driver.page_source
