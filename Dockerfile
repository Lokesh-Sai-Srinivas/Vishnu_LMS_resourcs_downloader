# Use the official Microsoft Playwright image which includes all browser dependencies
FROM mcr.microsoft.com/playwright/python:v1.43.0-jammy

# Set working directory
WORKDIR /app

# We only need playwright for the script, ignoring the bloated requirements.txt
RUN pip install --no-cache-dir playwright

# Copy the scraper script
COPY scraper.py /app/scraper.py

# Create the downloads directory
RUN mkdir -p /root/Downloads/Vishnu_LMS_Resources

# Set a volume so the user can map their local folder to get the downloads
VOLUME /root/Downloads/Vishnu_LMS_Resources

# Set the default entrypoint to run the scraper
ENTRYPOINT ["python", "scraper.py"]
