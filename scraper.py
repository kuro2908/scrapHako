import os
import re
import sys
import time
from fpdf import FPDF

if sys.stdout is not None:
    sys.stdout.reconfigure(encoding='utf-8')

BASE_URL = "https://docln.sbs"

def sanitize_filename(name):
    name = re.sub(r'[<>:"/\\|?*]', '', name)
    name = name.strip('. ')
    return name

def get_story_info(page, url):
    page.goto(url, wait_until='networkidle', timeout=60000)
    page.wait_for_timeout(3000)

    data = page.evaluate('''() => {
        const result = { name: '', volumes: [] };
        const nameEl = document.querySelector('.series-name');
        if (nameEl) {
            result.name = nameEl.textContent.trim();
        } else {
            const title = document.querySelector('title');
            result.name = title ? title.textContent.split(' - ')[0].trim() : 'Truyen';
        }

        const volumeSections = document.querySelectorAll('section.volume-list');
        for (const vs of volumeSections) {
            const header = vs.querySelector('.sect-header .sect-title');
            const volName = header ? header.textContent.trim() : 'Tap khong ten';
            const chapters = [];
            
            const links = vs.querySelectorAll('.sect-body li a, .list-chapter li a, .chapter-name a, .sect-body a');
            for (const link of links) {
                const href = link.getAttribute('href') || '';
                const text = link.textContent.trim();
                if (href && text && /\\/c\\d+/.test(href)) {
                    const fullUrl = href.startsWith('http') ? href : 'https://docln.sbs' + href;
                    chapters.push({ name: text, url: fullUrl });
                }
            }
            if (chapters.length > 0) {
                result.volumes.push({ name: volName, chapters: chapters });
            }
        }

        if (result.volumes.length === 0) {
            const allLinks = document.querySelectorAll('a[href*="/c"]');
            const chapters = [];
            const seen = new Set();
            for (const link of allLinks) {
                const href = link.getAttribute('href') || '';
                const text = link.textContent.trim();
                if (href && text && /\\/c\\d+/.test(href) && text.includes('Chương') && !seen.has(href)) {
                    seen.add(href);
                    const fullUrl = href.startsWith('http') ? href : 'https://docln.sbs' + href;
                    chapters.push({ name: text, url: fullUrl });
                }
            }
            if (chapters.length > 0) {
                result.volumes.push({ name: 'Tap 01', chapters: chapters });
            }
        }
        return result;
    }''')
    return data['name'], data['volumes']

def get_chapter_content(page, url, retries=3):
    for attempt in range(retries):
        try:
            page.goto(url, wait_until='networkidle', timeout=60000)
            page.wait_for_timeout(2000)
            
            # Kiem tra xem co the chapter-content khong
            has_content = page.evaluate('''() => !!document.querySelector('#chapter-content')''')
            if not has_content:
                page.wait_for_timeout(3000)
                
            content = page.evaluate('''() => {
                const el = document.querySelector('#chapter-content');
                if (!el) return '';
                const paragraphs = [];
                for (const child of el.children) {
                    if (child.classList && child.classList.contains('note-reg')) continue;
                    if (child.tagName === 'SCRIPT' || child.tagName === 'STYLE') continue;
                    if (child.getAttribute('aria-hidden') === 'true') continue;
                    if (child.style && child.style.display === 'none') continue;
                    const text = child.textContent.trim();
                    if (text) paragraphs.push(text);
                }
                if (paragraphs.length === 0) {
                    return el.innerText || el.textContent || '';
                }
                return paragraphs.join('\\n\\n');
            }''')

            if content and len(content) > 100:
                clean_lines = []
                for line in content.split('\n'):
                    line = line.strip()
                    if not line: continue
                    if any(skip in line.lower() for skip in ['shopee', 'click vào link', 'ủng hộ hako', 'hako.vn']): continue
                    clean_lines.append(line)
                return '\n\n'.join(clean_lines)
            elif attempt < retries - 1:
                page.wait_for_timeout(3000)
            else:
                return content or ""
        except Exception as e:
            if attempt < retries - 1:
                page.wait_for_timeout(2000)
            else:
                return ""
    return ""

class PDFVietnamese(FPDF):
    def __init__(self):
        super().__init__()
        self.set_auto_page_break(auto=True, margin=20)
        self._font_name = None

    def setup_font(self):
        if self._font_name:
            return self._font_name
        system_fonts = [
            r"C:\Windows\Fonts\arial.ttf",
            r"C:\Windows\Fonts\times.ttf",
            r"C:\Windows\Fonts\tahoma.ttf",
            r"C:\Windows\Fonts\segoeui.ttf",
        ]
        for sf in system_fonts:
            if os.path.exists(sf):
                font_name = os.path.splitext(os.path.basename(sf))[0]
                self.add_font(font_name, '', sf, uni=True)
                self.set_font(font_name, '', 12)
                self._font_name = font_name
                return font_name
        self.set_font('Helvetica', '', 12)
        self._font_name = 'Helvetica'
        return 'Helvetica'

    def chapter_title(self, title):
        fn = self.setup_font()
        self.set_font(fn, '', 16)
        self.multi_cell(0, 10, title)
        self.ln(5)
        self.set_draw_color(200, 200, 200)
        self.line(10, self.get_y(), self.w - 10, self.get_y())
        self.ln(5)

    def chapter_body(self, body):
        fn = self.setup_font()
        self.set_font(fn, '', 12)
        for paragraph in body.split('\n\n'):
            paragraph = paragraph.strip()
            if paragraph:
                self.multi_cell(0, 7, paragraph)
                self.ln(3)

def create_volume_pdf(vol_name, chapters_data, output_path):
    pdf = PDFVietnamese()
    for chap_name, chap_content in chapters_data:
        pdf.add_page()
        pdf.chapter_title(chap_name)
        if chap_content:
            pdf.chapter_body(chap_content)
    pdf.output(output_path)
