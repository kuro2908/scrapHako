import tkinter as tk
from tkinter import ttk, filedialog, messagebox
import threading
import os
import time

from playwright.sync_api import sync_playwright

# Import scraper modules
from scraper import get_story_info, get_chapter_content, create_volume_pdf, sanitize_filename

class ScraperApp:
    def __init__(self, root):
        self.root = root
        self.root.title("Công cụ tải truyện Docln.sbs")
        self.root.geometry("800x600")
        self.root.minsize(600, 400)
        
        self.story_name = ""
        self.volumes_data = []
        self.output_dir = os.path.join(os.getcwd(), "Truyen_Tai_Ve")
        
        self.create_widgets()
        
    def create_widgets(self):
        frame_top = ttk.Frame(self.root, padding=10)
        frame_top.pack(fill=tk.X)
        
        ttk.Label(frame_top, text="Link truyện:").pack(side=tk.LEFT, padx=(0, 5))
        self.entry_url = ttk.Entry(frame_top, width=60)
        self.entry_url.pack(side=tk.LEFT, fill=tk.X, expand=True, padx=(0, 5))
        
        self.btn_fetch = ttk.Button(frame_top, text="Lấy danh sách", command=self.on_fetch)
        self.btn_fetch.pack(side=tk.LEFT)
        
        frame_mid = ttk.Frame(self.root, padding=10)
        frame_mid.pack(fill=tk.BOTH, expand=True)
        
        frame_actions = ttk.Frame(frame_mid)
        frame_actions.pack(fill=tk.X, pady=(0, 5))
        ttk.Button(frame_actions, text="Chọn tất cả", command=lambda: self.toggle_all(True)).pack(side=tk.LEFT, padx=(0, 5))
        ttk.Button(frame_actions, text="Bỏ chọn tất cả", command=lambda: self.toggle_all(False)).pack(side=tk.LEFT)
        
        columns = ("url",)
        self.tree = ttk.Treeview(frame_mid, columns=columns, show="tree")
        self.tree.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        
        scrollbar = ttk.Scrollbar(frame_mid, orient=tk.VERTICAL, command=self.tree.yview)
        self.tree.configure(yscroll=scrollbar.set)
        scrollbar.pack(side=tk.RIGHT, fill=tk.Y)
        
        self.tree.bind('<Button-1>', self.on_tree_click)
        
        frame_bottom = ttk.Frame(self.root, padding=10)
        frame_bottom.pack(fill=tk.X)
        
        ttk.Label(frame_bottom, text="Thư mục lưu:").grid(row=0, column=0, sticky=tk.W, pady=5)
        self.lbl_folder = ttk.Label(frame_bottom, text=self.output_dir, foreground="blue")
        self.lbl_folder.grid(row=0, column=1, sticky=tk.W, padx=5, pady=5)
        ttk.Button(frame_bottom, text="Đổi thư mục", command=self.choose_folder).grid(row=0, column=2, sticky=tk.E, pady=5)
        
        ttk.Label(frame_bottom, text="Tên file gộp (để trống nếu muốn chia theo Tập):").grid(row=1, column=0, sticky=tk.W, pady=5)
        self.entry_filename = ttk.Entry(frame_bottom)
        self.entry_filename.grid(row=1, column=1, sticky=tk.EW, padx=5, pady=5)
        
        self.progress_var = tk.DoubleVar()
        self.progress = ttk.Progressbar(frame_bottom, variable=self.progress_var, maximum=100)
        self.progress.grid(row=2, column=0, columnspan=3, sticky=tk.EW, pady=5)
        
        self.lbl_status = ttk.Label(frame_bottom, text="Trạng thái: Sẵn sàng")
        self.lbl_status.grid(row=3, column=0, columnspan=2, sticky=tk.W, pady=5)
        
        self.btn_download = ttk.Button(frame_bottom, text="Bắt đầu tải", command=self.on_download)
        self.btn_download.grid(row=3, column=2, sticky=tk.E, pady=5)
        
        frame_bottom.columnconfigure(1, weight=1)

    def set_status(self, text):
        self.lbl_status.config(text=f"Trạng thái: {text}")
        self.root.update_idletasks()

    def on_fetch(self):
        url = self.entry_url.get().strip()
        if not url:
            messagebox.showwarning("Lỗi", "Vui lòng nhập link truyện!")
            return
            
        self.btn_fetch.config(state=tk.DISABLED)
        self.set_status("Đang lấy thông tin truyện (mở trình duyệt ngầm)...")
        self.tree.delete(*self.tree.get_children())
        
        def fetch_task():
            try:
                with sync_playwright() as p:
                    # Dung Edge mac dinh tren Windows de khong can tai Chromium
                    browser = p.chromium.launch(channel='msedge', headless=True)
                    page = browser.new_page()
                    name, vols = get_story_info(page, url)
                    browser.close()
                self.root.after(0, self.update_tree, name, vols)
            except Exception as e:
                self.root.after(0, self.on_fetch_error, str(e))
                
        threading.Thread(target=fetch_task, daemon=True).start()

    def update_tree(self, name, vols):
        self.story_name = name
        self.volumes_data = vols
        
        self.set_status(f"Đã lấy thành công: {name}")
        
        safe_name = sanitize_filename(name)
        self.output_dir = os.path.join(os.getcwd(), safe_name)
        self.lbl_folder.config(text=self.output_dir)
        
        for vol_idx, vol in enumerate(vols):
            # Them open=True de mo rong danh sach tap
            vol_node = self.tree.insert("", tk.END, text=f"[x] {vol['name']} ({len(vol['chapters'])} chương)", open=True, tags=('volume',))
            for chap_idx, chap in enumerate(vol['chapters']):
                self.tree.insert(vol_node, tk.END, text=f"[x] {chap['name']}", values=(chap['url'],), tags=('chapter',))
                
        self.btn_fetch.config(state=tk.NORMAL)

    def on_fetch_error(self, error_msg):
        self.btn_fetch.config(state=tk.NORMAL)
        self.set_status("Lỗi lấy thông tin!")
        messagebox.showerror("Lỗi", f"Không thể lấy thông tin truyện:\n{error_msg}")

    def on_tree_click(self, event):
        item = self.tree.identify('item', event.x, event.y)
        column = self.tree.identify_column(event.x)
        if column == '#0' and item:
            text = self.tree.item(item, 'text')
            if text.startswith('[x]'):
                new_text = text.replace('[x]', '[ ]', 1)
                self.tree.item(item, text=new_text)
                self.update_children_state(item, '[ ]')
                self.update_parent_state(item)
            elif text.startswith('[ ]'):
                new_text = text.replace('[ ]', '[x]', 1)
                self.tree.item(item, text=new_text)
                self.update_children_state(item, '[x]')
                self.update_parent_state(item)

    def update_children_state(self, item, state_str):
        for child in self.tree.get_children(item):
            child_text = self.tree.item(child, 'text')
            if child_text.startswith('[x]') or child_text.startswith('[ ]'):
                self.tree.item(child, text=state_str + child_text[3:])
            self.update_children_state(child, state_str)

    def update_parent_state(self, item):
        parent = self.tree.parent(item)
        if not parent:
            return
            
        children = self.tree.get_children(parent)
        all_checked = all(self.tree.item(c, 'text').startswith('[x]') for c in children)
        
        parent_text = self.tree.item(parent, 'text')
        if all_checked:
            self.tree.item(parent, text='[x]' + parent_text[3:])
        else:
            self.tree.item(parent, text='[ ]' + parent_text[3:])
            
        self.update_parent_state(parent)

    def toggle_all(self, check):
        state_str = '[x]' if check else '[ ]'
        for item in self.tree.get_children():
            text = self.tree.item(item, 'text')
            self.tree.item(item, text=state_str + text[3:])
            self.update_children_state(item, state_str)

    def choose_folder(self):
        folder = filedialog.askdirectory(initialdir=self.output_dir)
        if folder:
            self.output_dir = folder
            self.lbl_folder.config(text=self.output_dir)

    def on_download(self):
        if not self.story_name:
            messagebox.showwarning("Lỗi", "Chưa có danh sách truyện. Vui lòng Lấy danh sách trước!")
            return
            
        selected_data = []
        for vol_item in self.tree.get_children():
            vol_text = self.tree.item(vol_item, 'text')
            vol_name = vol_text[4:].split(' (')[0] # Cat bo phan "(xx chuong)"
            
            selected_chaps = []
            for chap_item in self.tree.get_children(vol_item):
                chap_text = self.tree.item(chap_item, 'text')
                if chap_text.startswith('[x]'):
                    chap_name = chap_text[4:]
                    chap_url = self.tree.item(chap_item, 'values')[0]
                    selected_chaps.append({'name': chap_name, 'url': chap_url})
                    
            if selected_chaps:
                selected_data.append({'name': vol_name, 'chapters': selected_chaps})
                
        if not selected_data:
            messagebox.showwarning("Lỗi", "Bạn chưa chọn chương nào để tải!")
            return
            
        self.btn_download.config(state=tk.DISABLED)
        self.btn_fetch.config(state=tk.DISABLED)
        os.makedirs(self.output_dir, exist_ok=True)
        
        custom_filename = self.entry_filename.get().strip()
        
        threading.Thread(target=self.download_task, args=(selected_data, custom_filename), daemon=True).start()

    def download_task(self, selected_data, custom_filename):
        total_chaps = sum(len(vol['chapters']) for vol in selected_data)
        downloaded = 0
        self.progress_var.set(0)
        
        try:
            with sync_playwright() as p:
                browser = p.chromium.launch(channel='msedge', headless=True)
                page = browser.new_page()
                
                all_chapters_data = []
                
                for vol_idx, vol in enumerate(selected_data):
                    vol_name = vol['name']
                    chapters_data = []
                    
                    self.set_status(f"Đang xử lý {vol_name}...")
                    
                    for chap in vol['chapters']:
                        self.set_status(f"Đang tải: {chap['name']}...")
                        content = get_chapter_content(page, chap['url'])
                        chapters_data.append((chap['name'], content))
                        
                        downloaded += 1
                        self.progress_var.set((downloaded / total_chaps) * 100)
                        
                    if custom_filename:
                        all_chapters_data.extend(chapters_data)
                    else:
                        pdf_name = sanitize_filename(f"{vol_idx+1:02d}. {vol_name} ({len(chapters_data)} chuong)") + ".pdf"
                        pdf_path = os.path.join(self.output_dir, pdf_name)
                        
                        self.set_status(f"Đang tạo PDF cho {vol_name}...")
                        try:
                            create_volume_pdf(vol_name, chapters_data, pdf_path)
                        except Exception as e:
                            txt_name = sanitize_filename(f"{vol_idx+1:02d}. {vol_name}") + ".txt"
                            txt_path = os.path.join(self.output_dir, txt_name)
                            with open(txt_path, 'w', encoding='utf-8') as f:
                                f.write(f"=== {vol_name} ===\n\n")
                                for chap_name, chap_content in chapters_data:
                                    f.write(f"\n{'='*40}\n{chap_name}\n{'='*40}\n\n")
                                    if chap_content:
                                        f.write(chap_content)
                                    f.write("\n\n")
                
                if custom_filename:
                    if not custom_filename.lower().endswith('.pdf'):
                        custom_filename += '.pdf'
                    pdf_path = os.path.join(self.output_dir, sanitize_filename(custom_filename))
                    self.set_status(f"Đang tạo PDF gộp...")
                    try:
                        create_volume_pdf("Truyện gộp", all_chapters_data, pdf_path)
                    except Exception as e:
                        txt_name = sanitize_filename(custom_filename).replace('.pdf', '') + ".txt"
                        txt_path = os.path.join(self.output_dir, txt_name)
                        with open(txt_path, 'w', encoding='utf-8') as f:
                            for chap_name, chap_content in all_chapters_data:
                                f.write(f"\n{'='*40}\n{chap_name}\n{'='*40}\n\n")
                                if chap_content:
                                    f.write(chap_content)
                                f.write("\n\n")
                                
                browser.close()
        except Exception as e:
            self.root.after(0, messagebox.showerror, "Lỗi trình duyệt", f"Lỗi: {str(e)}")
            
        self.root.after(0, self.on_download_complete)

    def on_download_complete(self):
        self.set_status("Đã tải xong!")
        self.progress_var.set(100)
        self.btn_download.config(state=tk.NORMAL)
        self.btn_fetch.config(state=tk.NORMAL)
        messagebox.showinfo("Hoàn thành", f"Đã tải xong truyện!\nLưu tại: {self.output_dir}")

if __name__ == "__main__":
    root = tk.Tk()
    try:
        root.tk.call("source", "azure.tcl")
        root.tk.call("set_theme", "light")
    except:
        pass
    app = ScraperApp(root)
    root.mainloop()
