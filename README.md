# Vishnu LMS Resource Downloader 🚀

![Python](https://img.shields.io/badge/Python-3.10+-blue.svg)
![Playwright](https://img.shields.io/badge/Playwright-Supported-green.svg)
![Docker](https://img.shields.io/badge/Docker-Ready-blue.svg)

> A production-ready, headless browser scraper designed to automate the downloading of course materials from the Vishnu LMS platform.

Tired of manually clicking through hundreds of folders and PDF viewers to get your course materials? **Vishnu LMS Resource Downloader** completely automates this process. Built with Microsoft Playwright, it navigates the LMS, expands collapsed sections, detects hidden resource links, handles complex Moodle file viewers, and downloads everything into neatly organized local directories.

## ✨ Features

- **Automated Login & Discovery**: Securely logs in and automatically discovers all your enrolled courses.
- **Deep Scraping**: Handles nested folders, PDF viewer wrappers, and direct download links seamlessly.
- **Smart Formatting**: Cleans and organizes downloaded files into course-specific folders.
- **Headless Execution**: Runs silently in the background using a Chromium headless browser.
- **Dockerized**: Fully containerized for zero-setup execution. No need to install browsers locally!

## 🐳 Running with Docker (Recommended)

The easiest way to run the scraper without worrying about dependencies.

```bash
# Pull the image from Docker Hub
docker pull lokeshsaisrinivas/lms-scraper

# Run the container (maps the downloads to your local ~/Downloads/Vishnu_LMS_Resources folder)
docker run -v ~/Downloads/Vishnu_LMS_Resources:/root/Downloads/Vishnu_LMS_Resources \
  -e LMS_USERNAME="your_email@vishnu.edu.in" \
  -e LMS_PASSWORD="your_password" \
  lokeshsaisrinivas/lms-scraper --subjects "DevOps" "Compiler Design"
```
*(Leave `--subjects` empty to download all courses)*

## 💻 Running Locally (Python)

If you prefer to run it natively using Python:

1. **Clone the repository:**
   ```bash
   git clone https://github.com/Lokesh-Sai-Srinivas/Vishnu_LMS_resourcs_downloader.git
   cd Vishnu_LMS_resourcs_downloader
   ```

2. **Install dependencies:**
   ```bash
   pip install playwright
   playwright install chromium
   ```

3. **Run the script:**
   ```bash
   # Using arguments
   python scraper.py --username "your_email@vishnu.edu.in" --password "your_password" --subjects "DevOps"

   # Or using environment variables
   set LMS_USERNAME=your_email@vishnu.edu.in
   set LMS_PASSWORD=your_password
   python scraper.py
   ```

## ⚠️ Disclaimer
This tool is intended for personal, educational use only to help students locally backup their course materials. Please use responsibly to avoid overloading the LMS servers.
