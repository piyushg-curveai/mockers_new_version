import time
from selenium import webdriver
from selenium.webdriver.chrome.options import Options
from selenium.webdriver.chrome.service import Service
from webdriver_manager.chrome import ChromeDriverManager

# Setup the WebDriver
def setup_driver():
    options = Options()
    options.add_argument("--disable-gpu")
    options.add_argument("--no-sandbox")
    options.add_argument("--window-size=1920,1080")
    options.add_argument("--incognito")
    options.add_argument("--disable-notifications")

    driver = webdriver.Chrome(service=Service(ChromeDriverManager().install()), options=options)
    return driver

def main():
    url = "https://www.mockers.in/online/jee-main-practice-set-for-physics"  # The URL to open

    # Setup and open the browser
    driver = setup_driver()
    driver.get(url)
    print(f"Website {url} is now open. You can manually close the browser to stop the script.")

    # Keep the script running while the browser is open
    try:
        while True:
            time.sleep(1)  # Keeps the script running until you manually close the browser
    except KeyboardInterrupt:
        print("Exiting the browser session.")
        driver.quit()

if __name__ == "__main__":
    main()
