"""VendettaEditor - standalone Tkinter photo/video organizer and batch processor.
Windows-first desktop media library, photo tools, video utilities and compression workstation.
"""
from __future__ import annotations
import os, sys, json, time, shutil, hashlib, threading, queue, subprocess, csv, math, sqlite3, platform, tempfile, zipfile, importlib.util
from pathlib import Path
from datetime import datetime
import tkinter as tk
from tkinter import ttk, filedialog, messagebox, simpledialog

try:
    from PIL import Image, ImageTk, ImageEnhance, ImageFilter, ImageOps
except ImportError:
    Image = ImageTk = ImageEnhance = ImageFilter = ImageOps = None
try:
    import cv2
    import numpy as np
except ImportError:
    cv2 = None
    np = None
try:
    import rawpy
except ImportError:
    rawpy = None

APP_NAME = "VendettaEditor"
APP_VERSION = "3.2.0"
RAW_EXTS = {'.dng','.cr2','.cr3','.nef','.arw','.raf','.rw2','.orf','.pef'}
PHOTO_EXTS = {'.jpg','.jpeg','.png','.webp','.bmp','.tif','.tiff','.gif'} | RAW_EXTS
VIDEO_EXTS = {'.mp4','.mov','.mkv','.avi','.webm','.m4v','.flv','.wmv'}
MEDIA_EXTS = PHOTO_EXTS | VIDEO_EXTS
BG, PANEL, PANEL2, TEXT, MUTED, ACCENT = '#101216','#191d24','#222832','#e8edf2','#9ba8b7','#36a3ff'

THEMES = {
    'Dark': {'bg':'#101216','panel':'#191d24','panel2':'#222832','text':'#e8edf2','muted':'#9ba8b7','accent':'#36a3ff','accent_hover':'#257fc4','button':'#303946','track':'#394555','selected':'#174b75','preview':'#080a0d'},
    'Light': {'bg':'#edf1f5','panel':'#ffffff','panel2':'#e1e7ee','text':'#202936','muted':'#657386','accent':'#2563eb','accent_hover':'#1d4ed8','button':'#d5dde7','track':'#c3ccd8','selected':'#2563eb','preview':'#dce3eb'},
    'Red': {'bg':'#160e10','panel':'#241518','panel2':'#351d22','text':'#f8ecee','muted':'#c5a5aa','accent':'#ef4444','accent_hover':'#dc2626','button':'#4a282e','track':'#65343c','selected':'#a52b38','preview':'#0d0809'},
    'Yellow': {'bg':'#17150c','panel':'#262315','panel2':'#38321b','text':'#fff8dc','muted':'#c8bd91','accent':'#eab308','accent_hover':'#ca8a04','button':'#4b421f','track':'#62572b','selected':'#8b6b0c','preview':'#0c0b06'},
    'Blue': {'bg':'#0c1420','panel':'#142235','panel2':'#1c304a','text':'#e7f1ff','muted':'#9bb0ca','accent':'#3b82f6','accent_hover':'#2563eb','button':'#294361','track':'#34577e','selected':'#245ca5','preview':'#070d16'},
    'Green': {'bg':'#0d1712','panel':'#17251d','panel2':'#203329','text':'#e8f6ec','muted':'#a2bbaa','accent':'#22c55e','accent_hover':'#16a34a','button':'#294634','track':'#365b42','selected':'#1c7840','preview':'#080f0b'},
    'Aqua': {'bg':'#0b1719','panel':'#14272a','panel2':'#1c383c','text':'#e5fbfc','muted':'#9fc5c8','accent':'#06b6d4','accent_hover':'#0891b2','button':'#245057','track':'#306a73','selected':'#087d91','preview':'#061012'},
    'Pink': {'bg':'#190f17','panel':'#291827','panel2':'#3b2137','text':'#fff0fa','muted':'#c9a8bf','accent':'#ec4899','accent_hover':'#db2777','button':'#512c49','track':'#6a3b5e','selected':'#a83279','preview':'#10080f'},
    'Purple': {'bg':'#140f1d','panel':'#21182f','panel2':'#302344','text':'#f4edff','muted':'#b8a9ce','accent':'#a855f7','accent_hover':'#9333ea','button':'#44305e','track':'#5b407c','selected':'#7040a8','preview':'#0b0711'},
    'Orange': {'bg':'#19120d','panel':'#2a1e16','panel2':'#3d2a1d','text':'#fff2e7','muted':'#c9aa92','accent':'#f97316','accent_hover':'#ea580c','button':'#58371f','track':'#744927','selected':'#a64e13','preview':'#100a06'},
    'Monochrome': {'bg':'#111111','panel':'#1e1e1e','panel2':'#2b2b2b','text':'#f0f0f0','muted':'#aaaaaa','accent':'#d4d4d4','accent_hover':'#bdbdbd','button':'#383838','track':'#505050','selected':'#666666','preview':'#050505'},
}


def human_size(n):
    n=float(n)
    for unit in ('B','KB','MB','GB','TB'):
        if n < 1024 or unit == 'TB': return f'{n:.1f} {unit}'
        n /= 1024


def safe_name(name):
    return ''.join(c if c not in '<>:\\"/|?*' and ord(c)>=32 else '_' for c in name).strip(' .') or 'untitled'


def bundled_tool(name):
    """Find FFmpeg beside the packaged app, in PyInstaller's bundle, or on PATH."""
    candidates = []
    if getattr(sys, "frozen", False):
        candidates.append(Path(sys.executable).resolve().parent / name)
        bundle_dir = getattr(sys, "_MEIPASS", None)
        if bundle_dir:
            candidates.append(Path(bundle_dir) / name)
    candidates.append(Path(__file__).resolve().parent / name)
    candidates.append(Path(__file__).resolve().parent / "ffmpeg" / "bin" / name)
    for candidate in candidates:
        if candidate.is_file():
            return str(candidate)
    return shutil.which(name)


def ffmpeg_path():
    return bundled_tool("ffmpeg.exe" if sys.platform == "win32" else "ffmpeg")


def ffprobe_path():
    return bundled_tool("ffprobe.exe" if sys.platform == "win32" else "ffprobe")


def collect_system_diagnostics(app_data_dir=None):
    """Collect privacy-conscious local health checks without reading user media."""
    checks = []
    def add(name, status, detail):
        checks.append({"name": name, "status": status, "detail": str(detail)})

    add("Application", "PASS", f"VendettaEditor {APP_VERSION}")
    add("Operating system", "INFO", f"{platform.system()} {platform.release()} ({platform.machine()})")
    add("Python runtime", "PASS" if sys.version_info >= (3, 10) else "WARN", platform.python_version())
    add("Process architecture", "PASS" if sys.maxsize > 2**32 else "WARN", "64-bit" if sys.maxsize > 2**32 else "32-bit")

    for package, module_name, required in (("Pillow", "PIL", True), ("OpenCV", "cv2", False), ("rawpy", "rawpy", False)):
        available = importlib.util.find_spec(module_name) is not None
        add(package, "PASS" if available or not required else "FAIL", "Available" if available else ("Required package is missing" if required else "Optional feature unavailable"))

    for label, resolver in (("FFmpeg", ffmpeg_path), ("FFprobe", ffprobe_path)):
        path = resolver()
        if not path:
            add(label, "FAIL", "Not found. Video processing features may not work.")
            continue
        try:
            result = subprocess.run([path, "-version"], capture_output=True, text=True, timeout=8, check=False, creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
            first_line = (result.stdout or result.stderr).splitlines()[0][:180]
            add(label, "PASS" if result.returncode == 0 else "WARN", first_line or f"Exit code {result.returncode}")
        except Exception as exc:
            add(label, "WARN", f"Could not run version check: {type(exc).__name__}")

    if app_data_dir:
        try:
            folder = Path(app_data_dir)
            folder.mkdir(parents=True, exist_ok=True)
            probe = folder / (".vendettaeditor_write_test_" + str(os.getpid()))
            probe.write_text("ok", encoding="utf-8")
            probe.unlink(missing_ok=True)
            add("Application data folder", "PASS", "Readable and writable")
            free = shutil.disk_usage(folder).free
            add("Free disk space", "PASS" if free >= 512 * 1024 * 1024 else "WARN", f"{human_size(free)} available")
        except Exception as exc:
            add("Application data folder", "FAIL", f"Not writable: {type(exc).__name__}")

    return checks


def load_photo_pixels(path):
    """Load standard images or develop supported RAW camera files into RGB pixels."""
    ext=Path(path).suffix.lower()
    if ext in RAW_EXTS:
        if rawpy is None: raise RuntimeError('RAW photo support requires rawpy.')
        with rawpy.imread(path) as raw:
            arr=raw.postprocess(use_camera_wb=True, no_auto_bright=False)
        return Image.fromarray(arr).convert('RGB')
    return ImageOps.exif_transpose(Image.open(path)).convert('RGB')


class MediaStudio:
    def __init__(self, root):
        self.root=root; root.title(APP_NAME+' — Media Workstation'); root.geometry('1500x940'); root.minsize(1180,740); root.configure(bg=BG)
        try:
            icon_path = Path(getattr(sys, '_MEIPASS', Path(__file__).resolve().parent)) / 'app.ico'
            if icon_path.is_file(): root.iconbitmap(str(icon_path))
        except Exception:
            pass
        self.root_dir=None; self.output_dir=None; self.same_folder=tk.BooleanVar(value=True); self.files=[]; self.visible=[]; self.current=None; self._scan_token=0; self._scan_running=False; self.display_limit=1000; self.preview_img=None; self.original_img=None; self.edited_img=None
        self.db_path=self._database_path(); self._init_database()
        self.jobs=queue.Queue(); self.job_lock=threading.Lock(); self.history=[]; self.worker_alive=True; self.active=set(); self.analysis_running=False; self.analysis_cancel=False; self.active_lut=None; self.crop_ratio=tk.StringVar(value='Original')
        self.session={}; self.categories={}; self.luts={}; self.theme_var=tk.StringVar(value='Dark'); self.theme_name='Dark'; self.last_failed=[]; self.filter_var=tk.StringVar(value='All media'); self.search_var=tk.StringVar(); self.category_var=tk.StringVar()
        self.quality=tk.IntVar(value=82); self.video_crf=tk.IntVar(value=25); self.max_dimension=tk.IntVar(value=1920); self.video_codec=tk.StringVar(value='libx264'); self.replace_original=tk.BooleanVar(value=False); self.min_savings=tk.IntVar(value=2)
        self.brightness=tk.DoubleVar(value=1.0); self.contrast=tk.DoubleVar(value=1.0); self.color=tk.DoubleVar(value=1.0); self.sharpness=tk.DoubleVar(value=1.0); self.blur=tk.IntVar(value=0); self.rotation=tk.IntVar(value=0)
        self.gamma=tk.DoubleVar(value=1.0); self.temperature=tk.IntVar(value=0); self.vignette=tk.IntVar(value=0); self.denoise=tk.IntVar(value=0); self.curve_preset=tk.StringVar(value='Linear'); self.photo_layers=[]; self.clone_edits=[]; self.timeline_clips=[]; self.timeline_project_name=tk.StringVar(value='Untitled timeline'); self.timeline_brightness=tk.DoubleVar(value=0.0); self.timeline_contrast=tk.DoubleVar(value=1.0); self.timeline_saturation=tk.DoubleVar(value=1.0)
        self.status=tk.StringVar(value='Open a folder to get started. Originals are protected by default.')
        self._style(); self._build(); self._load_preferences(); self._apply_theme(self.theme_name); self._restore_pending_jobs(); self._start_worker(); self.root.after(700,self._poll_queue); self.root.protocol('WM_DELETE_WINDOW',self.close)

    def _style(self):
        s=ttk.Style()
        s.theme_use('clam')
        s.configure('Treeview', background=PANEL, foreground=TEXT, fieldbackground=PANEL,
                    rowheight=32, borderwidth=0, font=('Segoe UI', 10))
        s.map('Treeview', background=[('selected', '#174b75')], foreground=[('selected', '#ffffff')])
        s.configure('Treeview.Heading', background=PANEL2, foreground=TEXT,
                    font=('Segoe UI', 9, 'bold'), padding=(10, 9), relief='flat')
        s.configure('TCombobox', fieldbackground=PANEL2, background=PANEL2,
                    foreground=TEXT, arrowcolor=TEXT, padding=6)
        s.map('TCombobox', fieldbackground=[('readonly', PANEL2)],
              foreground=[('readonly', TEXT)])
        s.layout('Hidden.TNotebook.Tab', [])
        s.configure('Hidden.TNotebook', background=BG, borderwidth=0, tabmargins=0)
    def _btn(self,parent,label,cmd,primary=False):
        base = ACCENT if primary else '#303946'
        hover = '#4bb0ff' if primary else '#3b4655'
        button = tk.Button(parent, text=label, command=cmd, bg=base, fg='white',
                           activebackground=hover, activeforeground='white',
                           relief='flat', padx=13, pady=8, cursor='hand2',
                           font=('Segoe UI', 9, 'bold'), bd=0,
                           highlightthickness=0, takefocus=True)
        button._base_bg = base
        button._hover_bg = hover
        button.bind('<Enter>', lambda e, b=button: self._animate_button(b, True))
        button.bind('<Leave>', lambda e, b=button: self._animate_button(b, False))
        return button

    def _animate_button(self, button, entering):
        # Short stepped color transition; no external animation dependency.
        if not button.winfo_exists():
            return
        start = button.cget('bg')
        end = button._hover_bg if entering else button._base_bg
        try:
            a = tuple(int(start[i:i+2], 16) for i in (1, 3, 5))
            b = tuple(int(end[i:i+2], 16) for i in (1, 3, 5))
            for step in range(1, 5):
                color = '#%02x%02x%02x' % tuple(round(a[j] + (b[j]-a[j])*step/4) for j in range(3))
                self.root.after((step-1)*12, lambda c=color, w=button: w.configure(bg=c) if w.winfo_exists() else None)
        except (tk.TclError, ValueError):
            try: button.configure(bg=end)
            except tk.TclError: pass

    def _nav_to(self, frame, button):
        self.nb.select(frame)
        for item in self.nav_buttons:
            item.configure(bg='#202833', fg='#aeb9c7')
        button.configure(bg='#263e57', fg='#ffffff')
        self.active_nav = button

    def _label(self,parent,text,**kw):
        return tk.Label(parent,text=text,bg=kw.pop('bg',PANEL),fg=kw.pop('fg',TEXT),
                        font=kw.pop('font',('Segoe UI',10)),**kw)
    def _build(self):
        # Compact product header
        header = tk.Frame(self.root, bg='#171c23', padx=22, pady=12)
        header.pack(fill='x')
        brand = tk.Frame(header, bg='#171c23')
        brand.pack(side='left')
        self._label(brand, 'VENDETTAEDITOR', bg='#171c23', fg='#ffffff',
                    font=('Segoe UI', 16, 'bold')).pack(anchor='w')
        self._label(brand, 'MEDIA WORKSTATION', bg='#171c23', fg='#8794a4',
                    font=('Segoe UI', 8, 'bold')).pack(anchor='w', pady=(1, 0))
        actions = tk.Frame(header, bg='#171c23')
        actions.pack(side='right')
        self._btn(actions, 'Open folder', self.open_folder, True).pack(side='left', padx=4)
        self._btn(actions, 'Output location', self.choose_output).pack(side='left', padx=4)
        self._btn(actions, 'Refresh library', self.scan).pack(side='left', padx=4)

        shell = tk.Frame(self.root, bg=BG)
        shell.pack(fill='both', expand=True)
        sidebar = tk.Frame(shell, bg='#171c23', width=204, padx=12, pady=16)
        sidebar.pack(side='left', fill='y')
        sidebar.pack_propagate(False)
        self._label(sidebar, 'WORKSPACE', bg='#171c23', fg='#778597',
                    font=('Segoe UI', 8, 'bold')).pack(anchor='w', padx=8, pady=(2, 12))

        self.nb = ttk.Notebook(shell, style='Hidden.TNotebook')
        self.nb.pack(side='left', fill='both', expand=True, padx=(0, 12), pady=12)
        self.dashboard = tk.Frame(self.nb, bg=BG)
        self.library = tk.Frame(self.nb, bg=BG)
        self.editor = tk.Frame(self.nb, bg=BG)
        self.video_studio = tk.Frame(self.nb, bg=BG)
        self.tools = tk.Frame(self.nb, bg=BG)
        self.queue_tab = tk.Frame(self.nb, bg=BG)
        self.settings = tk.Frame(self.nb, bg=BG)
        sections = [
            (self.dashboard, 'Dashboard', '▦'),
            (self.library, 'Media Library', '▤'),
            (self.video_studio, 'Video Studio', '▶'),
            (self.editor, 'Photo Studio', '◈'),
            (self.tools, 'Media Tools', '⌘'),
            (self.queue_tab, 'Tasks & Exports', '☷'),
            (self.settings, 'Settings', '⚙'),
        ]
        self.nav_buttons = []
        for frame, label, glyph in sections:
            self.nb.add(frame, text=label)
            b = tk.Button(sidebar, text=f'  {glyph}    {label}', anchor='w',
                          command=lambda f=frame: self._nav_to(f, self.nav_lookup[f]),
                          bg='#202833', fg='#aeb9c7', activebackground='#263e57',
                          activeforeground='white', relief='flat', bd=0,
                          padx=10, pady=12, cursor='hand2',
                          font=('Segoe UI', 10, 'bold'))
            b.pack(fill='x', pady=3)
            b.bind('<Enter>', lambda e, w=b: w.configure(bg='#293746') if w != self.active_nav else None)
            b.bind('<Leave>', lambda e, w=b: w.configure(bg='#202833') if w != self.active_nav else None)
            self.nav_buttons.append(b)
            if not hasattr(self, 'nav_lookup'): self.nav_lookup = {}
            self.nav_lookup[frame] = b
        self.active_nav = self.nav_buttons[0]
        self.active_nav.configure(bg='#263e57', fg='white')

        sidebar_bottom = tk.Frame(sidebar, bg='#171c23')
        sidebar_bottom.pack(side='bottom', fill='x', pady=(12, 0))
        self._label(sidebar_bottom, 'ORIGINALS PROTECTED', bg='#171c23',
                    fg='#70d6ae', font=('Segoe UI', 8, 'bold')).pack(anchor='w', padx=8)
        self._label(sidebar_bottom, f'Version {APP_VERSION}', bg='#171c23',
                    fg='#778597', font=('Segoe UI', 8)).pack(anchor='w', padx=8, pady=(4, 0))

        self._build_dashboard()
        self._build_library()
        self._build_editor()
        self._build_video_studio()
        self._build_tools()
        self._build_queue()
        self._build_settings()

        footer = tk.Frame(self.root, bg='#171c23', padx=16, pady=8)
        footer.pack(fill='x')
        self._label(footer, '●', bg='#171c23', fg='#54d6a1').pack(side='left')
        tk.Label(footer, textvariable=self.status, bg='#171c23', fg='#c5d0dc',
                 anchor='w', font=('Segoe UI', 9)).pack(side='left', fill='x', expand=True, padx=8)
        self.stats = self._label(footer, '0 files  ·  Queue 0', bg='#171c23',
                                 fg='#9ba8b7', font=('Segoe UI', 9))
        self.stats.pack(side='right')
    def _build_dashboard(self):
        outer=tk.Frame(self.dashboard,bg=BG,padx=20,pady=18); outer.pack(fill='both',expand=True)
        self._label(outer,'Your media at a glance',bg=BG,font=('Segoe UI',18,'bold')).pack(anchor='w')
        self._label(outer,'Scan your folders, understand which files need attention, and choose exactly what you want to do.',bg=BG,fg=MUTED).pack(anchor='w',pady=(4,16))
        cards=tk.Frame(outer,bg=BG); cards.pack(fill='x')
        self.dashboard_values={}
        for i,(key,title) in enumerate([('videos','Videos'),('photos','Photos'),('ready','Ready to keep'),('compress','Can be compressed'),('review','Needs review'),('unanalyzed','Not analyzed yet'),('size','Library size')]):
            card=tk.Frame(cards,bg=PANEL,padx=16,pady=14); card.grid(row=i//4,column=i%4,sticky='nsew',padx=5,pady=5)
            self._label(card,title,bg=PANEL,fg=MUTED).pack(anchor='w')
            var=tk.StringVar(value='—'); self.dashboard_values[key]=var
            tk.Label(card,textvariable=var,bg=PANEL,fg='white',font=('Segoe UI',22,'bold')).pack(anchor='w',pady=(6,0))
        for c in range(4): cards.columnconfigure(c,weight=1)
        actions=tk.Frame(outer,bg=BG); actions.pack(fill='x',pady=18)
        self._btn(actions,'Open Media Folder',self.open_folder,True).pack(side='left',padx=4)
        self._btn(actions,'Analyze Library',self.analyze_library).pack(side='left',padx=4)
        self._btn(actions,'Queue Recommended Compression',self.queue_recommended).pack(side='left',padx=4)
        self.analysis_status=tk.StringVar(value='Open a folder and scan it to begin.')
        tk.Label(outer,textvariable=self.analysis_status,bg=BG,fg='#9ba8b7',anchor='w').pack(fill='x',pady=(4,0))
        self._label(outer,'How recommendations work',bg=BG,font=('Segoe UI',11,'bold')).pack(anchor='w',pady=(22,5))
        self._label(outer,'VendettaEditor checks file metadata, codec, bitrate, dimensions, duration and file size. It does not claim to judge visual quality perfectly. Files with uncertain metadata are sent to Review rather than automatically re-encoded.',bg=BG,fg=MUTED,wraplength=1050,justify='left').pack(anchor='w')
        self.update_dashboard()

    def _build_library(self):
        intro=tk.Frame(self.library,bg=BG,padx=18,pady=14); intro.pack(fill='x')
        self._label(intro,'Media Library',bg=BG,font=('Segoe UI',17,'bold')).pack(anchor='w')
        self._label(intro,'Browse your files, preview details, organize categories and send videos to compression.',bg=BG,fg=MUTED).pack(anchor='w',pady=(3,0))
        bar=tk.Frame(self.library,bg=BG,padx=16,pady=8); bar.pack(fill='x')
        tk.Entry(bar,textvariable=self.search_var,bg=PANEL2,fg=TEXT,insertbackground='white',relief='flat',width=28).pack(side='left',ipady=7,padx=3); self.search_var.trace_add('write',lambda *_:self.refresh_list())
        cb=ttk.Combobox(bar,textvariable=self.filter_var,values=['All media','Photos','Videos','Uncategorized','Large files (>100 MB)'],state='readonly',width=20); cb.pack(side='left',padx=5); cb.bind('<<ComboboxSelected>>',lambda e:self.refresh_list())
        self._btn(bar,'＋ Category',self.add_category).pack(side='left',padx=3); self._btn(bar,'Tag selected',self.tag_selected).pack(side='left',padx=3); self._btn(bar,'Open in Explorer',self.reveal_selected).pack(side='left',padx=3); self._btn(bar,'Queue compression',self.queue_selected,True).pack(side='right',padx=3)
        body=tk.PanedWindow(self.library,orient='horizontal',bg=BG,sashwidth=5); body.pack(fill='both',expand=True,padx=8,pady=4)
        left=tk.Frame(body,bg=PANEL); body.add(left,minsize=500); right=tk.Frame(body,bg=PANEL); body.add(right,minsize=260)
        cols=('name','type','size','dimensions','category','status'); self.tree=ttk.Treeview(left,columns=cols,show='headings',selectmode='extended')
        for c,t,w in [('name','File name',230),('type','Type',65),('size','Size',85),('dimensions','Resolution',105),('category','Category',115),('status','Status',90)]: self.tree.heading(c,text=t); self.tree.column(c,width=w,anchor='w' if c in ('name','category') else 'center')
        sy=ttk.Scrollbar(left,orient='vertical',command=self.tree.yview); self.tree.configure(yscrollcommand=sy.set); self.tree.pack(side='left',fill='both',expand=True); sy.pack(side='right',fill='y'); self.tree.bind('<<TreeviewSelect>>',self.select_file); self.tree.bind('<Double-1>',lambda e:self.reveal_selected())
        self.preview=self._label(right,'Select a media file',bg='#080a0d',fg=MUTED); self.preview.pack(fill='both',expand=True,padx=8,pady=8); self.meta=self._label(right,'Metadata will appear here',bg=PANEL,fg=MUTED,justify='left',anchor='nw'); self.meta.pack(fill='x',padx=10,pady=8)

    def _build_editor(self):
        intro=tk.Frame(self.editor,bg=BG,padx=18,pady=12); intro.pack(fill='x')
        self._label(intro,'Photo Studio',bg=BG,font=('Segoe UI',17,'bold')).pack(anchor='w')
        self._label(intro,'Make clean adjustments, compare your changes and export a new copy. Your original photo is never changed.',bg=BG,fg=MUTED).pack(anchor='w',pady=(3,0))
        workspace=tk.Frame(self.editor,bg=BG); workspace.pack(fill='both',expand=True,padx=10,pady=(0,10))
        left=tk.Frame(workspace,bg=PANEL,padx=14,pady=14); left.pack(side='left',fill='y',padx=(0,10))
        right=tk.Frame(workspace,bg='#080a0d'); right.pack(side='left',fill='both',expand=True)
        self.editor_preview=self._label(right,'Choose a photo from Library',bg='#080a0d',fg=MUTED); self.editor_preview.pack(fill='both',expand=True)
        self._label(left,'PHOTO ADJUSTMENTS',font=('Segoe UI',11,'bold')).pack(anchor='w',pady=(0,12))
        for title,var,frm,to,res in [('Brightness',self.brightness,.2,2.5,.05),('Contrast',self.contrast,.2,2.5,.05),('Saturation',self.color,0,2.5,.05),('Sharpness',self.sharpness,0,3,.1),('Blur radius',self.blur,0,30,1)]:
            self._label(left,title,fg=MUTED).pack(anchor='w'); tk.Scale(left,variable=var,from_=frm,to=to,resolution=res,orient='horizontal',length=245,bg=PANEL,fg=TEXT,troughcolor='#394555',highlightthickness=0,command=lambda *_:self.update_editor()).pack(fill='x')
        self._label(left,'Rotation',fg=MUTED).pack(anchor='w',pady=(8,0)); ttk.Combobox(left,textvariable=self.rotation,values=[0,90,180,270],state='readonly',width=8).pack(anchor='w'); self.rotation.trace_add('write',lambda *_:self.update_editor())
        self._label(left,'Crop ratio',fg=MUTED).pack(anchor='w',pady=(8,0)); ttk.Combobox(left,textvariable=self.crop_ratio,values=['Original','1:1','4:5','3:2','16:9'],state='readonly',width=10).pack(anchor='w'); self.crop_ratio.trace_add('write',lambda *_:self.update_editor())
        self.photo_export_format=tk.StringVar(value='JPEG')
        self._label(left,'Export format',fg=MUTED).pack(anchor='w',pady=(8,0)); ttk.Combobox(left,textvariable=self.photo_export_format,values=['JPEG','PNG','WEBP'],state='readonly',width=10).pack(anchor='w')
        self._label(left,'Tone curve preset',fg=MUTED).pack(anchor='w',pady=(8,0)); ttk.Combobox(left,textvariable=self.curve_preset,values=['Linear','S-Curve','High Contrast','Matte Fade','Lifted Shadows'],state='readonly',width=16).pack(anchor='w')
        for title,var,frm,to,res in [('Gamma',self.gamma,.5,1.8,.05),('Temperature',self.temperature,-50,50,1),('Vignette',self.vignette,0,100,1),('Denoise',self.denoise,0,10,1)]:
            self._label(left,title,fg=MUTED).pack(anchor='w'); tk.Scale(left,variable=var,from_=frm,to=to,resolution=res,orient='horizontal',length=245,bg=PANEL,fg=TEXT,troughcolor='#394555',highlightthickness=0,command=lambda *_:self.update_editor()).pack(fill='x')
        self._btn(left,'Add image layer (PNG)',self.add_photo_layer).pack(fill='x',pady=3); self._btn(left,'Clone / healing retouch',self.add_clone_edit).pack(fill='x',pady=3)
        self._btn(left,'Before / After',self.toggle_before).pack(fill='x',pady=(12,3)); self._btn(left,'Import & apply .cube LUT',self.import_lut).pack(fill='x',pady=3); self._btn(left,'Export edited copy',self.export_edited,True).pack(fill='x',pady=3); self._btn(left,'Reset adjustments',self.reset_editor).pack(fill='x',pady=3)
        self.before_mode=False; self._label(left,'Non-destructive preview. Export creates a new copy; the source photo stays untouched.',fg=MUTED,wraplength=245,justify='left').pack(anchor='w',pady=10)

    def _build_video_studio(self):
        panel=tk.Frame(self.video_studio,bg=PANEL,padx=16,pady=14); panel.pack(fill='both',expand=True,padx=12,pady=12)
        self._label(panel,'Video Studio',bg=PANEL,font=('Segoe UI',17,'bold')).pack(anchor='w')
        self._label(panel,'Arrange video clips, add overlays, mix audio and export your finished sequence. Add clips to a track, then use the controls below to adjust and render your project.',bg=PANEL,fg=MUTED,wraplength=1100,justify='left').pack(anchor='w',pady=(5,10))
        self.video_source_var=tk.StringVar(value='No video selected')
        top=tk.Frame(panel,bg=PANEL); top.pack(fill='x',pady=4)
        self._btn(top,'Use selected Library video',self.load_video_for_trim).pack(side='left',padx=3)
        self._btn(top,'Add clips to timeline',self.add_timeline_clips,True).pack(side='left',padx=3)
        self._btn(top,'Remove selected',self.remove_timeline_clip).pack(side='left',padx=3)
        self._btn(top,'Move up',lambda:self.move_timeline_clip(-1)).pack(side='left',padx=3)
        self._btn(top,'Move down',lambda:self.move_timeline_clip(1)).pack(side='left',padx=3)
        self._btn(top,'Save project',self.save_timeline_project).pack(side='left',padx=3)
        self._btn(top,'Open project',self.open_timeline_project).pack(side='left',padx=3)
        self.timeline_tree=ttk.Treeview(panel,columns=('track','clip','duration'),show='headings',height=9)
        for c,t,w in [('track','Track',100),('clip','Clip',760),('duration','Duration',120)]: self.timeline_tree.heading(c,text=t); self.timeline_tree.column(c,width=w)
        self.timeline_tree.pack(fill='both',expand=True,pady=6)
        self._label(panel,'Track guide: V1 = main video · V2 = overlay · A1/A2 = audio. Clips play in order within each track.',bg=PANEL,fg=MUTED).pack(anchor='w')
        trans=tk.Frame(panel,bg=PANEL); trans.pack(anchor='w',pady=4); self._label(trans,'V1 clip transition',bg=PANEL).pack(side='left'); self.timeline_transition=tk.StringVar(value='Fade'); ttk.Combobox(trans,textvariable=self.timeline_transition,values=['None','Fade','Wipe Left','Dissolve'],state='readonly',width=14).pack(side='left',padx=8); self._label(trans,'Transition duration: 0.5 seconds',bg=PANEL,fg=MUTED).pack(side='left')
        grade=tk.Frame(panel,bg=PANEL); grade.pack(anchor='w',pady=4)
        for label,var,lo,hi,res in [('Video brightness',self.timeline_brightness,-0.5,0.5,0.05),('Contrast',self.timeline_contrast,0.5,2.0,0.05),('Saturation',self.timeline_saturation,0.0,2.0,0.05)]:
            self._label(grade,label,bg=PANEL).pack(side='left',padx=(6,2)); tk.Scale(grade,variable=var,from_=lo,to=hi,resolution=res,orient='horizontal',length=130,bg=PANEL,fg=TEXT,troughcolor='#394555',highlightthickness=0).pack(side='left',padx=(0,6))
        row=tk.Frame(panel,bg=PANEL); row.pack(anchor='w',pady=8)
        self._label(row,'Trim start (seconds)',bg=PANEL).pack(side='left'); self.trim_start_var=tk.StringVar(value='0'); tk.Entry(row,textvariable=self.trim_start_var,width=8,bg=PANEL2,fg=TEXT).pack(side='left',padx=5)
        self._label(row,'End (seconds)',bg=PANEL).pack(side='left'); self.trim_end_var=tk.StringVar(value=''); tk.Entry(row,textvariable=self.trim_end_var,width=8,bg=PANEL2,fg=TEXT).pack(side='left',padx=5)
        self.video_rotation=tk.StringVar(value='0°'); self.video_crop_ratio=tk.StringVar(value='Original'); self.video_speed=tk.StringVar(value='1.0x'); self.video_audio=tk.StringVar(value='Keep audio')
        for label,var,values,width in [('Rotate',self.video_rotation,['0°','90°','180°','270°'],7),('Crop',self.video_crop_ratio,['Original','1:1','4:5','3:2','16:9'],9),('Speed',self.video_speed,['0.5x','0.75x','1.0x','1.25x','1.5x','2.0x'],8),('Audio',self.video_audio,['Keep audio','Mute'],10)]:
            self._label(row,label,bg=PANEL).pack(side='left',padx=(7,3)); ttk.Combobox(row,textvariable=var,values=values,state='readonly',width=width).pack(side='left')
        self._btn(panel,'Export selected video trim',self.trim_video,True).pack(anchor='w',pady=4)
        self._btn(panel,'Render multi-track timeline to MP4',self.export_timeline,True).pack(anchor='w',pady=4)
        self.video_trim_status=tk.StringVar(value='Timeline projects can be saved and reopened. Rendering requires FFmpeg and FFprobe.')
        tk.Label(panel,textvariable=self.video_trim_status,bg=PANEL,fg=MUTED,anchor='w',wraplength=1100).pack(fill='x',pady=6)

    def _build_tools(self):
        grid=tk.Frame(self.tools,bg=BG,padx=15,pady=15); grid.pack(fill='both',expand=True)
        actions=[('Smart media analyzer','Classify files as Ready, Compress or Review',self.analyze_library),('Find exact duplicates','Find files with identical SHA-256 hashes',self.find_duplicates),('Perceptual photo duplicates','Find visually similar photos (optional OpenCV)',self.find_visual_duplicates),('Smart batch rename','Preview-friendly metadata naming templates',self.batch_rename),('Contact sheet','Create a thumbnail sheet from photos',self.contact_sheet),('Metadata report','Export file metadata to CSV',self.metadata_report),('Storage analyzer','Summarize file sizes by extension',self.storage_report),('Compare folders','Compare file names and sizes in two folders',self.compare_folders),('Restore backups','Restore originals from VendettaEditor backups',self.restore_backup)]
        for i,(title,desc,fn) in enumerate(actions):
            card=tk.Frame(grid,bg=PANEL,padx=14,pady=12); card.grid(row=i//3,column=i%3,sticky='nsew',padx=6,pady=6); self._label(card,title,font=('Segoe UI',11,'bold')).pack(anchor='w'); self._label(card,desc,fg=MUTED,wraplength=260,justify='left').pack(anchor='w',pady=7); self._btn(card,'Run',fn).pack(anchor='w')
        for c in range(3): grid.columnconfigure(c,weight=1)
        for r in range(3): grid.rowconfigure(r,weight=1)

    def _build_queue(self):
        bar=tk.Frame(self.queue_tab,bg=BG,padx=8,pady=8); bar.pack(fill='x'); self._btn(bar,'Retry failed jobs',self.retry_failed).pack(side='left',padx=3); self._btn(bar,'Clear completed history',self.clear_history).pack(side='left',padx=3)
        self.jobs_tree=ttk.Treeview(self.queue_tab,columns=('file','task','state','result'),show='headings');
        for c,t,w in [('file','File',350),('task','Task',150),('state','Status',130),('result','Details',500)]: self.jobs_tree.heading(c,text=t); self.jobs_tree.column(c,width=w)
        self.jobs_tree.pack(fill='both',expand=True,padx=8,pady=8)

    def _build_settings(self):
        panel=tk.Frame(self.settings,bg=PANEL,padx=20,pady=20); panel.pack(anchor='nw',fill='x',padx=10,pady=10)
        self._label(panel,'Export and file safety',font=('Segoe UI',14,'bold')).pack(anchor='w',pady=(0,10))
        row=tk.Frame(panel,bg=PANEL); row.pack(fill='x',pady=4); self._label(row,'Photo JPEG quality',bg=PANEL).pack(side='left'); tk.Scale(row,variable=self.quality,from_=40,to=100,orient='horizontal',length=260,bg=PANEL,fg=TEXT,troughcolor='#394555',highlightthickness=0).pack(side='left',padx=10)
        row=tk.Frame(panel,bg=PANEL); row.pack(fill='x',pady=4); self._label(row,'Video CRF (lower = higher quality)',bg=PANEL).pack(side='left'); tk.Scale(row,variable=self.video_crf,from_=16,to=35,orient='horizontal',length=260,bg=PANEL,fg=TEXT,troughcolor='#394555',highlightthickness=0).pack(side='left',padx=10)
        row=tk.Frame(panel,bg=PANEL); row.pack(fill='x',pady=4); self._label(row,'Maximum video dimension',bg=PANEL).pack(side='left'); ttk.Combobox(row,textvariable=self.max_dimension,values=[720,1080,1440,1920,2560,3840],state='readonly',width=10).pack(side='left',padx=10)
        row=tk.Frame(panel,bg=PANEL); row.pack(fill='x',pady=4); self._label(row,'Video encoder',bg=PANEL).pack(side='left'); ttk.Combobox(row,textvariable=self.video_codec,values=['libx264','libx265'],state='readonly',width=12).pack(side='left',padx=10)
        tk.Checkbutton(panel,text='Save outputs beside the original file (preserve the exact folder structure)',variable=self.same_folder,bg=PANEL,fg='#7bdcb5',selectcolor=PANEL,activebackground=PANEL).pack(anchor='w',pady=(10,4))
        tk.Checkbutton(panel,text='Replace originals after successful verified export (creates backup first)',variable=self.replace_original,bg=PANEL,fg='#ffcf78',selectcolor=PANEL,activebackground=PANEL).pack(anchor='w',pady=4)
        row=tk.Frame(panel,bg=PANEL); row.pack(fill='x',pady=4); self._label(row,'Minimum storage saving to keep a compressed result (%)',bg=PANEL).pack(side='left'); tk.Spinbox(row,from_=0,to=30,textvariable=self.min_savings,width=5,bg=PANEL2,fg=TEXT).pack(side='left',padx=10)
        self._label(panel,'APP APPEARANCE',font=('Segoe UI',12,'bold')).pack(anchor='w',pady=(22,8))
        self._label(panel,'Choose an accent theme. Your selection is saved for the next launch.',fg=MUTED).pack(anchor='w')
        theme_row=tk.Frame(panel,bg=PANEL); theme_row.pack(anchor='w',pady=8)
        self.theme_combo=ttk.Combobox(theme_row,textvariable=self.theme_var,values=list(THEMES.keys()),state='readonly',width=18); self.theme_combo.pack(side='left',padx=(0,8)); self.theme_combo.bind('<<ComboboxSelected>>',lambda e:self.change_theme())
        self._btn(theme_row,'Apply theme',self.change_theme,True).pack(side='left')
        self._label(panel,'Safe defaults: originals stay untouched. If a separate output folder is selected, relative subfolders are mirrored there.',fg=MUTED).pack(anchor='w')
        self._label(panel,'Requirements: Python 3.10+, Pillow, OpenCV (optional), FFmpeg + FFprobe for video. See README.txt.',fg=MUTED).pack(anchor='w',pady=15)

        support=tk.Frame(self.settings,bg=PANEL,padx=20,pady=18)
        support.pack(anchor='nw',fill='x',padx=10,pady=(0,10))
        self._label(support,'System health & support',font=('Segoe UI',14,'bold')).pack(anchor='w')
        self._label(support,'Check the tools VendettaEditor needs and create a support report if something is not working.',fg=MUTED).pack(anchor='w',pady=(4,12))
        actions=tk.Frame(support,bg=PANEL); actions.pack(anchor='w')
        self._btn(actions,'Run system check',self.run_system_check,True).pack(side='left',padx=(0,8))
        self._btn(actions,'Export support report',self.export_support_report).pack(side='left')
        self._label(support,'Support reports include app/runtime checks only. They do not include your media files, thumbnails, library contents or file names.',fg=MUTED,wraplength=1000,justify='left').pack(anchor='w',pady=(12,0))

    def _diagnostic_report_text(self):
        checks = collect_system_diagnostics(os.path.dirname(self.db_path))
        try:
            with self._db_connect() as db:
                integrity = db.execute('PRAGMA integrity_check').fetchone()[0]
            checks.append({'name': 'Library database integrity', 'status': 'PASS' if integrity == 'ok' else 'FAIL', 'detail': integrity})
        except Exception as exc:
            checks.append({'name': 'Library database integrity', 'status': 'FAIL', 'detail': type(exc).__name__})
        lines = [f'{APP_NAME} {APP_VERSION} — System Health Report',
                 f'Generated: {datetime.now().astimezone().isoformat(timespec="seconds")}',
                 '', 'CHECK RESULTS']
        for item in checks:
            lines.append(f"[{item['status']}] {item['name']}: {item['detail']}")
        lines.extend(['', 'PRIVACY', 'This report does not include media files, thumbnails, library rows, file names, or file contents.'])
        return '\n'.join(lines), checks

    def run_system_check(self):
        report, checks = self._diagnostic_report_text()
        failed = sum(item['status'] == 'FAIL' for item in checks)
        warned = sum(item['status'] == 'WARN' for item in checks)
        self._show_text_report('VendettaEditor system check', report)
        self.status.set(f'System check complete: {failed} issue(s), {warned} warning(s).')

    def export_support_report(self):
        dest = filedialog.asksaveasfilename(title='Save support report', defaultextension='.zip',
            filetypes=[('ZIP support report', '*.zip')], initialfile='VendettaEditor-support-report.zip')
        if not dest:
            return
        try:
            report, _ = self._diagnostic_report_text()
            with zipfile.ZipFile(dest, 'w', compression=zipfile.ZIP_DEFLATED) as archive:
                archive.writestr('system-diagnostics.txt', report)
                archive.writestr('README.txt', 'VendettaEditor support report\n\nThis archive contains local application/runtime diagnostics only. It does not contain your media files, thumbnails, library records, file names or file contents. Review system-diagnostics.txt before sharing it.')
            self.status.set('Support report exported: ' + dest)
            messagebox.showinfo('Support report created', 'Your diagnostic report was saved. Review it before sending it to anyone.')
        except Exception as exc:
            messagebox.showerror('Could not export report', str(exc))

    def _preferences_path(self):
        return os.path.join(os.path.dirname(self.db_path), 'preferences.json')

    def _load_preferences(self):
        try:
            with open(self._preferences_path(), 'r', encoding='utf-8') as f:
                data=json.load(f)
            name=data.get('theme', 'Dark')
            if name in THEMES:
                self.theme_name=name
                self.theme_var.set(name)
        except (OSError, ValueError, TypeError):
            pass

    def _save_preferences(self):
        try:
            with open(self._preferences_path(), 'w', encoding='utf-8') as f:
                json.dump({'theme':self.theme_name}, f, indent=2)
        except OSError as e:
            self.status.set('Could not save preferences: '+str(e))

    def change_theme(self):
        name=self.theme_var.get()
        if name not in THEMES:
            return
        self.theme_name=name
        self._apply_theme(name)
        self._save_preferences()
        self.status.set(f'{name} theme applied and saved.')

    def _apply_theme(self, name):
        palette=THEMES.get(name, THEMES['Dark'])
        previous=THEMES.get(getattr(self, '_applied_theme', 'Dark'), THEMES['Dark'])
        mapping={
            BG:palette['bg'], PANEL:palette['panel'], PANEL2:palette['panel2'],
            TEXT:palette['text'], MUTED:palette['muted'], ACCENT:palette['accent'],
            '#171c23':palette['panel'], '#080a0d':palette['preview'],
            '#303946':palette['button'], '#257fc4':palette['accent_hover'],
            '#394555':palette['track'], '#174b75':palette['selected'],
            '#ffffff':palette['text'], '#c5d0dc':palette['text'],
            previous['bg']:palette['bg'], previous['panel']:palette['panel'],
            previous['panel2']:palette['panel2'], previous['text']:palette['text'],
            previous['muted']:palette['muted'], previous['accent']:palette['accent'],
            previous['button']:palette['button'], previous['track']:palette['track'],
            previous['selected']:palette['selected'], previous['preview']:palette['preview'],
        }
        def walk(widget):
            try:
                options=widget.configure()
                for key in ('bg','background','fg','foreground','activebackground','selectcolor','troughcolor','insertbackground'):
                    if key not in options:
                        continue
                    try:
                        old=widget.cget(key)
                        if old in mapping:
                            widget.configure(**{key:mapping[old]})
                        if key == 'fg' and widget.winfo_class() == 'Button':
                            try:
                                old_bg=widget.cget('bg')
                                widget.configure(fg='#ffffff' if old_bg == palette['accent'] else palette['text'])
                            except tk.TclError:
                                pass
                    except (tk.TclError, TypeError):
                        pass
            except tk.TclError:
                pass
            for child in widget.winfo_children():
                walk(child)
        try:
            self.root.configure(bg=palette['bg'])
            walk(self.root)
            # Keep hover colors synchronized when the user changes accent themes.
            def refresh_hover(widget):
                if isinstance(widget, tk.Button) and hasattr(widget, '_base_bg'):
                    widget._base_bg = widget.cget('bg')
                    widget._hover_bg = palette['accent_hover'] if widget._base_bg == palette['accent'] else palette['button']
                for child in widget.winfo_children():
                    refresh_hover(child)
            refresh_hover(self.root)
            style=ttk.Style()
            style.theme_use('clam')
            style.configure('Treeview',background=palette['panel'],foreground=palette['text'],fieldbackground=palette['panel'],rowheight=29,borderwidth=0)
            style.map('Treeview',background=[('selected',palette['selected'])],foreground=[('selected','#ffffff')])
            style.configure('Treeview.Heading',background=palette['panel2'],foreground=palette['text'],font=('Segoe UI',9,'bold'),relief='flat')
            style.map('Treeview.Heading',background=[('active',palette['selected'])])
            style.configure('TNotebook',background=palette['bg'],borderwidth=0)
            style.configure('TNotebook.Tab',background=palette['panel2'],foreground=palette['text'],padding=(15,8))
            style.map('TNotebook.Tab',background=[('selected',palette['selected'])],foreground=[('selected','#ffffff')])
            style.configure('TCombobox',fieldbackground=palette['panel2'],background=palette['panel2'],foreground=palette['text'],arrowcolor=palette['text'])
            style.map('TCombobox',fieldbackground=[('readonly',palette['panel2'])],foreground=[('readonly',palette['text'])])
            self._applied_theme=name
        except tk.TclError:
            pass

    def _database_path(self):
        """Store the persistent media index in the user's local application data."""
        if sys.platform == 'win32':
            base = os.environ.get('LOCALAPPDATA') or os.path.expanduser('~')
        elif sys.platform == 'darwin':
            base = os.path.join(os.path.expanduser('~'), 'Library', 'Application Support')
        else:
            base = os.environ.get('XDG_DATA_HOME') or os.path.join(os.path.expanduser('~'), '.local', 'share')
        folder = os.path.join(base, 'VendettaEditor')
        os.makedirs(folder, exist_ok=True)
        return os.path.join(folder, 'library.sqlite3')

    def _db_connect(self):
        conn = sqlite3.connect(self.db_path, timeout=30)
        conn.execute('PRAGMA journal_mode=WAL')
        conn.execute('PRAGMA synchronous=NORMAL')
        return conn

    def _init_database(self):
        with self._db_connect() as db:
            db.execute("""CREATE TABLE IF NOT EXISTS media (
                root TEXT NOT NULL, path TEXT NOT NULL, name TEXT NOT NULL,
                ext TEXT NOT NULL, size INTEGER NOT NULL, mtime REAL NOT NULL,
                category TEXT NOT NULL DEFAULT '', status TEXT NOT NULL DEFAULT 'Unanalyzed',
                PRIMARY KEY(root, path))""")
            db.execute('CREATE INDEX IF NOT EXISTS idx_media_root_name ON media(root, name)')
            db.execute('''CREATE TABLE IF NOT EXISTS jobs (
                id INTEGER PRIMARY KEY AUTOINCREMENT, path TEXT NOT NULL, task TEXT NOT NULL,
                settings_json TEXT NOT NULL, state TEXT NOT NULL, details TEXT NOT NULL DEFAULT '',
                created_at TEXT NOT NULL, updated_at TEXT NOT NULL)''')
            db.execute('CREATE INDEX IF NOT EXISTS idx_jobs_state ON jobs(state, id)')
            db.execute('CREATE TABLE IF NOT EXISTS analysis_cache (path TEXT PRIMARY KEY, size INTEGER, mtime REAL, status TEXT, reason TEXT, analyzed_at TEXT)')
            db.execute("UPDATE media SET status='Unanalyzed' WHERE status='Ready' AND path NOT IN (SELECT path FROM analysis_cache)")

    def _load_cached_index(self, folder):
        root = os.path.normcase(os.path.abspath(folder))
        try:
            with self._db_connect() as db:
                rows = db.execute('SELECT path,name,ext,size,mtime,category,status FROM media WHERE root=? ORDER BY name COLLATE NOCASE', (root,)).fetchall()
            self.files = [dict(path=r[0], name=r[1], ext=r[2], size=r[3], mtime=r[4], category=r[5], status=r[6]) for r in rows]
            if self.files:
                self.refresh_list()
                self.status.set(f'Loaded {len(self.files):,} cached files. Checking folder for changes…')
        except sqlite3.Error as e:
            self.status.set(f'Could not load cached library: {e}')

    def open_folder(self):
        folder=filedialog.askdirectory(title='Choose media folder')
        if folder:
            self.root_dir=folder
            self.output_dir=os.path.join(folder,'VendettaEditor_Exports')
            self._load_cached_index(folder)
            self.scan()
    def choose_output(self):
        folder=filedialog.askdirectory(title='Choose export folder')
        if folder: self.output_dir=folder; self.same_folder.set(False); self.status.set('Separate output folder selected; source subfolders will be mirrored.')
    def scan(self):
        """Incrementally refresh a persistent SQLite index without blocking the UI."""
        if not self.root_dir or self._scan_running:
            if self._scan_running:
                self.status.set('A library scan is already running…')
            return
        self._scan_token += 1
        token = self._scan_token
        folder = self.root_dir
        root_key = os.path.normcase(os.path.abspath(folder))
        self._scan_running = True
        self.status.set('Scanning in background and updating the local database…')

        def scan_worker():
            try:
                with self._db_connect() as db:
                    db.execute('CREATE TEMP TABLE IF NOT EXISTS scan_seen (path TEXT PRIMARY KEY)')
                    db.execute('DELETE FROM scan_seen')
                    batch = []
                    for base, dirs, names in os.walk(folder):
                        dirs[:] = [d for d in dirs if d not in ('VendettaEditor_Exports', 'VendettaEditor_Exports', '.vendettaeditor_backups', '.mediastudio_backups', '__pycache__', 'dist', 'build', '.venv', '.git') and not (self.output_dir and os.path.abspath(os.path.join(base,d))==os.path.abspath(self.output_dir))]
                        for name in names:
                            ext = Path(name).suffix.lower()
                            if ext not in MEDIA_EXTS:
                                continue
                            path = os.path.join(base, name)
                            try:
                                st = os.stat(path)
                                if not os.path.isfile(path):
                                    continue
                                batch.append((root_key, path, name, ext, st.st_size, st.st_mtime))
                            except OSError:
                                continue
                            if len(batch) >= 1000:
                                self._write_scan_batch(db, batch)
                                batch.clear()
                    if batch:
                        self._write_scan_batch(db, batch)
                    # Delete stale rows only after the complete folder walk succeeds.
                    db.execute('DELETE FROM media WHERE root=? AND path NOT IN (SELECT path FROM scan_seen)', (root_key,))
                    rows = db.execute('SELECT path,name,ext,size,mtime,category,status FROM media WHERE root=? ORDER BY name COLLATE NOCASE', (root_key,)).fetchall()
                found = [dict(path=r[0], name=r[1], ext=r[2], size=r[3], mtime=r[4], category=r[5], status=r[6]) for r in rows]
                self.root.after(0, self._finish_scan, token, found, folder)
            except Exception as e:
                self.root.after(0, self._scan_failed, token, str(e))

        threading.Thread(target=scan_worker, daemon=True, name='MediaLibraryScan').start()

    @staticmethod
    def _write_scan_batch(db, batch):
        db.executemany('INSERT INTO scan_seen(path) VALUES(?)', [(x[1],) for x in batch])
        db.executemany("""INSERT INTO media(root,path,name,ext,size,mtime) VALUES(?,?,?,?,?,?)
            ON CONFLICT(root,path) DO UPDATE SET name=excluded.name, ext=excluded.ext,
            status=CASE WHEN media.size!=excluded.size OR media.mtime!=excluded.mtime THEN 'Unanalyzed' ELSE media.status END,
            size=excluded.size, mtime=excluded.mtime""", batch)

    def _scan_failed(self, token, error):
        if token != self._scan_token:
            return
        self._scan_running = False
        self.status.set('Scan failed; cached library was kept: ' + error[:300])

    def _finish_scan(self, token, found, folder):
        if token != self._scan_token:
            return
        self._scan_running = False
        self.files = found
        self.refresh_list()
        self.status.set(f'Indexed {len(self.files):,} media files from {folder}. Index saved locally.'); self.update_dashboard()

    def refresh_list(self):
        if not hasattr(self, 'tree'):
            return
        q = self.search_var.get().lower().strip()
        f = self.filter_var.get()
        self.visible = []
        self.tree.delete(*self.tree.get_children())
        for item in self.files:
            if q and q not in item['name'].lower() and q not in item['path'].lower(): continue
            if f == 'Photos' and item['ext'] not in PHOTO_EXTS: continue
            if f == 'Videos' and item['ext'] not in VIDEO_EXTS: continue
            if f == 'Uncategorized' and item['category']: continue
            if f == 'Large files (>100 MB)' and item['size'] < 100 * 1024 * 1024: continue
            self.visible.append(item)
        # Avoid creating tens of thousands of Tk widgets. Search/filter the full index,
        # but render only the first page; all matching records remain selectable via search.
        for i, x in enumerate(self.visible[:self.display_limit]):
            self.tree.insert('', 'end', iid=str(i), values=(x['name'], 'Photo' if x['ext'] in PHOTO_EXTS else 'Video',
                              human_size(x['size']), '—', x['category'] or '—', x['status']))
        shown = min(len(self.visible), self.display_limit)
        suffix = f' | showing first {shown:,} of {len(self.visible):,}; use search/filter to narrow' if len(self.visible) > self.display_limit else ''
        self.stats.config(text=f'{len(self.files):,} files | Queue {self.jobs.qsize()}')
        self.update_dashboard()
        if suffix:
            self.status.set(suffix.strip(' |'))

    def get_dimensions(self,path):
        ext=Path(path).suffix.lower()
        if ext in PHOTO_EXTS and Image:
            try:
                if ext in RAW_EXTS:
                    if rawpy is None:return 'RAW (install rawpy)'
                    with rawpy.imread(path) as raw:return f'{raw.sizes.width}×{raw.sizes.height}'
                with Image.open(path) as im: return f'{im.width}×{im.height}'
            except Exception: return 'Unreadable'
        if ext in VIDEO_EXTS and ffprobe_path():
            try:
                out=subprocess.check_output([ffprobe_path(),'-v','error','-select_streams','v:0','-show_entries','stream=width,height','-of','csv=s=x:p=0',path],stderr=subprocess.DEVNULL,text=True,timeout=8).strip(); return out or '—'
            except Exception: return '—'
        return '—'

    def selected_items(self):
        return [self.visible[int(i)] for i in self.tree.selection() if i.isdigit() and int(i)<len(self.visible)]
    def select_file(self,event=None):
        items=self.selected_items()
        if not items: return
        self.current=items[0]; p=self.current['path']; dim=self.get_dimensions(p)
        self.meta.config(text=f"{self.current['name']}\n{p}\n\nType: {self.current['ext']}\nSize: {human_size(self.current['size'])}\nDimensions: {dim}\nModified: {datetime.fromtimestamp(self.current['mtime']).strftime('%Y-%m-%d %H:%M')}\nCategory: {self.current['category'] or 'Uncategorized'}\nSmart status: {self.current.get('status','Not analyzed')}\n{self.current.get('reason','Run Smart Analyzer for a recommendation.')}")
        self._show_preview(p,self.preview)
        if self.current['ext'] in PHOTO_EXTS: self.load_editor_image(p)
        else: self.editor_preview.config(text='Video selected. Use Queue compression for video export.',image='')
    def _show_preview(self,path,label):
        if not Image: label.config(text='Install Pillow to preview images'); return
        if Path(path).suffix.lower() not in PHOTO_EXTS: label.config(text='Video file\n'+os.path.basename(path),image=''); return
        try:
            im=load_photo_pixels(path); im.thumbnail((650,520)); photo=ImageTk.PhotoImage(im.copy()); label.config(image=photo,text=''); label.image=photo
        except Exception as e: label.config(text='Preview unavailable: '+str(e),image='')
    def reveal_selected(self):
        items=self.selected_items()
        if not items: return
        p=items[0]['path']
        try:
            if sys.platform=='win32': os.startfile(os.path.dirname(p))
            elif sys.platform=='darwin': subprocess.Popen(['open',os.path.dirname(p)])
            else: subprocess.Popen(['xdg-open',os.path.dirname(p)])
        except Exception as e: messagebox.showerror('Open folder',str(e))
    def add_category(self):
        name=simpledialog.askstring('New category','Category name:',parent=self.root)
        if name: self.category_var.set(name.strip()); self.tag_selected()
    def tag_selected(self):
        items=self.selected_items(); cat=self.category_var.get().strip() or simpledialog.askstring('Category','Enter category:',parent=self.root)
        if not items or not cat: return
        for x in items:
            x['category']=cat; self.categories[x['path']]=cat
            try:
                with self._db_connect() as db:
                    db.execute('UPDATE media SET category=? WHERE path=?', (cat, x['path']))
            except sqlite3.Error as e:
                self.status.set(f'Category saved for this session only: {e}')
        self.refresh_list(); self.status.set(f'Tagged {len(items)} file(s) as {cat}')

    def load_editor_image(self,path):
        if not Image: return
        try:
            if Path(path).suffix.lower() in {'.dng','.cr2','.cr3','.nef','.arw','.raf','.rw2','.orf','.pef'}:
                if rawpy is None: raise RuntimeError('RAW support requires rawpy. Rebuild/install the optional rawpy dependency.')
                with rawpy.imread(path) as raw: self.original_img=Image.fromarray(raw.postprocess())
            else: self.original_img=load_photo_pixels(path)
            self.before_mode=False; self.photo_layers=[]; self.clone_edits=[]; self.update_editor()
        except Exception as e: self.status.set('Could not load image: '+str(e))
    def update_editor(self,*_):
        if self.original_img is None or not Image: return
        im=self.original_img.copy()
        ratio_map={'1:1':1.0,'4:5':4/5,'3:2':3/2,'16:9':16/9}
        ratio=ratio_map.get(self.crop_ratio.get())
        if ratio:
            w,h=im.size; current=w/h
            if current>ratio:
                nw=int(h*ratio); left=(w-nw)//2; im=im.crop((left,0,left+nw,h))
            else:
                nh=int(w/ratio); top=(h-nh)//2; im=im.crop((0,top,w,top+nh))
        im=ImageEnhance.Brightness(im).enhance(self.brightness.get()); im=ImageEnhance.Contrast(im).enhance(self.contrast.get()); im=ImageEnhance.Color(im).enhance(self.color.get()); im=ImageEnhance.Sharpness(im).enhance(self.sharpness.get())
        gamma=max(.1,float(self.gamma.get())); lut=[max(0,min(255,int(((i/255.0)**(1.0/gamma))*255))) for i in range(256)]
        im=im.point(lut*3)
        temp=int(self.temperature.get())
        if temp:
            r,g,b=im.split(); r=r.point([max(0,min(255,i+temp)) for i in range(256)]); b=b.point([max(0,min(255,i-temp)) for i in range(256)]); im=Image.merge('RGB',(r,g,b))
        curves={'S-Curve':lambda x:int(255/(1+math.exp(-((x/255-.5)*8)))), 'High Contrast':lambda x:max(0,min(255,int((x-128)*1.35+128))), 'Matte Fade':lambda x:int(x*.82+35), 'Lifted Shadows':lambda x:int(x*.9+18)}
        if self.curve_preset.get() in curves: im=im.point(curves[self.curve_preset.get()])
        if self.denoise.get(): im=im.filter(ImageFilter.MedianFilter(size=3 if self.denoise.get()<6 else 5))
        if self.vignette.get():
            w,h=im.size
            if np is not None:
                yy,xx=np.mgrid[0:h,0:w]; radius=np.sqrt(((xx-w/2)/(w/2))**2+((yy-h/2)/(h/2))**2)/math.sqrt(2)
                alpha=np.clip((radius-.42)/.58,0,1)*(float(self.vignette.get())/100.0)*190
                mask=Image.fromarray(alpha.astype('uint8'),'L').filter(ImageFilter.GaussianBlur(max(1,int(min(w,h)*.008))))
            else:
                mask=Image.new('L',(w,h),0); from PIL import ImageDraw
                ImageDraw.Draw(mask).ellipse((int(w*.08),int(h*.08),int(w*.92),int(h*.92)),fill=int(self.vignette.get()*1.9)); mask=ImageOps.invert(mask).filter(ImageFilter.GaussianBlur(max(1,int(min(w,h)*.08))))
            shade=Image.new('RGB',(w,h),(0,0,0)); im=Image.composite(shade,im,mask)
        for edit in self.clone_edits:
            try:
                sx,sy,dx,dy,rad=edit; w,h=im.size; sx=max(rad,min(w-rad,sx)); sy=max(rad,min(h-rad,sy)); dx=max(rad,min(w-rad,dx)); dy=max(rad,min(h-rad,dy)); patch=im.crop((sx-rad,sy-rad,sx+rad,sy+rad)); mask=Image.new('L',patch.size,0); from PIL import ImageDraw
                ImageDraw.Draw(mask).ellipse((0,0,patch.width-1,patch.height-1),fill=255); mask=mask.filter(ImageFilter.GaussianBlur(max(1,rad//5))); im.paste(patch,(dx-rad,dy-rad),mask)
            except Exception: pass
        for layer_path,opacity,x,y in self.photo_layers:
            try:
                layer=Image.open(layer_path).convert('RGBA'); layer.putalpha(layer.getchannel('A').point(lambda a:int(a*opacity))); base=im.convert('RGBA'); base.alpha_composite(layer,(x,y)); im=base.convert('RGB')
            except Exception as e: self.status.set('Layer skipped: '+str(e))
        if self.blur.get(): im=im.filter(ImageFilter.GaussianBlur(self.blur.get()))
        deg=int(self.rotation.get() or 0)
        if deg: im=im.rotate(-deg,expand=True)
        if self.active_lut and ImageFilter:
            try: im=im.filter(ImageFilter.Color3DLUT(self.active_lut[0],self.active_lut[1],channels=3))
            except Exception as e: self.status.set('LUT could not be applied: '+str(e))
        self.edited_img=im
        self._render_editor(self.original_img if self.before_mode else im)
    def add_photo_layer(self):
        if self.original_img is None: messagebox.showinfo('Open a photo','Select a photo first.'); return
        path=filedialog.askopenfilename(filetypes=[('Image layers','*.png *.webp *.tif *.tiff'),('All files','*.*')])
        if not path:return
        try:
            from tkinter import simpledialog
            opacity=simpledialog.askfloat('Layer opacity','Opacity from 0.0 to 1.0',initialvalue=1.0,minvalue=0,maxvalue=1)
            if opacity is None:return
            x=simpledialog.askinteger('Layer position','Left position in pixels',initialvalue=0); y=simpledialog.askinteger('Layer position','Top position in pixels',initialvalue=0)
            if x is None or y is None:return
            self.photo_layers.append((path,opacity,x,y)); self.update_editor(); self.status.set('Image layer added (alpha transparency is used as its mask).')
        except Exception as e: messagebox.showerror('Layer error',str(e))

    def add_clone_edit(self):
        if self.original_img is None: messagebox.showinfo('Open a photo','Select a photo first.'); return
        from tkinter import simpledialog
        w,h=self.original_img.size
        sx=simpledialog.askinteger('Clone source','Source X coordinate',minvalue=0,maxvalue=w-1); 
        if sx is None:return
        sy=simpledialog.askinteger('Clone source','Source Y coordinate',minvalue=0,maxvalue=h-1)
        if sy is None:return
        dx=simpledialog.askinteger('Retouch destination','Destination X coordinate',minvalue=0,maxvalue=w-1)
        if dx is None:return
        dy=simpledialog.askinteger('Retouch destination','Destination Y coordinate',minvalue=0,maxvalue=h-1)
        if dy is None:return
        radius=simpledialog.askinteger('Brush size','Brush radius in pixels',initialvalue=30,minvalue=3,maxvalue=min(w,h)//2)
        if radius is None:return
        self.clone_edits.append((sx,sy,dx,dy,radius)); self.update_editor(); self.status.set('Clone retouch added. Coordinates use original image pixels.')

    def add_timeline_clips(self):
        paths=filedialog.askopenfilenames(title='Add media clips',filetypes=[('Video and audio','*.mp4 *.mov *.mkv *.avi *.webm *.m4v *.mp3 *.wav *.aac *.m4a'),('All files','*.*')])
        if not paths:return
        track=simpledialog.askstring('Timeline track','Choose V1, V2, A1 or A2',initialvalue='V1')
        if not track:return
        track=track.strip().upper()
        if track not in ('V1','V2','A1','A2'): messagebox.showerror('Invalid track','Use V1, V2, A1 or A2.'); return
        for path in paths:
            self.timeline_clips.append({'track':track,'path':path})
        self.refresh_timeline(); self.status.set(f'Added {len(paths)} clip(s) to {track}.')

    def refresh_timeline(self):
        if not hasattr(self,'timeline_tree'):return
        for row in self.timeline_tree.get_children(): self.timeline_tree.delete(row)
        for i,clip in enumerate(self.timeline_clips):
            self.timeline_tree.insert('', 'end', iid=str(i), values=(clip['track'],clip['path'],Path(clip['path']).suffix.upper()))

    def remove_timeline_clip(self):
        sel=self.timeline_tree.selection()
        if not sel:return
        for i in sorted((int(x) for x in sel),reverse=True): self.timeline_clips.pop(i)
        self.refresh_timeline()

    def move_timeline_clip(self,direction):
        sel=self.timeline_tree.selection()
        if not sel:return
        i=int(sel[0]); j=max(0,min(len(self.timeline_clips)-1,i+direction))
        if i!=j:self.timeline_clips[i],self.timeline_clips[j]=self.timeline_clips[j],self.timeline_clips[i]
        self.refresh_timeline(); self.timeline_tree.selection_set(str(j))

    def save_timeline_project(self):
        path=filedialog.asksaveasfilename(defaultextension='.vproj',filetypes=[('Vendetta project','*.vproj')])
        if not path:return
        try: Path(path).write_text(json.dumps({'version':3,'transition':self.timeline_transition.get(),'brightness':self.timeline_brightness.get(),'contrast':self.timeline_contrast.get(),'saturation':self.timeline_saturation.get(),'clips':self.timeline_clips},indent=2),encoding='utf-8'); self.status.set('Timeline project saved.')
        except Exception as e: messagebox.showerror('Save project failed',str(e))

    def open_timeline_project(self):
        path=filedialog.askopenfilename(filetypes=[('Vendetta project','*.vproj')])
        if not path:return
        try:
            data=json.loads(Path(path).read_text(encoding='utf-8')); clips=data.get('clips',[])
            if not isinstance(clips,list) or any(c.get('track') not in ('V1','V2','A1','A2') or not os.path.isfile(c.get('path','')) for c in clips): raise ValueError('Project contains invalid or missing media paths.')
            self.timeline_clips=clips; self.timeline_transition.set(data.get('transition','Fade')); self.timeline_brightness.set(float(data.get('brightness',0))); self.timeline_contrast.set(float(data.get('contrast',1))); self.timeline_saturation.set(float(data.get('saturation',1))); self.refresh_timeline(); self.status.set('Timeline project loaded.')
        except Exception as e: messagebox.showerror('Open project failed',str(e))

    def export_timeline(self):
        if not self.timeline_clips: messagebox.showinfo('Empty timeline','Add clips to the timeline first.'); return
        if not ffmpeg_path(): messagebox.showerror('FFmpeg missing','FFmpeg is required.'); return
        out=filedialog.asksaveasfilename(defaultextension='.mp4',filetypes=[('MP4 video','*.mp4')],initialfile='Vendetta_Timeline.mp4')
        if not out:return
        clips=self.timeline_clips[:]
        def work():
            temp=out+'.partial.mp4'
            try:
                tracks={k:[c for c in clips if c['track']==k] for k in ('V1','V2','A1','A2')}
                if not tracks['V1']: raise ValueError('At least one V1 base video clip is required.')
                inputs=[]; clip_input_index={}
                for c in clips:
                    clip_input_index[id(c)]=len(clip_input_index); inputs.extend(['-i',c['path']])
                graph=[]; video_labels={}; audio_labels={}
                for track in ('V1','V2'):
                    group=tracks[track]
                    if not group: continue
                    labels=[]; durations=[]
                    for n,c in enumerate(group):
                        ix=clip_input_index[id(c)]; label=f'{track.lower()}{n}'
                        graph.append(f'[{ix}:v:0]settb=AVTB,setpts=PTS-STARTPTS,scale=1920:1080:force_original_aspect_ratio=decrease,pad=1920:1080:(ow-iw)/2:(oh-ih)/2,setsar=1,fps=30,format=yuv420p[{label}]'); labels.append(label)
                        if track=='V1' and len(group)>1 and self.timeline_transition.get()!='None':
                            probe=subprocess.run([ffprobe_path(),'-v','error','-show_entries','format=duration','-of','default=nw=1:nk=1',c['path']],capture_output=True,text=True,timeout=60)
                            duration=float(probe.stdout.strip() or 0)
                            if duration<=0:raise ValueError(f'Could not determine duration for {Path(c["path"]).name}')
                            durations.append(duration)
                    joined=f'{track.lower()}out'
                    if track=='V1' and len(labels)>1 and self.timeline_transition.get()!='None':
                        trans_name={'Fade':'fade','Wipe Left':'wipeleft','Dissolve':'dissolve'}[self.timeline_transition.get()]
                        transition_duration=max(.05,min(.5,min(durations)*.8))
                        current=labels[0]; elapsed=durations[0]
                        for n in range(1,len(labels)):
                            nxt=f'v1xf{n}'; offset=max(0,elapsed-transition_duration)
                            graph.append(f'[{current}][{labels[n]}]xfade=transition={trans_name}:duration={transition_duration:.6f}:offset={offset:.6f}[{nxt}]')
                            current=nxt; elapsed+=durations[n]-transition_duration
                        graph.append(f'[{current}]null[{joined}]')
                    else:
                        graph.append(''.join(f'[{x}]' for x in labels)+f'concat=n={len(labels)}:v=1:a=0[{joined}]')
                    video_labels[track]=joined
                graph.append(f'[{video_labels["V1"]}]null[vbase]')
                current='vbase'
                if 'V2' in video_labels:
                    graph.append(f'[{current}][{video_labels["V2"]}]overlay=shortest=1:eof_action=pass[vfinal]'); current='vfinal'
                brightness=float(self.timeline_brightness.get()); contrast=float(self.timeline_contrast.get()); saturation=float(self.timeline_saturation.get())
                if brightness or contrast!=1.0 or saturation!=1.0:
                    graph.append(f'[{current}]eq=brightness={brightness:g}:contrast={contrast:g}:saturation={saturation:g}[vgraded]'); current='vgraded'
                audio_inputs=[]; audio_map=None
                for track in ('A1','A2'):
                    group=tracks[track]
                    if not group:continue
                    labels=[]
                    for n,c in enumerate(group):
                        ix=clip_input_index[id(c)]; label=f'{track.lower()}a{n}'
                        graph.append(f'[{ix}:a:0]aresample=48000,aformat=sample_fmts=fltp:channel_layouts=stereo,asetpts=PTS-STARTPTS[{label}]'); labels.append(f'[{label}]')
                    joined=f'{track.lower()}mix'; graph.append(''.join(labels)+f'concat=n={len(labels)}:v=0:a=1[{joined}]'); audio_inputs.append(f'[{joined}]')
                if len(audio_inputs)==1: graph.append(f'{audio_inputs[0]}anull[afinal]'); audio_map='[afinal]'
                elif len(audio_inputs)>1: graph.append(''.join(audio_inputs)+f'amix=inputs={len(audio_inputs)}:duration=longest:dropout_transition=2[afinal]'); audio_map='[afinal]'
                cmd=[ffmpeg_path(),'-y','-hide_banner','-loglevel','error']+inputs+['-filter_complex',';'.join(graph),'-map',f'[{current}]','-c:v','libx264','-preset','medium','-crf',str(self.video_crf.get()),'-pix_fmt','yuv420p']
                if audio_map:cmd+=['-map',audio_map,'-c:a','aac','-b:a','192k']
                cmd+=['-movflags','+faststart',temp]
                proc=subprocess.run(cmd,capture_output=True,text=True,timeout=6*3600)
                if proc.returncode:raise RuntimeError(proc.stderr[-2500:] or 'Timeline render failed.')
                probe=subprocess.run([ffprobe_path(),'-v','error','-show_entries','format=duration:stream=codec_type','-of','json',temp],capture_output=True,text=True,timeout=60) if ffprobe_path() else None
                if not probe or probe.returncode or float(json.loads(probe.stdout or '{}').get('format',{}).get('duration') or 0)<=0:raise RuntimeError('Timeline output did not pass verification.')
                os.replace(temp,out); result='Timeline rendered and verified: '+out
            except Exception as e: result='Timeline export failed: '+str(e)
            finally:
                try:
                    if os.path.exists(temp):os.remove(temp)
                except OSError:pass
            self.root.after(0,self.video_trim_status.set,result)
        self.video_trim_status.set('Rendering multi-track timeline in background…'); threading.Thread(target=work,daemon=True,name='TimelineRender').start()

    def _render_editor(self,im):
        if im is None: return
        disp=im.copy(); disp.thumbnail((1000,720)); ph=ImageTk.PhotoImage(disp); self.editor_preview.config(image=ph,text=''); self.editor_preview.image=ph
    def toggle_before(self):
        self.before_mode=not self.before_mode
        if self.before_mode: self._render_editor(self.original_img)
        else: self._render_editor(self.edited_img)
    def reset_editor(self):
        self.brightness.set(1); self.contrast.set(1); self.color.set(1); self.sharpness.set(1); self.blur.set(0); self.rotation.set(0); self.gamma.set(1); self.temperature.set(0); self.vignette.set(0); self.denoise.set(0); self.curve_preset.set('Linear'); self.photo_layers=[]; self.clone_edits=[]; self.update_editor()
    def import_lut(self):
        p=filedialog.askopenfilename(filetypes=[('3D LUT','*.cube'),('All files','*.*')])
        if not p:return
        try:
            # Parse and validate standard .cube data; keep the LUT for export metadata/future grading.
            size=None; values=[]
            for line in Path(p).read_text(errors='ignore').splitlines():
                line=line.strip()
                if not line or line.startswith('#') or line.startswith(('TITLE','DOMAIN_')): continue
                bits=line.split()
                if bits[0]=='LUT_3D_SIZE': size=int(bits[1]); continue
                if len(bits)==3:
                    try: values.append(tuple(map(float,bits)))
                    except ValueError: pass
            if not size or len(values)!=size**3: raise ValueError('Invalid .cube: expected LUT_3D_SIZE and exactly size³ RGB values.')
            self.luts[os.path.basename(p)]=(size,values); self.active_lut=(size,values); self.update_editor(); messagebox.showinfo('LUT applied',f'Imported and applied {os.path.basename(p)} ({size}³) to the current photo preview.')
        except Exception as e: messagebox.showerror('LUT import failed',str(e))
    def export_edited(self):
        if self.edited_img is None or self.current is None: messagebox.showinfo('Select a photo','Select a photo first.'); return
        outdir=self._output_directory(self.current['path'],{'same_folder':self.same_folder.get(),'output_dir':self.output_dir}); os.makedirs(outdir,exist_ok=True)
        fmt=self.photo_export_format.get().upper(); ext={'JPEG':'.jpg','PNG':'.png','WEBP':'.webp'}.get(fmt,'.jpg')
        stem=safe_name(Path(self.current['name']).stem)+'_edited'; dest=self.unique_path(os.path.join(outdir,stem+ext))
        try:
            if fmt=='JPEG': self.edited_img.convert('RGB').save(dest,'JPEG',quality=self.quality.get(),optimize=True,progressive=True)
            elif fmt=='PNG': self.edited_img.save(dest,'PNG',optimize=True)
            else: self.edited_img.save(dest,'WEBP',quality=self.quality.get(),method=6)
            self.status.set('Edited photo exported: '+dest); messagebox.showinfo('Export complete',dest)
        except Exception as e: messagebox.showerror('Export failed',str(e))

    def unique_path(self,p):
        if not os.path.exists(p): return p
        base,ext=os.path.splitext(p); i=1
        while os.path.exists(f'{base}_{i}{ext}'): i+=1
        return f'{base}_{i}{ext}'
    def queue_selected(self):
        items=self.selected_items()
        if not items: messagebox.showinfo('Select files','Select one or more files in Library first.'); return
        for item in items: self.enqueue({'path':item['path'],'task':'compress'})
        self.status.set(f'Queued {len(items)} file(s)')
    def enqueue(self,job):
        job = dict(job)
        job.setdefault('settings', {'quality': self.quality.get(), 'video_crf': self.video_crf.get(), 'max_dimension': int(self.max_dimension.get()), 'video_codec': self.video_codec.get(), 'replace_original': self.replace_original.get(), 'same_folder': self.same_folder.get(), 'output_dir': self.output_dir, 'min_savings': self.min_savings.get()})
        now=datetime.now().isoformat(timespec='seconds')
        with self._db_connect() as db:
            cur=db.execute('INSERT INTO jobs(path,task,settings_json,state,details,created_at,updated_at) VALUES(?,?,?,?,?,?,?)',
                (job['path'],job['task'],json.dumps(job['settings']), 'queued','Waiting',now,now))
            job['_db_id']=cur.lastrowid
        self.jobs.put(job)
        self._add_job_row(job, 'Queued', 'Waiting')
        self.stats.config(text=f'{len(self.files)} files | Queue {self.jobs.qsize()}')

    def _restore_pending_jobs(self):
        """Resume queued or interrupted jobs after an application restart."""
        try:
            with self._db_connect() as db:
                rows=db.execute("SELECT id,path,task,settings_json FROM jobs WHERE state IN ('queued','running') ORDER BY id").fetchall()
                db.execute("UPDATE jobs SET state='queued', details='Resumed after restart', updated_at=? WHERE state='running'", (datetime.now().isoformat(timespec='seconds'),))
            for job_id,path,task,settings_json in rows:
                job={'_db_id':job_id,'path':path,'task':task,'settings':json.loads(settings_json)}
                self.jobs.put(job)
                self._add_job_row(job,'Queued','Resumed / waiting')
            if rows:
                self.status.set(f'Restored {len(rows):,} unfinished job(s) from the previous session.')
        except (sqlite3.Error, ValueError, TypeError) as e:
            self.status.set(f'Could not restore saved jobs: {e}')
    def _add_job_row(self,job,state,details):
        if not hasattr(self,'jobs_tree'):return
        self.jobs_tree.insert('','end',values=(os.path.basename(job['path']),job['task'],state,details))
    def _start_worker(self): threading.Thread(target=self._worker,daemon=True).start()
    def _worker(self):
        while self.worker_alive:
            try: job=self.jobs.get(timeout=.3)
            except queue.Empty: continue
            path=job['path']; result=''; state='Done'
            if job.get('_db_id'):
                try:
                    with self._db_connect() as db: db.execute("UPDATE jobs SET state='running',details='Processing',updated_at=? WHERE id=?",(datetime.now().isoformat(timespec='seconds'),job['_db_id']))
                except sqlite3.Error: pass
            try:
                if job['task']=='compress': result=self._compress(path, job.get('settings', {}))
                elif job['task']=='rename': result=self._rename_one(path,job['dest']); state='Done'
                else: raise ValueError('Unknown task')
            except Exception as e: state='Failed'; result=str(e); self.last_failed.append(job)
            self.history.append({'path':path,'task':job['task'],'state':state,'result':result,'time':datetime.now().isoformat(timespec='seconds')})
            self.root.after(0,lambda j=job,s=state,r=result:self._job_finished(j,s,r))
            self.jobs.task_done()
    def _job_finished(self,job,state,result):
        if job.get('_db_id'):
            try:
                with self._db_connect() as db: db.execute('UPDATE jobs SET state=?,details=?,updated_at=? WHERE id=?',(state.lower(),result[:4000],datetime.now().isoformat(timespec='seconds'),job['_db_id']))
            except sqlite3.Error: pass
        self._add_job_row(job,state,result); self.status.set(f"{os.path.basename(job['path'])}: {state} — {result}"); self.stats.config(text=f'{len(self.files)} files | Queue {self.jobs.qsize()}')
        # Exports are written outside the indexed source tree; do not rescan 100k files
        # after every completed compression job. Refresh the affected row if source changed.
        if job.get('settings', {}).get('replace_original') and os.path.isfile(job['path']):
            try:
                st=os.stat(job['path'])
                for item in self.files:
                    if item['path']==job['path']:
                        item['size']=st.st_size; item['mtime']=st.st_mtime; break
                with self._db_connect() as db:
                    db.execute('UPDATE media SET size=?,mtime=? WHERE path=?',(st.st_size,st.st_mtime,job['path']))
                self.refresh_list()
            except OSError:
                pass
    def _output_directory(self, source_path, settings=None):
        settings=settings or {}
        same=bool(settings.get('same_folder', True))
        if same:
            return os.path.dirname(os.path.abspath(source_path))
        root=settings.get('output_dir') or self.output_dir or os.path.join(self.root_dir or os.path.dirname(source_path),'VendettaEditor_Exports')
        source_root=self.root_dir
        if source_root:
            try:
                rel=os.path.relpath(os.path.dirname(os.path.abspath(source_path)),os.path.abspath(source_root))
                if rel.startswith('..'):
                    rel=''
            except ValueError: rel=''
        else: rel=''
        return os.path.normpath(os.path.join(root,rel))

    def _compress(self,path,settings=None):
        settings=settings or {}
        if not os.path.isfile(path): raise RuntimeError('Source file no longer exists.')
        original_size=os.path.getsize(path); ext=Path(path).suffix.lower()
        outdir=self._output_directory(path,settings); os.makedirs(outdir,exist_ok=True)
        if ext in PHOTO_EXTS:
            if not Image: raise RuntimeError('Pillow is missing.')
            im=load_photo_pixels(path)
            if ext=='.png' and 'A' in im.getbands(): out_ext='.png'
            else: out_ext='.jpg'
        else: out_ext='.mp4'
        dest=self.unique_path(os.path.join(outdir,Path(path).stem+'_compressed'+out_ext))
        temp=dest+'.partial'+out_ext
        try:
            if ext in PHOTO_EXTS:
                if out_ext=='.png': im.save(temp,'PNG',optimize=True)
                else: im.convert('RGB').save(temp,'JPEG',quality=int(settings.get('quality',82)),optimize=True,progressive=True)
                with Image.open(temp) as verify: verify.verify()
            else:
                if not ffmpeg_path(): raise RuntimeError('FFmpeg is missing. Rebuild with bundled FFmpeg or install it on PATH.')
                codec=settings.get('video_codec','libx264'); dimension=int(settings.get('max_dimension',1920)); crf=int(settings.get('video_crf',25))
                cmd=[ffmpeg_path(),'-y','-hide_banner','-loglevel','error','-i',path,'-map','0:v:0','-map','0:a?','-map_metadata','0','-vf',f"scale='min({dimension},iw)':'min({dimension},ih)':force_original_aspect_ratio=decrease:force_divisible_by=2",'-c:v',codec,'-crf',str(crf),'-preset','medium','-c:a','aac','-b:a','160k','-movflags','+faststart',temp]
                proc=subprocess.run(cmd,capture_output=True,text=True,timeout=60*60)
                if proc.returncode: raise RuntimeError(proc.stderr[-1800:] or 'FFmpeg failed')
                if not ffprobe_path(): raise RuntimeError('FFprobe is required to verify compressed video output.')
                check=subprocess.run([ffprobe_path(),'-v','error','-show_entries','format=duration:stream=codec_type','-of','json',temp],capture_output=True,text=True,timeout=45)
                if check.returncode: raise RuntimeError('Output verification failed: FFprobe could not read the file.')
                data=json.loads(check.stdout or '{}'); streams=data.get('streams',[]); duration=float(data.get('format',{}).get('duration') or 0)
                if not any(x.get('codec_type')=='video' for x in streams) or duration<=0: raise RuntimeError('Output verification failed: no readable video stream or duration.')
                source_probe=subprocess.run([ffprobe_path(),'-v','error','-show_entries','format=duration','-of','default=nw=1:nk=1',path],capture_output=True,text=True,timeout=45)
                if source_probe.returncode==0 and source_probe.stdout.strip():
                    source_duration=float(source_probe.stdout.strip())
                    if abs(duration-source_duration)>max(2.0,source_duration*0.02): raise RuntimeError('Output verification failed: duration differs significantly from the source.')
            if not os.path.exists(temp) or os.path.getsize(temp)<128: raise RuntimeError('Output file is missing or unexpectedly small.')
            new_size=os.path.getsize(temp); saving=(original_size-new_size)/max(original_size,1)*100
            minimum=float(settings.get('min_savings',2))
            if saving < minimum:
                os.remove(temp)
                return f'Skipped — estimated result saved only {saving:.1f}% (minimum is {minimum:.1f}%). Original kept untouched.'
            os.replace(temp,dest)
            if bool(settings.get('replace_original',False)) and Path(dest).suffix.lower()==ext:
                backup_dir=os.path.join(os.path.dirname(path),'.vendettaeditor_backups'); os.makedirs(backup_dir,exist_ok=True)
                backup=self.unique_path(os.path.join(backup_dir,os.path.basename(path))); shutil.copy2(path,backup)
                replacement=path+'.ve-new'; shutil.copy2(dest,replacement); os.replace(replacement,path)
            return f'{human_size(original_size)} → {human_size(new_size)} | saved {saving:.1f}% ({human_size(original_size-new_size)}) | {dest}'
        finally:
            try:
                if os.path.exists(temp): os.remove(temp)
            except OSError: pass

    def update_dashboard(self):
        if not hasattr(self,'dashboard_values'): return
        counts={'videos':0,'photos':0,'ready':0,'compress':0,'review':0,'unanalyzed':0}; total=0
        for item in self.files:
            total+=int(item.get('size',0))
            if item.get('ext') in VIDEO_EXTS: counts['videos']+=1
            elif item.get('ext') in PHOTO_EXTS: counts['photos']+=1
            state=item.get('status','Unanalyzed')
            if state=='Compress': counts['compress']+=1
            elif state=='Review': counts['review']+=1
            elif state=='Unanalyzed': counts['unanalyzed']+=1
            else: counts['ready']+=1
        for key,value in counts.items(): self.dashboard_values[key].set(f'{value:,}')
        self.dashboard_values['size'].set(human_size(total))

    def _probe_video(self,path):
        if not ffprobe_path(): return {}
        proc=subprocess.run([ffprobe_path(),'-v','error','-show_entries','format=duration,bit_rate:stream=codec_type,codec_name,width,height,bit_rate,avg_frame_rate','-of','json',path],capture_output=True,text=True,timeout=45)
        if proc.returncode: return {}
        data=json.loads(proc.stdout or '{}'); fmt=data.get('format',{}); video=next((x for x in data.get('streams',[]) if x.get('codec_type')=='video'),{})
        return {'duration':float(fmt.get('duration') or 0),'bitrate':int(video.get('bit_rate') or fmt.get('bit_rate') or 0),'codec':video.get('codec_name','unknown'),'width':int(video.get('width') or 0),'height':int(video.get('height') or 0),'fps':video.get('avg_frame_rate','')}

    def _analyze_one(self,item):
        path=item['path']; ext=item.get('ext',Path(path).suffix.lower()); size=int(item.get('size') or os.path.getsize(path))
        if ext in PHOTO_EXTS:
            try:
                im=load_photo_pixels(path); w,h=im.size; alpha='A' in im.getbands()
                if size>12*1024*1024: status='Compress'; reason=f'Large still image ({w}×{h}, {human_size(size)}); review export format and quality.'
                elif ext=='.png' and not alpha and size>4*1024*1024: status='Compress'; reason='Large PNG without transparency; JPEG or WebP may be smaller.'
                else: status='Ready'; reason='No obvious size issue detected from basic image metadata.'
            except Exception: status='Review'; reason='Image could not be read; inspect for corruption or unsupported encoding.'
            return {'status':status,'reason':reason}
        try: meta=self._probe_video(path)
        except Exception: meta={}
        if not meta or meta.get('duration',0)<=0 or not meta.get('width'):
            return {'status':'Review','reason':'Video metadata could not be read reliably; verify the file manually.'}
        codec=meta['codec'].lower(); bitrate=meta['bitrate']; w=meta['width']; h=meta['height']; duration=meta['duration']
        if codec in ('hevc','h265','av1','vp9') and (not bitrate or bitrate < (18_000_000 if w>=3840 else 9_000_000 if w>=1920 else 5_000_000)):
            return {'status':'Ready','reason':f'{codec.upper()} encoding appears reasonably efficient ({w}×{h}); leave it unless you have a specific target.'}
        threshold=22_000_000 if w>=3840 else 12_000_000 if w>=1920 else 7_000_000 if w>=1280 else 4_000_000
        if (bitrate and bitrate>threshold) or (duration>0 and size/duration>threshold/8*1.15):
            estimated_bps=bitrate or int(size*8/max(duration,1)); return {'status':'Compress','reason':f'High bitrate for {w}×{h} ({human_size(estimated_bps//8)}/s estimate); a test encode may reduce storage.'}
        if size>500*1024*1024 and codec in ('h264','avc1','mpeg4','mpeg2video'):
            return {'status':'Review','reason':f'Large {human_size(size)} file; compare a short test encode before processing.'}
        return {'status':'Ready','reason':f'{codec.upper()} at {w}×{h}; no strong metadata signal for re-encoding.'}

    def analyze_library(self):
        if not self.files: messagebox.showinfo('No media','Open and scan a media folder first.'); return
        if self.analysis_running: return
        self.analysis_running=True; self.analysis_cancel=False; snapshot=[dict(x) for x in self.files]
        self.analysis_status.set(f'Analyzing {len(snapshot):,} media files…')
        def work():
            results=[]
            try:
                with self._db_connect() as db:
                    db.execute('CREATE TABLE IF NOT EXISTS analysis_cache (path TEXT PRIMARY KEY, size INTEGER, mtime REAL, status TEXT, reason TEXT, analyzed_at TEXT)')
                    cached={r[0]:(r[1],r[2],r[3],r[4]) for r in db.execute('SELECT path,size,mtime,status,reason FROM analysis_cache')}
            except sqlite3.Error: cached={}
            for i,item in enumerate(snapshot,1):
                if self.analysis_cancel: break
                previous=cached.get(item['path'])
                if previous and previous[0]==item['size'] and abs(float(previous[1])-float(item['mtime']))<0.001:
                    result={'status':previous[2],'reason':previous[3]}
                else:
                    try: result=self._analyze_one(item)
                    except Exception as e: result={'status':'Review','reason':str(e)[:300]}
                results.append((item['path'],result,item['size'],item['mtime']))
                if i%100==0: self.root.after(0,lambda n=i,total=len(snapshot):self.analysis_status.set(f'Analyzed {n:,} of {total:,} files (unchanged results reused)…'))
            self.root.after(0,self._finish_analysis,results,len(snapshot))
        threading.Thread(target=work,daemon=True,name='SmartAnalyzer').start()

    def _finish_analysis(self,results,total):
        by_path={p:r for p,r,_,_ in results}
        for item in self.files:
            if item['path'] in by_path:
                item['status']=by_path[item['path']]['status']; item['reason']=by_path[item['path']]['reason']
        try:
            with self._db_connect() as db:
                db.executemany('UPDATE media SET status=? WHERE path=?',[(r['status'],p) for p,r,_,_ in results])
                db.execute('CREATE TABLE IF NOT EXISTS analysis_cache (path TEXT PRIMARY KEY, size INTEGER, mtime REAL, status TEXT, reason TEXT, analyzed_at TEXT)')
                stamp=datetime.now().isoformat(timespec='seconds')
                db.executemany('INSERT INTO analysis_cache(path,size,mtime,status,reason,analyzed_at) VALUES(?,?,?,?,?,?) ON CONFLICT(path) DO UPDATE SET size=excluded.size,mtime=excluded.mtime,status=excluded.status,reason=excluded.reason,analyzed_at=excluded.analyzed_at',[(p,size,mtime,r['status'],r['reason'],stamp) for p,r,size,mtime in results])
        except sqlite3.Error as e: self.status.set('Analysis completed but database update failed: '+str(e))
        self.analysis_running=False; self.refresh_list(); self.update_dashboard()
        c={k:sum(1 for _,r,_,_ in results if r['status']==k) for k in ('Ready','Compress','Review')}
        self.analysis_status.set(f'Analysis complete: {len(results):,}/{total:,} | Ready {c["Ready"]:,} | Compress {c["Compress"]:,} | Review {c["Review"]:,}')
        self.status.set('Smart analysis complete. Recommendations are metadata-based; review uncertain files before batch processing.')

    def queue_recommended(self):
        targets=[x for x in self.files if x.get('status')=='Compress']
        if not targets: messagebox.showinfo('Nothing recommended','Run Analyze Library first, or no files currently meet the recommendation rules.'); return
        if not messagebox.askyesno('Queue recommended files',f'Queue {len(targets):,} recommended file(s)? Originals will remain untouched by default.'):
            return
        for item in targets: self.enqueue({'path':item['path'],'task':'compress'})
        self.status.set(f'Queued {len(targets):,} recommended file(s).')

    def load_video_for_trim(self):
        items=self.selected_items()
        if not items or items[0]['ext'] not in VIDEO_EXTS:
            messagebox.showinfo('Select a video','Select a video in Library first.'); return
        self.current=items[0]; self.video_source_var.set(items[0]['path']); self.video_trim_status.set('Ready to trim. Enter start and end times in seconds.')
        self.nb.select(self.video_studio)

    def trim_video(self):
        path=self.video_source_var.get()
        if not os.path.isfile(path): messagebox.showinfo('No video','Select a video in Library and load it first.'); return
        try:
            start=float(self.trim_start_var.get() or 0); end=float(self.trim_end_var.get())
            if start<0 or end<=start: raise ValueError('End time must be greater than start time.')
        except Exception as e: messagebox.showerror('Invalid trim range',str(e)); return
        if not ffmpeg_path() or not ffprobe_path(): messagebox.showerror('FFmpeg tools missing','FFmpeg and FFprobe are required for verified video trimming.'); return
        dest=self.unique_path(os.path.join(os.path.dirname(path),Path(path).stem+'_trimmed.mp4'))
        crf=int(self.video_crf.get())
        self.video_trim_status.set('Trimming video in the background…')
        def work():
            temp=dest+'.partial.mp4'
            try:
                rotation=self.video_rotation.get()
                filters=[]
                if rotation=='90°': filters.append('transpose=1')
                elif rotation=='180°': filters.extend(['hflip','vflip'])
                elif rotation=='270°': filters.append('transpose=2')
                ratio_map={'1:1':1.0,'4:5':4/5,'3:2':3/2,'16:9':16/9}
                ratio=ratio_map.get(self.video_crop_ratio.get())
                if ratio: filters.append(f"crop='min(iw,ih*{ratio:.8f})':'min(ih,iw/{ratio:.8f})'")
                speed=float(self.video_speed.get().replace('x',''))
                if speed!=1.0: filters.append(f'setpts=PTS/{speed:g}')
                cmd=[ffmpeg_path(),'-y','-hide_banner','-loglevel','error','-ss',str(start),'-i',path,'-t',str(end-start),'-map','0:v:0','-c:v','libx264','-crf',str(crf),'-preset','medium']
                if filters: cmd.extend(['-vf',','.join(filters)])
                if self.video_audio.get()=='Keep audio':
                    cmd.extend(['-map','0:a?','-c:a','aac','-b:a','160k'])
                    if speed!=1.0:
                        audio_speed=speed; atempo=[]
                        while audio_speed<0.5: atempo.append('atempo=0.5'); audio_speed/=0.5
                        while audio_speed>2.0: atempo.append('atempo=2.0'); audio_speed/=2.0
                        atempo.append(f'atempo={audio_speed:g}')
                        cmd.extend(['-af',','.join(atempo)])
                else:
                    cmd.extend(['-an'])
                cmd.extend(['-movflags','+faststart',temp])
                proc=subprocess.run(cmd,capture_output=True,text=True,timeout=60*60)
                if proc.returncode: raise RuntimeError(proc.stderr[-1500:] or 'FFmpeg trim failed.')
                probe=subprocess.run([ffprobe_path(),'-v','error','-show_entries','format=duration:stream=codec_type','-of','json',temp],capture_output=True,text=True,timeout=40)
                data=json.loads(probe.stdout or '{}') if probe.returncode==0 else {}
                if float(data.get('format',{}).get('duration') or 0)<=0 or not any(x.get('codec_type')=='video' for x in data.get('streams',[])): raise RuntimeError('Trimmed output failed verification.')
                os.replace(temp,dest); result='Trim export completed: '+dest
            except Exception as e: result='Trim failed: '+str(e)
            finally:
                try:
                    if os.path.exists(temp): os.remove(temp)
                except OSError: pass
            self.root.after(0,self.video_trim_status.set,result)
        threading.Thread(target=work,daemon=True,name='VideoTrim').start()

    def retry_failed(self):
        pending=self.last_failed[:]; self.last_failed=[]
        for j in pending:self.enqueue(j.copy())
        self.status.set(f'Retrying {len(pending)} failed job(s)')
    def clear_history(self):
        self.jobs_tree.delete(*self.jobs_tree.get_children()); self.history.clear(); self.last_failed.clear()
        try:
            with self._db_connect() as db: db.execute("DELETE FROM jobs WHERE state IN ('done','failed','skipped')")
        except sqlite3.Error as e:
            self.status.set(f'Could not clear saved history: {e}')

    def find_duplicates(self):
        if not self.files: messagebox.showinfo('No files','Open a folder first.'); return
        # Only hash same-size candidates; different sizes cannot be byte-identical.
        size_buckets={}
        for item in self.files: size_buckets.setdefault(item['size'],[]).append(item['path'])
        candidates=[p for group in size_buckets.values() if len(group)>1 for p in group]
        buckets={}
        for path in candidates:
            try:
                h=hashlib.sha256()
                with open(path,'rb') as f:
                    for chunk in iter(lambda:f.read(1024*1024),b''): h.update(chunk)
                buckets.setdefault((os.path.getsize(path),h.hexdigest()),[]).append(path)
            except OSError: pass
        groups=[v for v in buckets.values() if len(v)>1]
        self._show_text_report('Exact duplicates', '\n\n'.join('\n'.join(g) for g in groups) if groups else 'No exact duplicates found.')

    def find_visual_duplicates(self):
        if not cv2 or np is None:
            messagebox.showinfo('OpenCV required','Install the optional OpenCV dependency to find visually similar photos.'); return
        hashes=[]
        for item in self.files:
            if item['ext'] not in PHOTO_EXTS: continue
            try:
                image=cv2.imread(item['path'],cv2.IMREAD_GRAYSCALE)
                if image is None: continue
                small=cv2.resize(image,(32,32),interpolation=cv2.INTER_AREA)
                dct=cv2.dct(np.float32(small))[:8,:8]
                median=float(np.median(dct.flatten()[1:]))
                value=0
                for bit in (dct>median).flatten(): value=(value<<1)|int(bit)
                hashes.append((item['path'],value))
            except Exception: pass
        def distance(a,b): return (a^b).bit_count()
        root=None; groups=[]
        for path,value in hashes:
            if root is None:
                group=[path]; groups.append(group)
                root={'value':value,'group':group,'children':{}}
                continue
            matches=[]; stack=[root]
            while stack:
                node=stack.pop(); d=distance(value,node['value'])
                if d<=5 and node['group'] not in matches: matches.append(node['group'])
                stack.extend(child for edge,child in node['children'].items() if max(0,d-5)<=edge<=d+5)
            if matches:
                target=matches[0]
                for group in matches[1:]:
                    if group is not target:
                        target.extend(x for x in group if x not in target)
                        if group in groups: groups.remove(group)
                target.append(path)
            else:
                target=[path]; groups.append(target)
            node=root
            while True:
                d=distance(value,node['value'])
                if d==0: break
                child=node['children'].get(d)
                if child is None:
                    node['children'][d]={'value':value,'group':target,'children':{}}
                    break
                node=child
        found=[g for g in groups if len(g)>1]
        self._show_text_report('Perceptual photo matches','\n\n'.join('\n'.join(g) for g in found) if found else 'No close visual matches found.')

    def _show_text_report(self,title,body):
        win=tk.Toplevel(self.root); win.title(title); win.geometry('850x550'); txt=tk.Text(win,bg=PANEL,fg=TEXT,wrap='word'); txt.pack(fill='both',expand=True); txt.insert('1.0',body); txt.config(state='disabled')

    def batch_rename(self):
        items=self.selected_items()
        if not items: messagebox.showinfo('Select files','Select files in Library first.'); return
        pattern=simpledialog.askstring('Batch rename','New base name. Use {name}, {index}, {date}. Example: {date}_{folder}_{name}_{resolution}_{index}',parent=self.root)
        if not pattern:return
        examples=[]
        for i,x in enumerate(items[:8],1):
            pp=x['path']; st=Path(pp).stem; stamp=datetime.fromtimestamp(os.path.getmtime(pp)).strftime('%Y%m%d'); resolution=self.get_dimensions(pp).replace('×','x'); preview=pattern.replace('{name}',st).replace('{index}',f'{i:03d}').replace('{date}',stamp).replace('{folder}',Path(pp).parent.name).replace('{ext}',Path(pp).suffix.lstrip('.')).replace('{resolution}',resolution)
            examples.append(f'{Path(pp).name}  →  {safe_name(preview)+Path(pp).suffix}')
        extra=f'\n… and {len(items)-8:,} more file(s)' if len(items)>8 else ''
        if not messagebox.askyesno('Confirm batch rename',f'Rename {len(items):,} file(s)?\n\n'+'\n'.join(examples)+extra,parent=self.root): return
        for i,x in enumerate(items,1):
            p=x['path']; stem=Path(p).stem; stamp=datetime.fromtimestamp(os.path.getmtime(p)).strftime('%Y%m%d'); dim=self.get_dimensions(p).replace('×','x'); folder=Path(p).parent.name; value=pattern.replace('{name}',stem).replace('{index}',f'{i:03d}').replace('{date}',stamp).replace('{folder}',folder).replace('{ext}',Path(p).suffix.lstrip('.')).replace('{resolution}',dim); dest=self.unique_path(os.path.join(os.path.dirname(p),safe_name(value)+Path(p).suffix))
            try: os.rename(p,dest); x['path']=dest; x['name']=os.path.basename(dest)
            except OSError as e: self.status.set(f'Rename failed: {e}')
        self.scan()
    def contact_sheet(self):
        if not Image: messagebox.showinfo('Pillow required','Install Pillow first.'); return
        pics=[x['path'] for x in self.files if x['ext'] in PHOTO_EXTS]
        if not pics: messagebox.showinfo('No photos','No photos in this folder.'); return
        if len(pics)>400 and not messagebox.askyesno('Large contact sheet',f'{len(pics):,} photos found. Create a contact sheet from the first 400 to keep memory use predictable?',parent=self.root): return
        if len(pics)>400: pics=pics[:400]
        dest=filedialog.asksaveasfilename(defaultextension='.jpg',filetypes=[('JPEG','*.jpg')],initialfile='contact_sheet.jpg')
        if not dest:return
        thumb_w,thumb_h=180,140; cell_h=thumb_h+38; cols=4; rows=math.ceil(len(pics)/cols); sheet=Image.new('RGB',(cols*thumb_w,rows*cell_h),(30,34,40))
        from PIL import ImageDraw
        draw=ImageDraw.Draw(sheet)
        for i,p in enumerate(pics):
            try:
                im=load_photo_pixels(p).convert('RGB'); im.thumbnail((thumb_w-12,thumb_h-12)); x=(i%cols)*thumb_w+(thumb_w-im.width)//2; y=(i//cols)*cell_h+(thumb_h-im.height)//2; sheet.paste(im,(x,y)); draw.text(((i%cols)*thumb_w+5,(i//cols)*cell_h+thumb_h+3),Path(p).name[:26],fill='white')
            except Exception:pass
        sheet.save(dest,quality=90); self.status.set('Contact sheet saved: '+dest)
    def metadata_report(self):
        if not self.files:return
        dest=filedialog.asksaveasfilename(defaultextension='.csv',filetypes=[('CSV','*.csv')],initialfile='media_metadata.csv')
        if not dest:return
        with open(dest,'w',newline='',encoding='utf-8-sig') as f:
            w=csv.writer(f); w.writerow(['path','name','extension','bytes','human_size','dimensions','modified']);
            for x in self.files:w.writerow([x['path'],x['name'],x['ext'],x['size'],human_size(x['size']),self.get_dimensions(x['path']),datetime.fromtimestamp(x['mtime']).isoformat()])
        self.status.set('Metadata report saved: '+dest)
    def storage_report(self):
        totals={}; count={}
        for x in self.files: totals[x['ext']]=totals.get(x['ext'],0)+x['size']; count[x['ext']]=count.get(x['ext'],0)+1
        self._show_text_report('Storage analyzer','\n'.join(f'{ext}: {count[ext]} files — {human_size(size)}' for ext,size in sorted(totals.items(),key=lambda kv:kv[1],reverse=True)) or 'No files.')
    def compare_folders(self):
        a=filedialog.askdirectory(title='Choose first folder')
        if not a:return
        b=filedialog.askdirectory(title='Choose second folder')
        if not b:return
        def index(folder):
            out={}
            for root,_,files in os.walk(folder):
                for n in files:
                    p=os.path.join(root,n)
                    try:out[os.path.relpath(p,folder)]=os.path.getsize(p)
                    except OSError:pass
            return out
        x,y=index(a),index(b); only_a=sorted(set(x)-set(y)); only_b=sorted(set(y)-set(x)); diff=sorted(k for k in set(x)&set(y) if x[k]!=y[k]); body=f'Only in first folder ({len(only_a)}):\n'+'\n'.join(only_a[:500])+f'\n\nOnly in second ({len(only_b)}):\n'+'\n'.join(only_b[:500])+f'\n\nDifferent sizes ({len(diff)}):\n'+'\n'.join(f'{k}: {human_size(x[k])} vs {human_size(y[k])}' for k in diff[:500]); self._show_text_report('Folder comparison',body)
    def restore_backup(self):
        folder=filedialog.askdirectory(title='Choose folder containing .mediastudio_backups')
        if not folder:return
        backup=os.path.join(folder,'.vendettaeditor_backups')
        if not os.path.isdir(backup): backup=os.path.join(folder,'.mediastudio_backups')
        if not os.path.isdir(backup):messagebox.showinfo('No backups','No VendettaEditor backup folder found.');return
        files=[p for p in Path(backup).iterdir() if p.is_file()]
        if not files:messagebox.showinfo('No backups','Backup folder is empty.');return
        target=filedialog.askdirectory(title='Choose restore destination')
        if not target:return
        restored=0
        for p in files:
            dest=self.unique_path(os.path.join(target,p.name)); shutil.copy2(p,dest); restored+=1
        messagebox.showinfo('Restore complete',f'Restored {restored} file(s) to:\n{target}')

    def _rename_one(self,path,dest): os.rename(path,dest); return dest
    def _poll_queue(self):
        if self.worker_alive:self.root.after(700,self._poll_queue)
    def close(self):
        self.worker_alive=False; self._scan_token += 1
        self.root.destroy()


def main():
    root=tk.Tk(); MediaStudio(root); root.mainloop()

if __name__=='__main__': main()
