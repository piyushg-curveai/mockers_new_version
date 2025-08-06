import os
import json
import logging
from urllib.parse import urljoin
from selenium import webdriver
from selenium.webdriver.common.by import By
from selenium.webdriver.chrome.options import Options
from selenium.webdriver.chrome.service import Service
from webdriver_manager.chrome import ChromeDriverManager
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC

# Logger setup
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(levelname)s - %(message)s",
    handlers=[
        logging.FileHandler("mockers_scraper.log", encoding="utf-8"),
        logging.StreamHandler(),
    ],
)
logger = logging.getLogger("MockersScraper")


class MockersScraper:
    def __init__(self, output_file="mockers_solution_links.json"):
        self.root_url = "https://www.mockers.in"
        self.output_file = output_file
        self.driver = None
        self.processed_links = set()  # Set to keep track of processed links

    def setup_driver(self):
        try:
            options = Options()
            options.add_argument("--disable-gpu")
            options.add_argument("--no-sandbox")
            options.add_argument("--window-size=1920,1080")
            options.add_argument("--disable-dev-shm-usage")
            options.add_argument("--incognito")
            options.add_argument("--disable-notifications")
            prefs = {
                "profile.default_content_setting_values.notifications": 2,
                "profile.default_content_setting_values.popups": 2,
            }
            options.add_experimental_option("prefs", prefs)

            self.driver = webdriver.Chrome(
                service=Service(ChromeDriverManager().install()), options=options
            )
            logger.info("✅ WebDriver initialized")
        except Exception as e:
            logger.error(f"❌ Failed to initialize WebDriver: {e}")
            raise

    def extract_solution_links(self, subject_url, subject_name):
        all_solution_links = []

        try:
            self.driver.get(subject_url)
            WebDriverWait(self.driver, 15).until(
                EC.presence_of_element_located((By.CSS_SELECTOR, "ul.mcq-qp-listing"))
            )  # Wait for the page to load the list

            while True:
                # Extract all solution links from the anchor tags containing "Solutions"
                solution_elements = self.driver.find_elements(
                    By.XPATH, "//a[contains(text(), 'Solutions')]"
                )
                for solution in solution_elements:
                    # Extract the href attribute of the "Solutions" link
                    solution_link = solution.get_attribute("href")
                    if solution_link:
                        full_link = urljoin(self.root_url, solution_link)

                        # Check if the link has been processed before
                        if full_link not in self.processed_links:
                            all_solution_links.append(full_link)
                            self.processed_links.add(
                                full_link
                            )  # Mark the link as processed

                            # Save the unique link immediately to the JSON file
                            self.save_to_json(subject_name, full_link)

                # Find the "Next" page link
                next_page = self.driver.find_elements(
                    By.XPATH, "//a[contains(text(), 'Next')]"
                )

                if next_page:
                    next_page_url = next_page[0].get_attribute("href")
                    logger.info(f"📑 Moving to the next page: {next_page_url}")
                    self.driver.get(next_page_url)
                    WebDriverWait(self.driver, 15).until(
                        EC.presence_of_element_located(
                            (By.CSS_SELECTOR, "ul.mcq-qp-listing")
                        )
                    )  # Wait for the next page to load
                else:
                    logger.info(f"🔚 No more pages for {subject_name}")
                    break

            logger.info(
                f"🔗 Found {len(all_solution_links)} solution links in: {subject_url}"
            )
        except Exception as e:
            logger.error(f"❌ Error extracting solution links from {subject_url}: {e}")

    def save_to_json(self, subject_name, solution_link):
        try:
            # If the file exists, load the existing data
            if os.path.exists(self.output_file):
                with open(self.output_file, "r", encoding="utf-8") as f:
                    json_data = json.load(f)
            else:
                json_data = {}

            # Create the subject key if it doesn't exist
            if subject_name not in json_data:
                json_data[subject_name] = []

            # Append the solution link to the subject's list
            json_data[subject_name].append(solution_link)

            # Write the updated data to the file incrementally
            with open(self.output_file, "w", encoding="utf-8") as f:
                json.dump(json_data, f, indent=4, ensure_ascii=False)
            logger.info(f"💾 Saved solution link: {solution_link} under {subject_name}")

        except Exception as e:
            logger.error(f"❌ Error writing to JSON file: {e}")

    def run_all(self, subject_urls):
        self.setup_driver()
        for subject_url, subject_name in subject_urls:
            logger.info(f"\n📂 Processing URL: {subject_url}")
            self.extract_solution_links(subject_url, subject_name)

    def close(self):
        if self.driver:
            self.driver.quit()
            logger.info("🛑 Browser closed.")


if __name__ == "__main__":
    subject_urls = [
        ("https://www.mockers.in/online/jee-main-practice-set-for-physics", "Physics"),
        (
            "https://www.mockers.in/online/jee-main-practice-set-for-chemistry",
            "Chemistry",
        ),
        (
            "https://www.mockers.in/online/jee-main-practice-set-for-mathematics",
            "Mathematics",
        ),
    ]

    scraper = MockersScraper()

    try:
        scraper.run_all(subject_urls)
    finally:
        scraper.close()
