import subprocess
import sys
from playwright.sync_api import sync_playwright
import streamlit as st


@st.cache_resource
def ensure_playwright_browser():
  subprocess.run(
      [sys.executable, "-m", "playwright", "install", "chromium"],
      check=True,
  )

@st.cache_data(ttl=300)
def fetch_clubspot_csv() -> str:
  """Log into Clubspot silently, download the CSV, and return raw CSV text."""
  ensure_playwright_browser()
  creds = st.secrets["clubspot"]

  with sync_playwright() as p:
    browser = p.chromium.launch(
        headless=True,
        args=["--no-sandbox", "--disable-dev-shm-usage"],
    )
    context = browser.new_context(accept_downloads=True)
    page = context.new_page()

    try:
      page.goto(creds["login_url"])

      # Click, fill, and tab out of Email so React registers the value
      email_box = page.get_by_label("Email Address")
      email_box.click()
      email_box.fill(creds["username"])
      email_box.press("Tab")

      # Click, type, and tab out of Password so React registers the value
      pw_box = page.locator('input[type="password"]')
      pw_box.click()
      pw_box.press_sequentially(creds["password"], delay=30)
      pw_box.press("Tab")

      page.get_by_role("button", name="Login").click()
      page.wait_for_url("**/portal/**")

      page.goto(creds["export_url"])
      with page.expect_download() as download_info:
        page.get_by_text("Export Draw Entries").click()

      download = download_info.value
      with open(download.path(), "r", encoding="utf-8-sig") as f:
        return f.read()

    except Exception as e:
      try:
        if not page.is_closed():
          page.screenshot(path="timeout_debug.png")
      except Exception:
        pass
      raise e

    finally:
      browser.close()
