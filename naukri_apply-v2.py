import os
import time
from dotenv import load_dotenv
from playwright.sync_api import sync_playwright, TimeoutError as PlaywrightTimeoutError

# Define mapping of recruiter question keywords to your answers
ANSWERS = {
    "databricks": "5",
    "pyspark": "5",
    "python & sql": "17",
    "glue": "5",
    "lambda": "5",
    "redshift": "5",
    "aws": "5",
    "data build tool": "3",
    "dbt": "3",
    "currently residing": "Noida",
    "currently located": "Noida",
    "notice period": "Immediate",
    "current ctc": "33",
    "expected ctc": "36",
    "total experience": "17",
    "relevant experience": "7",
    "current location": "Noida",
    "preferred location": "Noida",
    "relocate": "Yes",
    "willing to travel": "Yes",
    "night shift": "Yes",
    "bachelor": "Yes",
    "graduation": "Yes",
}


def get_best_answer(question_text: str, default: str = "Yes") -> str:
    q = question_text.lower()
    for keyword, ans in ANSWERS.items():
        if keyword in q:
            return ans
    return default


def handle_naukri_chatbot(job_page) -> bool:
    """Interact with the Naukri chatbot drawer on job_page and log every Q&A."""
    chatbot_drawer = job_page.locator(
        ".chatbot_Drawer, [class*='chatbot_Drawer'], [class*='drawer-wrapper']"
    ).first

    try:
        chatbot_drawer.wait_for(state="visible", timeout=5000)
        print("  [Chatbot] Drawer detected.", flush=True)
    except PlaywrightTimeoutError:
        return False

    bot_messages = chatbot_drawer.locator(
        ".botMsg, [class*='botMsg'], [class*='bot-message'], .msg-left"
    )
    previous_msg_count = 0
    max_turns = 20

    for turn in range(1, max_turns + 1):
        # Poll up to 8 seconds for a new bot question to appear
        latest_question = ""
        deadline = time.time() + 8
        while time.time() < deadline:
            if not chatbot_drawer.is_visible():
                print("  [Chatbot] Drawer closed.", flush=True)
                return True
            msg_count = bot_messages.count()
            if msg_count > previous_msg_count:
                text = bot_messages.nth(msg_count - 1).inner_text().strip()
                print(text)
                if text:
                    previous_msg_count = msg_count
                    print(previous_msg_count)
                    latest_question = text
                    break
            time.sleep(0.3)

        if not latest_question:
            print("  [Chatbot] No new question appeared; exiting drawer loop.", flush=True)
            break

        answer = get_best_answer(latest_question)
        chosen_output = answer

        time.sleep(0.4)

        # 1. Check for radio buttons
        radios = chatbot_drawer.locator("input[type='radio']")
        radio_count = radios.count()
        if radio_count > 0:
            matched = False
            for r in range(radio_count):
                radio = radios.nth(r)
                radio_id = radio.get_attribute("id")
                label_text = ""
                if radio_id:
                    lbl = chatbot_drawer.locator(f"label[for='{radio_id}']")
                    if lbl.count() > 0:
                        label_text = lbl.first.inner_text().strip()
                        print("lable text: ", label_text)
                if not label_text:
                    label_text = radio.locator("..").inner_text().strip()
                print("answert: ", answer.lower())
                ################################################################
                if answer.lower() in label_text.lower() or label_text.lower().strip() == 'yes':
                    print(f"chosen_output: {chosen_output}")

                    radio_id = radio.get_attribute("id")
                    try:
                        # 1. Click the visible label tied to this radio
                        if radio_id:
                            chatbot_drawer.locator(f"label[for='{radio_id}']").first.scroll_into_view_if_needed.click(timeout=3000)
                        else:
                            raise Exception("no id")
                    except Exception:
                        try:
                            # 2. Click the parent wrapper (label/span/div around the input)
                            radio.locator("xpath=..").click(timeout=3000)
                        except Exception:
                            # 3. Bypass click-point calculation entirely
                            radio.evaluate("""e => {
                                e.checked = true;
                                e.dispatchEvent(new Event('input',  {bubbles: true}));
                                e.dispatchEvent(new Event('change', {bubbles: true}));
                                e.click();
                            }""")

                    matched = True
                ###################################################################
            if not matched:
                first_label = radios.first.locator("..").inner_text().strip()
                radios.first.check(force=True)
                chosen_output = f"{first_label or 'Option 1'} (default radio)"

        else:
            # 2. Check for text/number input or contenteditable box
            text_input = chatbot_drawer.locator(
                "input[type='text'], input[type='number'], textarea, [contenteditable='true']"
            ).last
            if text_input.count() > 0 and text_input.is_visible():
                text_input.fill("")
                text_input.fill(answer)
                chosen_output = answer

        # Log the exact question and answer used
        print(f"  [Q{turn}] Question: {latest_question}", flush=True)
        print(f"  [Q{turn}] Answer  : {chosen_output}", flush=True)

        # 3. Click Save / Send or press Enter
        save_btn = chatbot_drawer.locator(
            "button:has-text('Save'), button:has-text('Send'), .sendMsg, [class*='sendMsg']"
        ).last
        if save_btn.count() > 0 and save_btn.is_visible():
            save_btn.click()
        else:
            job_page.keyboard.press("Enter")

    return True



def wait_for_first_visible(page, selectors, description, timeout_ms=20000):
    """Return the first visible, enabled locator from a list of selector fallbacks."""
    deadline = time.monotonic() + timeout_ms / 1000

    while time.monotonic() < deadline:
        for selector in selectors:
            candidate = page.locator(selector).first
            try:
                if candidate.count() > 0 and candidate.is_visible() and candidate.is_enabled():
                    print(f"Found {description} using selector: {selector}", flush=True)
                    return candidate
            except Exception:
                # The page may still be rendering or navigating; retry until timeout.
                pass
        page.wait_for_timeout(300)

    # Capture diagnostics without exposing login credentials.
    try:
        page.screenshot(path="naukri_login_debug.png", full_page=True)
        screenshot_note = " Screenshot saved as naukri_login_debug.png."
    except Exception:
        screenshot_note = ""

    try:
        body_text = page.locator("body").inner_text(timeout=3000).strip().replace("\n", " ")[:700]
    except Exception:
        body_text = "<could not read page text>"

    raise RuntimeError(
        f"Could not find a visible {description} within {timeout_ms} ms. "
        f"Current URL: {page.url}; page title: {page.title()}; "
        f"visible page text: {body_text!r}.{screenshot_note} "
        "The page may have redirected to a different login layout, displayed a verification page, "
        "or failed to load the login form."
    )


def automate_naukri():
    load_dotenv("config.env")
    Username = os.getenv("Username_")
    password = os.getenv("NAUKRI_PASSWORD")
    search_keyword = os.getenv("NAUKRI_JOB_KEYWORD")
    search_location = os.getenv("NAUKRI_JOB_LOCATION")
    max_applications = int(os.getenv("NAUKRI_MAX_APPS", "10"))
    freshness = os.getenv("NAUKRI_FRESHNESS", "").strip()
    if not Username or not password:
        raise ValueError("Please set Username_ and NAUKRI_PASSWORD environment variables.")

    with sync_playwright() as p:
        # Render runs without a desktop display, so launch Chromium headlessly
        browser = p.chromium.launch(
            headless=True,
            args=["--no-sandbox", "--disable-dev-shm-usage"]
        )
        context = browser.new_context(viewport={"width": 1280, "height": 800})
        page = context.new_page()

        try:
            # 1. Navigate to Naukri and log in
            print("Opening Naukri.com...", flush=True)
            response = page.goto(
                "https://www.naukri.com/nlogin/login",
                wait_until="domcontentloaded",
                timeout=60000
            )
            print(
                f"Login page response: {response.status if response else 'no response'}; "
                f"URL: {page.url}; title: {page.title()}",
                flush=True
            )

            # Naukri can serve more than one login form layout. Try the known
            # current/legacy field identifiers rather than relying on one placeholder.
            username_field = wait_for_first_visible(
                page,
                [
                    "input#usernameField",
                    "input#emailTxt",
                    "input[name='USERNAME']",
                    "input[autocomplete='username']",
                    "input[placeholder*='Email']",
                    "input[placeholder*='email']",
                    "input[type='email']",
                    "input[name='email']",
                    "input[name='username']",
                ],
                "Naukri username/email field"
            )
            username_field.fill(Username)

            password_field = wait_for_first_visible(
                page,
                [
                    "input#passwordField",
                    "input#pwd1",
                    "input[name='PASSWORD']",
                    "input[type='password']",
                ],
                "Naukri password field"
            )
            password_field.fill(password)

            login_button = wait_for_first_visible(
                page,
                [
                    "button[type='submit']",
                    "input[type='submit']",
                    "button:has-text('Login')",
                    "button:has-text('Sign in')",
                ],
                "Naukri login button"
            )
            login_button.click()
            # Wait for login redirect to complete
            page.wait_for_url("**/mnjuser/homepage**", timeout=60000)
            print("Logged in successfully.", flush=True)

            # 2. Search for jobs
            print(f"Searching for '{search_keyword}' in '{search_location}'...", flush=True)
            search_bar = page.locator("div.nI-gNb-sb__main, button.nI-gNb-sb__icon-wrapper").first
            search_bar.click()

            page.fill("input[placeholder*='Enter keyword'], input[placeholder*='skills']", search_keyword)
            page.fill("input[placeholder*='Enter location'], input[placeholder*='location']", search_location)
            page.click("button.nI-gNb-sb__icon-wrapper, button:has-text('Search')")

            # Wait for job cards to load
            page.wait_for_selector("div.srp-jobtuple-wrapper", timeout=20000)
            time.sleep(2)
            try:
                page.locator("text=Last 7 days").first.click()
                time.sleep(1)
            except Exception as e:
                print(f"Freshness filter not found: {e}")
            # 3. Loop through all result pages and apply
            applied_count = 0
            page_num = 1
            seen_job_urls = set()

            while applied_count < max_applications:
                page.wait_for_selector("div.srp-jobtuple-wrapper", timeout=20000)
                time.sleep(2)

                job_cards = page.locator("div.srp-jobtuple-wrapper")
                total_cards = job_cards.count()
                print(f"\n--- Page {page_num}: Found {total_cards} jobs ---", flush=True)

                if total_cards == 0:
                    print("No job cards found. Stopping.", flush=True)
                    break

                # Capture first job link on this page to verify navigation later
                first_card_url = job_cards.first.locator("a.title").first.get_attribute("href") or ""

                for i in range(total_cards):
                    if applied_count >= max_applications:
                        print(f"Reached max applications limit ({max_applications}).", flush=True)
                        break

                    card = job_cards.nth(i)
                    title_link = card.locator("a.title").first
                    job_title = title_link.inner_text().strip()
                    job_url = title_link.get_attribute("href") or ""

                    if job_url and job_url in seen_job_urls:
                        print(f"[Page {page_num} | {i + 1}/{total_cards}] Duplicate job skipped: {job_title}", flush=True)
                        continue
                    if job_url:
                        seen_job_urls.add(job_url)

                    print(f"[Page {page_num} | {i + 1}/{total_cards}] Opening: {job_title}", flush=True)

                    # Job links on Naukri open in a new tab
                    with context.expect_page() as new_page_info:
                        title_link.click()
                    job_page = new_page_info.value
                    job_page.wait_for_load_state("domcontentloaded")
                    time.sleep(1.5)

                    try:
                        # Check if already applied
                        if job_page.locator("button:has-text('Applied')").is_visible():
                            print(f"  -> Already applied to {job_title}. Skipping.", flush=True)
                        else:
                            # Look for standard 'Apply' button (skip 'Apply on company site' external redirects)
                            apply_btn = job_page.locator("button#apply-button, button.apply-button").first
                            if apply_btn.is_visible() and "company site" not in apply_btn.inner_text().lower():
                                apply_btn.click()
                                time.sleep(2)

                                # Handle optional chatbot/questionnaire drawer if it appears
                                if job_page.locator("div.chatbot_Drawer, [class*='chatbot_Drawer'], div.apply-message").first.is_visible():
                                    handle_naukri_chatbot(job_page)
                                    print("  -> Application submitted after questionnaire.", flush=True)
                                else:
                                    print(f"  -> Applied to {job_title}!", flush=True)
                                applied_count += 1
                            else:
                                print(f"  -> External site apply or button unavailable for {job_title}. Skipping.", flush=True)
                    except PlaywrightTimeoutError:
                        print(f"  -> Timed out while trying to apply to {job_title}.", flush=True)
                    finally:
                        job_page.close()
                        time.sleep(1)

                if applied_count >= max_applications:
                    break

                # 4. Move to the next page
                next_btn = page.locator(
                    "a:has-text('Next'), button:has-text('Next')"
                ).last

                if next_btn.count() == 0 or not next_btn.is_visible():
                    print("No 'Next' button found. Reached the last page.", flush=True)
                    break

                btn_class = (next_btn.get_attribute("class") or "").lower()
                is_disabled = (
                    next_btn.get_attribute("disabled") is not None
                    or "disabled" in btn_class
                    or not next_btn.is_enabled()
                )
                if is_disabled:
                    print("'Next' button is disabled. Reached the last page.", flush=True)
                    break

                print(f"Moving to page {page_num + 1}...", flush=True)
                next_btn.scroll_into_view_if_needed()
                next_btn.click()

                # Wait until the page actually updates to new jobs
                try:
                    page.wait_for_function(
                        """prevUrl => {
                            const first = document.querySelector('div.srp-jobtuple-wrapper a.title');
                            return first && first.getAttribute('href') !== prevUrl;
                        }""",
                        arg=first_card_url,
                        timeout=15000,
                    )
                except PlaywrightTimeoutError:
                    print("Page content did not change after clicking Next. Stopping.", flush=True)
                    break

                page_num += 1

            print(f"Finished! Total jobs applied in this run: {applied_count}", flush=True)

        except Exception as e:
            print(f"Automation stopped due to an error: {e}", flush=True)
        finally:
            browser.close()


if __name__ == "__main__":
    automate_naukri()
