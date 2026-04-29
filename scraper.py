import os
import re
import time
import argparse
from playwright.sync_api import sync_playwright

def clean_title(title):
    """Clean title by removing newlines, extra spaces, and invalid filename characters."""
    title = re.sub(r'\r?\n|\r', ' ', title)
    title = re.sub(r'\s+', ' ', title).strip()
    return re.sub(r'[/\\?%*:|"<> \t]', '-', title)

def scrape_lms(username, password, target_subjects=None):
    if target_subjects and isinstance(target_subjects, str):
        target_subjects = [target_subjects]
    
    with sync_playwright() as p:
        # Launch browser in headless mode (change to False to see browser)
        browser = p.chromium.launch(headless=True)
        context = browser.new_context()
        page = context.new_page()

        try:
            print("--- Starting Login ---")
            page.goto("https://www.vishnulearning.com/login/index.php")
            
            # Login process
            page.click("#username")
            page.fill("#username", username)
            page.click("#password")
            page.fill("#password", password)
            
            with page.expect_navigation(wait_until="networkidle"):
                page.click("#loginbtn")
            
            print("Login successful.")

            print("--- Navigating to Profile/Courses ---")
            # Navigate to the profile page that lists courses
            # Note: The ID might vary, so we can go to user/profile.php first
            page.goto("https://www.vishnulearning.com/user/profile.php")
            
            # Find the 'Courses' tab
            courses_tab = page.locator('a.nav-link[title="Courses"]')
            if not courses_tab.is_visible():
                # Try the direct local profile link discovered earlier
                page.goto("https://www.vishnulearning.com/local/users/profile.php?id=36220")
                courses_tab = page.locator('a.nav-link[title="Courses"]')

            courses_tab.wait_for(state="visible")
            courses_tab.click()
            
            all_discovered_courses = []
            current_page = 1
            
            while True:
                print(f"Checking Page {current_page}...")
                try:
                    page.wait_for_selector(".usercourseslist", timeout=60000)
                    page.wait_for_timeout(2000) # Wait for links to populate
                except:
                    print("Timeout waiting for courses list.")
                    break

                course_links = page.locator('.usercourseslist h5 a').all()
                for link in course_links:
                    try:
                        full_name = link.inner_text().split('\n')[0].strip()
                        href = link.get_attribute("href")
                        if href and not any(c['url'] == href for c in all_discovered_courses):
                            all_discovered_courses.append({"name": full_name, "url": href})
                            print(f"   Found: {full_name}")
                    except:
                        pass
                
                # Check for next page
                current_page += 1
                next_page_btn = page.locator("ul.pagination li.page-item a.page-link", has_text=str(current_page))
                if next_page_btn.count() > 0 and next_page_btn.is_visible():
                    print(f"Moving to Page {current_page}...")
                    prev_first_course = page.locator('.usercourseslist h5 a').first.inner_text()
                    next_page_btn.click()
                    # Wait for page content to change
                    try:
                        page.wait_for_function(
                            f"() => document.querySelector('.usercourseslist h5 a')?.innerText !== '{prev_first_course}'",
                            timeout=15000
                        )
                    except:
                        print("Page transition timed out.")
                    page.wait_for_timeout(1000)
                else:
                    break
            
            print(f"--- Discovered {len(all_discovered_courses)} courses total ---")

            # Filter courses if target_subjects is provided
            if target_subjects:
                courses_to_process = []
                for ts in target_subjects:
                    found = False
                    for dc in all_discovered_courses:
                        if ts.lower() in dc['name'].lower():
                            courses_to_process.append(dc)
                            found = True
                    if not found:
                        print(f"Warning: Course matching '{ts}' not found.")
            else:
                courses_to_process = all_discovered_courses

            print(f"--- Starting Scraping for {len(courses_to_process)} courses ---")

            for course in courses_to_process:
                print(f"\n>>> Processing Course: {course['name']}")
                page.goto(course['url'], wait_until="networkidle")
                
                print("--- Extracting Resource Links ---")
                page.wait_for_load_state("networkidle")
                
                # Expand all sections if they are collapsed
                print("Expanding sections...")
                expand_selectors = [
                    '.section-toggle', 
                    '.toggle-container', 
                    '.collapse-indicator', 
                    '[data-toggle="collapse"]',
                    '.toggle-icon',
                    '.sectionname' 
                ]
                for selector in expand_selectors:
                    try:
                        toggles = page.locator(selector).all()
                        for toggle in toggles:
                            if toggle.is_visible():
                                try:
                                    toggle.click(timeout=2000)
                                    page.wait_for_timeout(300)
                                except: pass
                    except: pass
                
                # Scroll multiple times to trigger lazy loading
                for _ in range(3):
                    page.evaluate("window.scrollTo(0, document.body.scrollHeight)")
                    page.wait_for_timeout(1000)
                page.evaluate("window.scrollTo(0, 0)") # Scroll back up

                # Identify resources
                resource_elements = page.locator('a.aalink').all()
                resources = []
                seen_urls = set()
                
                for el in resource_elements:
                    href = el.get_attribute("href")
                    if not href or href in seen_urls:
                        continue
                    
                    seen_urls.add(href)
                    title = el.inner_text().strip()
                    if not title: continue # Skip empty links
                    
                    # Try to find the section name this resource belongs to
                    section_name = "General"
                    try:
                        section_header = el.locator("xpath=ancestor::li[contains(@class, 'section')]").locator("h3, h4").first
                        if section_header.count() > 0:
                            section_name = clean_title(section_header.inner_text())
                    except:
                        pass

                    if "mod/resource/view.php" in href:
                        resources.append({"title": clean_title(title), "url": href, "type": "file", "section": section_name})
                    elif "mod/folder/view.php" in href:
                        resources.append({"title": clean_title(title), "url": href, "type": "folder", "section": section_name})
                
                print(f"Found {len(resources)} unique resources (files/folders).")

                # Create course directory
                home_dir = os.path.expanduser("~")
                base_download_path = os.path.join(home_dir, "Downloads", "Vishnu_LMS_Resources")
                course_dir = os.path.join(base_download_path, clean_title(course['name']))
                os.makedirs(course_dir, exist_ok=True)
                print(f"Saving resources to: {course_dir}")

                def download_resource(p_context, url, target_dir, res_title):
                    new_page = p_context.new_page()
                    try:
                        new_page.set_default_timeout(60000)
                        
                        # Use a list to store the download so the listener can modify it
                        download_data = {"dl": None}
                        new_page.on("download", lambda dl: download_data.update({"dl": dl}))
                        
                        response = None
                        try:
                            # Move to the URL. If it's a download, goto might throw but listener will catch.
                            response = new_page.goto(url, wait_until="commit", timeout=30000)
                        except Exception as ge:
                            pass # Often fails if navigation becomes a download
                        
                        # Wait a bit for the download event to fire if it was a download link
                        if not download_data["dl"]:
                            new_page.wait_for_timeout(2000)
                        
                        # Method 1: Check if it's a direct download attachment
                        if download_data["dl"]:
                            dl = download_data["dl"]
                            filename = dl.suggested_filename
                            if "view.php" in filename or len(filename.split('.')) < 2:
                                ext = filename.split('.')[-1] if '.' in filename else "dat"
                                filename = f"{res_title}.{ext}" if ext != "php" else res_title
                            dl.save_as(os.path.join(target_dir, filename))
                            print(f"   Saved: {filename}")
                            return True

                        # Method 2: Check if it's a PDF viewer page
                        if response and "application/pdf" in (response.headers.get("content-type") or ""):
                            filename = f"{res_title}.pdf"
                            bytes_res = p_context.request.get(response.url, timeout=60000)
                            with open(os.path.join(target_dir, filename), "wb") as f:
                                f.write(bytes_res.body())
                            print(f"   Saved: {filename} (direct fetch)")
                            return True

                        # Method 3: Check for workaround links or iframes in the page
                        # Some Moodle sites wrap PDFs in a viewer with a download link
                        new_page.wait_for_load_state("domcontentloaded")
                        workaround = new_page.locator("div.resourceworkaround a, iframe#resourceobject, a:has-text('Download'), a:has-text('view')").first
                        if workaround.count() > 0:
                            w_href = workaround.get_attribute("href") or workaround.get_attribute("src")
                            if w_href:
                                try:
                                    with new_page.expect_download(timeout=30000) as dl_info:
                                        new_page.goto(w_href)
                                    dl = dl_info.value
                                    dl.save_as(os.path.join(target_dir, dl.suggested_filename))
                                    print(f"   Saved: {dl.suggested_filename} (via workaround)")
                                    return True
                                except: pass
                            
                        print(f"   Warning: Could not detect file for {res_title}")
                        return False
                        
                    except Exception as e:
                        print(f"   Error downloading {res_title}: {str(e)[:100]}")
                        return False
                    finally:
                        new_page.close()

                print("--- Starting Downloads ---")
                for res in resources:
                    print(f"Processing: {res['title']}")
                    # Save everything directly to course_dir instead of section subfolders
                    target_dir = course_dir 
                    
                    if res['type'] == 'folder':
                        folder_page = context.new_page()
                        try:
                            folder_page.goto(res['url'], wait_until="networkidle")
                            dl_folder_btn = folder_page.locator('button:has-text("Download folder"), input[value="Download folder"]')
                            if dl_folder_btn.count() > 0:
                                with folder_page.expect_download(timeout=200000) as zip_info:
                                    dl_folder_btn.first.click()
                                zip_dl = zip_info.value
                                zip_dl.save_as(os.path.join(target_dir, f"{res['title']}.zip"))
                                print(f"   Saved Folder ZIP: {res['title']}.zip")
                            else:
                                file_links = folder_page.locator('span.fp-filename-icon a').all()
                                for f_link in file_links:
                                    f_href = f_link.get_attribute("href")
                                    f_title = f_link.inner_text()
                                    if f_href:
                                        download_resource(context, f_href, target_dir, f_title)
                        except Exception as fe:
                            print(f"   Error in folder {res['title']}: {fe}")
                        finally:
                            folder_page.close()
                    else:
                        download_resource(context, res['url'], target_dir, res['title'])

        except Exception as e:
            print(f"An error occurred: {str(e)}")
        finally:
            browser.close()
            print("--- Scraper Finished ---")

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="LMS PDF Scraper (Multi-Course Mode)")
    parser.add_argument("--username", help="LMS Username. Can also be set via LMS_USERNAME environment variable.")
    parser.add_argument("--password", help="LMS Password. Can also be set via LMS_PASSWORD environment variable.")
    parser.add_argument("--subjects", nargs="*", default=[], help="List of subjects to download. Empty means all courses. Example: --subjects DevOps 'Compiler Design'")
    
    args = parser.parse_args()

    print("=== LMS PDF Scraper (Multi-Course Mode) ===")
    
    user = args.username or os.environ.get("LMS_USERNAME")
    pwd = args.password or os.environ.get("LMS_PASSWORD")
    subjects = args.subjects

    if not user or not pwd:
        print("Error: Username and Password are required. Provide them via --username/--password or LMS_USERNAME/LMS_PASSWORD env vars.")
    else:
        scrape_lms(user, pwd, subjects)
