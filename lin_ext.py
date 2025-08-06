import os
import json
import logging
from selenium import webdriver
from selenium.webdriver.common.by import By
from selenium.webdriver.chrome.options import Options
from selenium.webdriver.chrome.service import Service
from webdriver_manager.chrome import ChromeDriverManager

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

    def extract_solution_links(self, subject_url):
        try:
            self.driver.get(subject_url)
            self.driver.implicitly_wait(10)  # Wait for the page to load completely

            # Extract all solution links from each li element inside the ul with class "mcq-qp-listing"
            li_elements = self.driver.find_elements(
                By.CSS_SELECTOR, "ul.mcq-qp-listing li .testSolutionBtn"
            )
            solution_links = []
            for li in li_elements:
                # Extract the href attribute of the "Solutions" button
                solution_link = li.get_attribute("href")
                if solution_link:
                    full_link = urljoin(self.root_url, solution_link)
                    solution_links.append(full_link)

                    # Save each link immediately to the JSON file
                    self.save_to_json(full_link)

            logger.info(
                f"🔗 Found {len(solution_links)} solution links in: {subject_url}"
            )

        except Exception as e:
            logger.error(f"❌ Error extracting solution links from {subject_url}: {e}")

    def save_to_json(self, solution_link):
        try:
            # If the file exists, load the existing data
            if os.path.exists(self.output_file):
                with open(self.output_file, "r", encoding="utf-8") as f:
                    json_data = json.load(f)
            else:
                json_data = {}

            # Append the solution link to the list
            json_data["solutions"] = json_data.get("solutions", [])
            json_data["solutions"].append(solution_link)

            # Write the updated data to the file incrementally
            with open(self.output_file, "w", encoding="utf-8") as f:
                json.dump(json_data, f, indent=4, ensure_ascii=False)
            logger.info(f"💾 Saved solution link: {solution_link}")

        except Exception as e:
            logger.error(f"❌ Error writing to JSON file: {e}")

    def run_all(self, subject_urls):
        self.setup_driver()
        for subject_url in subject_urls:
            logger.info(f"\n📂 Processing URL: {subject_url}")
            self.extract_solution_links(subject_url)

    def close(self):
        if self.driver:
            self.driver.quit()
            logger.info("🛑 Browser closed.")


if __name__ == "__main__":
    subject_urls = [
        "https://www.mockers.in/online/jee-main-practice-set-for-physics",
        "https://www.mockers.in/online/jee-main-practice-set-for-chemistry",
        "https://www.mockers.in/online/jee-main-practice-set-for-mathematics",
    ]

    scraper = MockersScraper()

    try:
        scraper.run_all(subject_urls)
    finally:
        scraper.close()
