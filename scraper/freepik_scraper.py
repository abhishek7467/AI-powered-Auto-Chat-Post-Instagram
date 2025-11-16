"""
Freepik Web Scraper Module
Scrapes images from Freepik and downloads them
"""
import os
import re
import time
import traceback
import requests
import pandas as pd
from urllib.parse import urlparse, urlunparse
from pyvirtualdisplay import Display
from selenium import webdriver
from selenium.webdriver.chrome.service import Service
from selenium.webdriver.common.by import By
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC
from webdriver_manager.chrome import ChromeDriverManager


class FreepikScraper:
    """Class to handle Freepik image scraping"""
    
    def __init__(self, use_virtual_display=True, log_callback=None):
        """Initialize the scraper with Selenium driver"""
        self.driver = None
        self.display = None
        self.use_virtual_display = use_virtual_display
        self.log_callback = log_callback or print
        
    def log(self, message, level='info'):
        """Log message"""
        if self.log_callback:
            self.log_callback(message, level)
        
    def start_driver(self):
        """Start the Selenium driver with virtual display"""
        try:
            # Start virtual display for headless environment
            if self.use_virtual_display:
                self.display = Display(visible=0, size=(1920, 1080))
                self.display.start()
            
            # Setup Chrome options
            options = webdriver.ChromeOptions()
            options.add_argument("--no-sandbox")
            options.add_argument("--disable-dev-shm-usage")
            options.add_argument("--disable-gpu")
            options.add_argument("--window-size=1920,1080")
            options.add_argument(
                "--user-agent=Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
                "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"
            )
            # Remove automation flags
            options.add_experimental_option("excludeSwitches", ["enable-automation"])
            options.add_experimental_option('useAutomationExtension', False)
            
            # Initialize driver
            self.driver = webdriver.Chrome(
                service=Service(ChromeDriverManager().install()), 
                options=options
            )
            
            self.log("✅ Selenium driver started successfully")
            return True
            
        except Exception as e:
            self.log(f"❌ Failed to start driver: {e}", 'error')
            traceback.print_exc()
            return False
    
    def stop_driver(self):
        """Stop the Selenium driver and virtual display"""
        try:
            if self.driver:
                self.driver.quit()
                self.driver = None
            
                if self.display and self.use_virtual_display:
                    self.display.stop()
                    self.display = None
                
            self.log("✅ Driver stopped successfully")
            
        except Exception as e:
            self.log(f"❌ Error stopping driver: {e}", 'error')
    
    @staticmethod
    def clean_img_url(url):
        """Remove query parameters from image URL"""
        try:
            p = urlparse(url)
            return urlunparse((p.scheme, p.netloc, p.path, "", "", ""))
        except Exception:
            return url
    
    def try_click_cookies(self, timeout=5):
        """Try to accept cookies if popup appears"""
        xpaths = [
            "//button[contains(., 'Accept')]",
            "//button[contains(., 'I agree')]",
            "//button[contains(., 'Allow all')]",
        ]
        
        for xp in xpaths:
            try:
                WebDriverWait(self.driver, timeout).until(
                    EC.element_to_be_clickable((By.XPATH, xp))
                ).click()
                self.log("✅ Accepted cookies")
                return True
            except:
                pass
        return False
    
    def scroll_to_load(self, max_scrolls=15, pause=0.8):
        """Scroll page to load more images"""
        last_h = self.driver.execute_script("return document.body.scrollHeight")
        
        for i in range(max_scrolls):
            self.driver.execute_script("window.scrollTo(0, document.body.scrollHeight);")
            time.sleep(pause)
            new_h = self.driver.execute_script("return document.body.scrollHeight")
            
            # If no more growth, break early
            if new_h <= last_h:
                break
            last_h = new_h
            self.log(f"Scrolling... {i+1}/{max_scrolls}")
    
    def extract_cards(self):
        """Extract image data from page"""
        # Wait for thumbnails to exist
        WebDriverWait(self.driver, 20).until(
            EC.presence_of_all_elements_located((By.CSS_SELECTOR, "figure[data-cy='resource-thumbnail']"))
        )
        
        cards = self.driver.find_elements(By.CSS_SELECTOR, "figure[data-cy='resource-thumbnail']")
        rows = []
        
        for fig in cards:
            # Page URL
            try:
                a = fig.find_element(By.CSS_SELECTOR, "a[href]")
                page_url = a.get_attribute("href")
            except:
                page_url = None
            
            # Image node and URL (handle possible lazy attributes)
            img_url, alt = None, ""
            try:
                img = fig.find_element(By.CSS_SELECTOR, "img")
                alt = (img.get_attribute("alt") or "").strip()
                img_url = img.get_attribute("src") or img.get_attribute("data-src")
                
                # Last resort: try srcset first candidate
                if not img_url:
                    srcset = img.get_attribute("srcset")
                    if srcset:
                        img_url = srcset.split(",")[0].split()[0]
            except:
                pass
            
            # Premium detection: overlay badge or URL hint
            premium = False
            try:
                badges = fig.find_elements(By.CSS_SELECTOR, "span._1uvu8nb0")
                if any((b.text or "").strip().lower() == "premium" for b in badges):
                    premium = True
            except:
                pass
            
            if not premium and page_url and "/premium-" in page_url:
                premium = True
            if not premium and img_url and "/premium-" in img_url:
                premium = True
            
            if img_url:
                rows.append({
                    "image_url": img_url,
                    "image_url_base": self.clean_img_url(img_url),
                    "alt": alt,
                    "page_url": page_url,
                    "premium": premium
                })
        
        return rows
    
    def scrape_page(self, search_url, max_scrolls=15, pause=0.8):
        """Scrape a single page"""
        self.driver.get(search_url)
        time.sleep(3)
        
        self.try_click_cookies()
        self.scroll_to_load(max_scrolls, pause)
        rows = self.extract_cards()
        
        df = pd.DataFrame(rows).drop_duplicates(subset=["image_url"]).reset_index(drop=True)
        return df
    
    def scrape_freepik(self, query, pages=4, orientation="", premium=False, max_scrolls=15):
        """
        Scrape Freepik for images
        
        Args:
            query: Search query (e.g., "children's day")
            pages: Number of pages to scrape
            orientation: Image orientation (landscape, portrait, square, panoramic, or empty for all)
            premium: If True, only premium images; if False, all images
            max_scrolls: Maximum scroll attempts per page
            
        Returns:
            pandas DataFrame with image data
        """
        if not self.driver:
            self.log("❌ Driver not started. Call start_driver() first.", 'error')
            return None
        
        main_df_dict = {}
        search_query = "+".join(query.split(" "))
        
        self.log(f"🔍 Scraping Freepik for: {query}")
        self.log(f"📄 Pages: {pages}, Orientation: {orientation or 'all'}, Premium: {premium}")
        
        for page in range(pages):
            try:
                self.log(f"📄 Processing page {page + 1}/{pages}...")
                
                # Build URL
                if premium:
                    url = f"https://www.freepik.com/search?format=search&last_filter=page&last_value={page+1}&page={page+1}&premium=1&query={search_query}&orientation={orientation}"
                else:
                    url = f"https://www.freepik.com/search?format=search&last_filter=page&last_value={page+1}&page={page+1}&query={search_query}&orientation={orientation}"
                
                df = self.scrape_page(url, max_scrolls=max_scrolls, pause=0.9)
                main_df_dict[page] = df
                
                self.log(f"✅ Page {page + 1}: Found {len(df)} images")
                
            except Exception as e:
                self.log(f"❌ Error on page {page + 1}: {e}", 'error')
                traceback.print_exc()
        
        # Combine all pages
        if main_df_dict:
            dfs = [v for k, v in main_df_dict.items()]
            all_df = pd.concat(dfs, ignore_index=True)
            self.log(f"✅ Total images scraped: {len(all_df)}")
            return all_df
        
        return None
    
    @staticmethod
    def get_image_extension(url):
        """Extract image extension from URL"""
        match = re.search(r'\.(jpg|jpeg|png|webp|gif|bmp)(?=\?|$)', url, re.IGNORECASE)
        if match:
            return match.group(1)
        return "jpg"  # default
    
    def download_images(self, df, query, save_dir=None):
        """
        Download images from DataFrame
        
        Args:
            df: DataFrame with image URLs
            query: Search query (used for folder name and image text)
            save_dir: Directory to save images (defaults to img_{query})
            
        Returns:
            DataFrame with saved image paths and captions
        """
        if save_dir is None:
            save_dir = f"img_{query}"
        
        # Create save directory
        os.makedirs(save_dir, exist_ok=True)
        
        save_df = pd.DataFrame(columns=["img_path", "img_text"])
        
        self.log(f"📥 Downloading {len(df)} images to {save_dir}...")
        
        for idx, row in df.iterrows():
            url = row['image_url']
            text = row['alt']
            
            try:
                response = requests.get(url, timeout=10)
                if response.status_code == 200:
                    ext = self.get_image_extension(url)
                    filename = f"image_{idx}.{ext}"
                    filepath = os.path.join(save_dir, filename)
                    abs_file_path = os.path.abspath(filepath)
                    
                    with open(filepath, "wb") as f:
                        f.write(response.content)
                    
                    # Create caption
                    caption = f"{query} category - {text}"
                    
                    new_row = {
                        "img_path": abs_file_path,
                        "img_text": caption,
                    }
                    save_df = pd.concat([save_df, pd.DataFrame([new_row])], ignore_index=True)
                    
                    if (idx + 1) % 10 == 0:
                        self.log(f"📥 Downloaded {idx + 1}/{len(df)} images")
                
                else:
                    self.log(f"❌ Failed {url} (status {response.status_code})", 'warning')
                    
            except Exception as e:
                self.log(f"❌ Error downloading {url}: {e}", 'error')
        
        self.log(f"✅ Downloaded {len(save_df)} images successfully")
        
        # Save metadata CSV
        csv_path = os.path.join(save_dir, f"{query}__saved_imgs.csv")
        save_df.to_csv(csv_path, index=False)
        self.log(f"💾 Saved metadata to: {csv_path}")
        
        return save_df


def scrape_and_download(query, pages=4, orientation="", premium=False, save_dir=None):
    """
    Convenience function to scrape and download images
    
    Args:
        query: Search query
        pages: Number of pages to scrape
        orientation: Image orientation
        premium: Premium images only
        save_dir: Directory to save images
        
    Returns:
        DataFrame with downloaded image paths
    """
    scraper = FreepikScraper()
    
    try:
        # Start driver
        if not scraper.start_driver():
            return None
        
        # Scrape images
        df = scraper.scrape_freepik(query, pages, orientation, premium)
        
        if df is None or len(df) == 0:
            print("❌ No images found")
            return None
        
        # Download images
        save_df = scraper.download_images(df, query, save_dir)
        
        return save_df
        
    finally:
        # Always stop driver
        scraper.stop_driver()


if __name__ == "__main__":
    # Test the scraper
    result = scrape_and_download(
        query="nature landscape",
        pages=2,
        orientation="landscape",
        premium=False
    )
    
    if result is not None:
        print(f"\n✅ Success! Downloaded {len(result)} images")
        print(result.head())
