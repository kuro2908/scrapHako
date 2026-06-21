"""Test nhanh scraper - chi lay 2 chuong dau cua tap 1 de xac nhan tool chay dung."""
from playwright.sync_api import sync_playwright
from scraper import get_story_info, get_chapter_content, create_volume_pdf, sanitize_filename
import os
import sys
sys.stdout.reconfigure(encoding='utf-8')

URL = "https://docln.sbs/ai-dich/21697-phan-dien-toc-vang-trong-tieu-thuyet-phuong-ngao-thien-cung-muon-hanh-phuc"

with sync_playwright() as p:
    browser = p.chromium.launch(headless=True)
    context = browser.new_context(
        user_agent='Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36',
        viewport={'width': 1280, 'height': 720}
    )
    page = context.new_page()

    # Lay thong tin
    story_name, volumes = get_story_info(page, URL)
    print(f"Ten truyen: {story_name}")
    print(f"So tap: {len(volumes)}")
    for i, v in enumerate(volumes):
        print(f"  {i+1}. {v['name']} - {len(v['chapters'])} chuong")

    if volumes:
        vol = volumes[0]
        print(f"\nTest lay 20 chuong dau cua '{vol['name']}'...")

        for chap in vol['chapters'][:20]:
            print(f"  Lay: {chap['name']}")

    browser.close()
