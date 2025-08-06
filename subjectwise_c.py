import os
import time
from pathlib import Path
import logging
import re
import json
import sys
from selenium import webdriver
from selenium.webdriver.common.by import By
from selenium.webdriver.chrome.options import Options
from selenium.webdriver.chrome.service import Service
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC
from selenium.common.exceptions import TimeoutException
from webdriver_manager.chrome import ChromeDriverManager
from scrapping_links_data.Chemistry import urls  # Adjust your import path for URLs

# Ensure Unicode output
sys.stdout.reconfigure(encoding="utf-8")
sys.stderr.reconfigure(encoding="utf-8")

# Logging setup
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
    handlers=[
        logging.FileHandler("scraper.log", encoding="utf-8"),
        logging.StreamHandler(),
    ],
)
logger = logging.getLogger("exam_scraper")


# ------------------ RETRY DECORATOR ------------------
def retry_on_exception(max_retries=3, delay=2, exceptions=(Exception,)):
    def decorator(func):
        def wrapper(*args, **kwargs):
            for attempt in range(1, max_retries + 1):
                try:
                    return func(*args, **kwargs)
                except exceptions as e:
                    logger.warning(
                        f"{func.__name__} failed (attempt {attempt}/{max_retries}): {e}"
                    )
                    time.sleep(delay)
            logger.error(f"{func.__name__} failed after {max_retries} attempts.")
            # → Only suppress return value for extractors
            if func.__name__.startswith("extract"):
                return None
            else:
                raise  # Important: raise final error for others

        return wrapper

    return decorator


# ------------------ SCRAPER CLASS ------------------
class ExamScraper:
    def __init__(self, url, folder_name=None):
        self.url = url
        self.answers_data = []
        self.folder_name = folder_name or "Untitled"

        # ✅ Use custom user-data directory (AVOID default system path directly)
        profile_path = os.path.abspath(
            "chrome-automation-profile"
        )  # Safer custom profile
        os.makedirs(profile_path, exist_ok=True)  # Make sure it exists

        chrome_options = Options()

        # Required: Use custom data dir to avoid DevTools remote debugging error
        chrome_options.add_argument(f"--user-data-dir={profile_path}")
        chrome_options.add_argument(
            "--profile-directory=Profile 1"
        )  # Optional: only if needed

        # ⚙️ Stable automation options
        chrome_options.add_argument("--disable-gpu")
        chrome_options.add_argument("--no-sandbox")
        chrome_options.add_argument("--disable-dev-shm-usage")
        chrome_options.add_argument("--disable-notifications")
        chrome_options.add_argument("--window-size=1920,1080")
        chrome_options.add_argument("--start-maximized")

        # 💡 Headless mode (if you don’t need to see browser)
        # chrome_options.add_argument("--headless")  # Add this to run Chrome headlessly
        chrome_options.add_argument("--remote-debugging-port=9222")  # Debugging port

        # 🚫 Suppress unnecessary logs
        chrome_options.add_experimental_option("excludeSwitches", ["enable-logging"])
        chrome_options.add_experimental_option(
            "prefs",
            {
                "profile.default_content_setting_values.notifications": 2,
                "profile.default_content_setting_values.popups": 2,
                "profile.managed_default_content_settings.images": 1,
            },
        )

        # Start ChromeDriver with the configured options
        self.driver = webdriver.Chrome(
            service=Service(ChromeDriverManager().install()), options=chrome_options
        )
        self.wait = WebDriverWait(self.driver, 15)
        logger.info("WebDriver (Chrome) initialized")

    def close(self):
        if hasattr(self, "driver"):
            self.driver.quit()
            logger.info("WebDriver closed")

    @retry_on_exception(max_retries=3, delay=3)
    def extract_test_title(self):
        try:
            logger.info("Extracting test title...")
            self.driver.get(self.url)
            title_element = self.wait.until(
                EC.presence_of_element_located(
                    (By.CSS_SELECTOR, "div.h1.d-flex.align-items-center span")
                )
            )
            title_text = title_element.text.strip()
            cleaned_title = (
                re.sub(r'[\\/*?:"<>|]', "_", title_text).strip() or "Untitled"
            )  # Clean invalid chars
            logger.info(f"Test title found: {cleaned_title}")
            return cleaned_title
        except Exception as e:
            logger.error(f"Failed to extract test title: {e}")
            raise

    @retry_on_exception(max_retries=3, delay=3)
    def extract_question_ids(self):
        try:
            user_area = self.wait.until(
                EC.presence_of_element_located((By.CSS_SELECTOR, "div.user-area"))
            )
            buttons = user_area.find_elements(By.CSS_SELECTOR, "span.ansMarkItem")
            return [
                btn.get_attribute("id") for btn in buttons if btn.get_attribute("id")
            ]
        except Exception as e:
            logger.error(f"Failed to extract question IDs: {e}")
            raise

    @retry_on_exception(max_retries=3, delay=2)
    def take_screenshot_of_question_and_answer(self, button_id):
        try:
            logger.info(f"Clicking {button_id}")

            # Step 1: Click the question button
            button = self.wait.until(EC.element_to_be_clickable((By.ID, button_id)))
            self.driver.execute_script(
                "arguments[0].scrollIntoView({block: 'center'});", button
            )
            time.sleep(0.3)
            self.driver.execute_script("arguments[0].click();", button)
            time.sleep(1.5)

            # Step 2: Locate question block
            qid = button_id.split("navigator1-")[-1]
            qblock_id = f"question-{qid}"
            question_li = self.wait.until(
                EC.visibility_of_element_located((By.ID, qblock_id))
            )

            # Step 3: Extract the question number (either from the content or fallback to qid)
            try:
                number = (
                    question_li.find_element(By.CSS_SELECTOR, ".ques-no h6 strong")
                    .text.strip()
                    .split("/")[0]
                )
            except:
                logger.warning(
                    f"❌ Could not extract question number for {qid}. Using fallback ID as number."
                )
                number = qid  # Fallback to qid if no valid number found

            # Step 4: Remove the answer block and solution elements from the DOM before taking the screenshot of the question
            self.driver.execute_script(
                """
                const questionNo = document.querySelector('.ques-no');
                if (questionNo) {
                    questionNo.remove();  // This removes the question number element from the DOM
                }

                const optionBadges = document.querySelectorAll('.badge-area');
                optionBadges.forEach(badge => {
                    badge.remove();  // Remove the badges
                });

                const solutionOverlay = document.querySelector('.solution-login-overlay');
                if (solutionOverlay) {
                    solutionOverlay.style.display = 'none';  // Hide solution overlay if exists
                }

                const solutionBlock = document.querySelector('.qn-solution');
                if (solutionBlock) {
                    solutionBlock.style.display = 'none';  // Hide solution block if exists
                }

                // Set the background color of all options to white
                const options = document.querySelectorAll('.form-check-label');
                options.forEach(option => {
                    option.style.backgroundColor = 'white';  // Make option background white
                });
                """
            )

            # Step 5: Create separate folder for questions and answers (inside the title folder)
            questions_folder = Path(self.screenshot_dir) / "questions"
            os.makedirs(questions_folder, exist_ok=True)

            answers_folder = Path(self.screenshot_dir) / "answers"
            os.makedirs(answers_folder, exist_ok=True)

            # Step 6: Screenshot of the question block
            filename = f"Q_{number}.png"
            path = questions_folder / filename
            question_li.screenshot(str(path))

            # ✅ Validate screenshot success
            if (
                not path.exists() or path.stat().st_size < 1024
            ):  # Less than 1KB may be empty
                logger.warning(
                    f"⚠️ Screenshot file {filename} missing or too small. Skipping this question."
                )
                return None

            logger.info(f"✅ Question screenshot saved: {path}")

            # Step 7: Re-enable the solution block and solution overlay after the question screenshot is taken
            self.driver.execute_script(
                """
                const solutionOverlay = document.querySelector('.solution-login-overlay');
                if (solutionOverlay) {
                    solutionOverlay.style.display = 'block';  // Re-enable solution overlay
                }

                const solutionBlock = document.querySelector('.qn-solution');
                if (solutionBlock) {
                    solutionBlock.style.display = 'block';  // Re-enable solution block
                }
                """
            )

            # Step 8: Take screenshot of the answer block
            solution_block = question_li.find_elements(
                By.CSS_SELECTOR, "div.qn-solution"
            )
            if solution_block:
                solution_block = solution_block[0]  # Found solution block

                # Beautify and capture the solution block
                self.driver.execute_script(
                    """ 
                    const qblock = document.getElementById(arguments[0]);
                    if (qblock) {
                        const sol = qblock.querySelector('.qn-solution');
                        if (sol) {
                            sol.style.backgroundColor = 'white';
                            sol.style.color = 'black';
                            sol.className = '';
                            sol.style.overflow = 'visible';
                            sol.style.maxHeight = 'none';
                            sol.style.padding = '20px';
                            sol.querySelectorAll('*').forEach(el => {
                                el.style.color = 'black';
                                el.style.background = 'white';
                            });
                        }
                    }
                """,
                    qblock_id,
                )

                # Take screenshot of the solution block
                filename = f"ANS_{number}.png"
                path = answers_folder / filename
                solution_block.screenshot(str(path))

                # ✅ Validate screenshot success
                if (
                    not path.exists() or path.stat().st_size < 1024
                ):  # Less than 1KB may be empty
                    logger.warning(
                        f"⚠️ Screenshot file {filename} missing or too small. Skipping this question."
                    )
                    return None

                logger.info(f"✅ Full solution screenshot saved: {path}")
            else:
                logger.warning(
                    f"⚠️ No .qn-solution block found for question {qid}. Saving metadata with missing solution."
                )

            # Step 9: Extract correct option
            correct_option = None
            for label in question_li.find_elements(
                By.CSS_SELECTOR, "label.form-check-label"
            ):
                if "thisIsCorrect" in label.get_attribute("class"):
                    try:
                        correct_option = label.find_element(
                            By.CLASS_NAME, "optionIndex"
                        ).text.strip()
                        break
                    except:
                        pass

            # Step 10: Prepare the metadata entry
            metadata_entry = {
                "question_number": number,  # Use extracted question number here
                "image_filename": (
                    filename if solution_block else f"ANS_{number}.png"
                ),  # Save filename format for both cases
                "type": "mcq",
                "correct_option": correct_option
                or "UNKNOWN",  # Always save the correct option (or UNKNOWN)
            }

            return metadata_entry

        except Exception as e:
            logger.error(
                f"❌ Failed solution screenshot for {button_id}: {e}", exc_info=True
            )
            raise

    @retry_on_exception(max_retries=3, delay=2)
    def save_answer_metadata(self, data_entry):
        if not data_entry:
            return
        try:
            if os.path.exists(self.json_path):
                with open(self.json_path, "r", encoding="utf-8") as f:
                    try:
                        existing_data = json.load(f)
                    except:
                        existing_data = []
            else:
                existing_data = []

            existing_data.append(data_entry)

            with open(self.json_path, "w", encoding="utf-8") as f:
                json.dump(existing_data, f, indent=2, ensure_ascii=False)

            logger.info(
                f"📝 Saved answer metadata for question {data_entry['question_number']} in JSON."
            )
        except Exception as e:
            logger.error(f"❌ Failed to save metadata to JSON: {e}", exc_info=True)

    def run_scraper(self):
        title = self.extract_test_title()
        if title:
            self.folder_name = title
        else:
            logger.warning("Using fallback folder name.")

        # ✅ Screenshot folder: create full folder
        self.screenshot_dir = os.path.join(
            os.getcwd(), "ModelPapers_chemistry", self.folder_name
        )
        os.makedirs(self.screenshot_dir, exist_ok=True)

        # ✅ JSON path (file only, not a folder)
        self.json_path = os.path.join(
            os.getcwd(), "ModelPapers_chemistry_Json", f"{self.folder_name}.json"
        )
        os.makedirs(os.path.dirname(self.json_path), exist_ok=True)

        # 🔁 Process all questions
        ids = self.extract_question_ids()
        for qid in ids:
            data = self.take_screenshot_of_question_and_answer(qid)
            self.save_answer_metadata(data)

        self.close()


def main():
    for url in urls:
        try:
            # Step 1: Extract test title (used for folder/file names)
            temp_scraper = ExamScraper(url)
            title = temp_scraper.extract_test_title()
            temp_scraper.close()

            # Step 2: Build expected paths
            screenshots_folder = os.path.join(
                os.getcwd(), "ModelPapers_Solutions_Chemistry", title
            )
            json_file_path = os.path.join(
                os.getcwd(), "ModelPapers__chemistry_JSON", f"{title}.json"
            )

            # Step 3: If both exist, skip scraping
            if os.path.exists(screenshots_folder) and os.path.exists(json_file_path):
                logger.info(f"🟡 Skipping already scraped test: '{title}'")
                continue

            # Step 4: Start scraping
            for attempt in range(3):
                try:
                    logger.info(f"📥 Starting to scrape exam: {title}")
                    scraper = ExamScraper(url, folder_name=title)
                    scraper.run_scraper()
                    logger.info(f"✅ Scraping completed: {title}")
                    time.sleep(3)
                    break
                except Exception as e:
                    logger.error(
                        f"❌ Attempt {attempt+1}/3 failed for {url}: {e}", exc_info=True
                    )
                    time.sleep(5)
            else:
                logger.error(f"❌ All retry attempts failed for {url}")

        except Exception as e:
            logger.error(
                f"❌ Could not prepare scraping for URL: {url} — {e}", exc_info=True
            )

    logger.info("✅ Scraping session finished.")


if __name__ == "__main__":
    main()
