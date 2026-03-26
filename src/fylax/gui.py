"""
Fylax - Smart File Organization Utility
Author: John Tocci

GUI interface for the file organization utility.
"""

import os
import json
import threading
import queue
from typing import Any, Dict, Optional, Tuple, List
import tkinter as tk
from tkinter import ttk

import customtkinter as ctk
from tkinter import filedialog, messagebox

# Import engine (package-relative if run as module, else local)
try:
    from .main import organize_folder, undo_last_operation, get_available_profiles, get_active_profile_name, get_profile_data, save_profile, delete_profile, set_active_profile, find_duplicate_files, handle_duplicates
except Exception:  # pragma: no cover - fallback when run directly
    from main import organize_folder, undo_last_operation, get_available_profiles, get_active_profile_name, get_profile_data, save_profile, delete_profile, set_active_profile, find_duplicate_files, handle_duplicates  # type: ignore

APP_NAME = "Fylax"
APP_ID = "com.fylax.app"
# Use icons from the assets folder
ASSETS_DIR = os.path.join(os.path.dirname(os.path.dirname(__file__)), "assets")
ICON_PATH = os.path.join(ASSETS_DIR, "app.ico")
ICON_PNG_PATH = os.path.join(ASSETS_DIR, "app.png")


class EnhancedPreviewDialog:
    """Dialog for enhanced dry-run preview with file selection."""
    
    def __init__(self, parent, preview_results: Dict[str, list]):
        self.parent = parent
        self.preview_results = preview_results
        self.selected_files = set()  # Files selected for organization
        self.dialog = None
        self.result = False  # True if user chooses to proceed
        
    def show(self) -> bool:
        """Show the preview dialog and return True if user wants to proceed."""
        self.dialog = ctk.CTkToplevel(self.parent)
        self.dialog.title("整理预览")
        self.dialog.geometry("800x600")
        self.dialog.transient(self.parent)
        self.dialog.grab_set()
        
        # Make dialog modal
        self.dialog.protocol("WM_DELETE_WINDOW", self._on_cancel)
        
        self._build_preview_ui()
        
        # Center the dialog
        self.dialog.update_idletasks()
        x = (self.dialog.winfo_screenwidth() // 2) - (800 // 2)
        y = (self.dialog.winfo_screenheight() // 2) - (600 // 2)
        self.dialog.geometry(f"800x600+{x}+{y}")
        
        # Wait for dialog to close
        self.parent.wait_window(self.dialog)
        
        return self.result
        
    def _build_preview_ui(self):
        """Build the preview dialog UI."""
        self.dialog.grid_rowconfigure(1, weight=1)
        self.dialog.grid_columnconfigure(0, weight=1)
        
        # Header
        header = ctk.CTkFrame(self.dialog)
        header.grid(row=0, column=0, sticky="ew", padx=10, pady=(10, 5))
        header.grid_columnconfigure(1, weight=1)
        
        ctk.CTkLabel(header, text="整理预览", font=("Segoe UI", 16, "bold")).grid(row=0, column=0, sticky="w", padx=10, pady=10)
        
        # Summary
        would_moved = self.preview_results.get('would-moved', [])
        would_copied = self.preview_results.get('would-copied', [])
        skipped = self.preview_results.get('skipped', [])
        
        summary_text = f"待整理文件: {len(would_moved + would_copied)}，已跳过: {len(skipped)}"
        ctk.CTkLabel(header, text=summary_text).grid(row=0, column=1, sticky="e", padx=10, pady=10)
        
        # Tree view frame
        tree_frame = ctk.CTkFrame(self.dialog)
        tree_frame.grid(row=1, column=0, sticky="nsew", padx=10, pady=5)
        tree_frame.grid_rowconfigure(0, weight=1)
        tree_frame.grid_columnconfigure(0, weight=1)
        
        # Create tree view with tkinter (customtkinter doesn't have treeview)
        style = ttk.Style()
        style.theme_use('clam')
        
        tree_container = tk.Frame(tree_frame, bg=tree_frame._fg_color[1])
        tree_container.grid(row=0, column=0, sticky="nsew", padx=5, pady=5)
        tree_container.grid_rowconfigure(0, weight=1)
        tree_container.grid_columnconfigure(0, weight=1)
        
        self.tree = ttk.Treeview(tree_container, show="tree headings", selectmode="none")
        self.tree.grid(row=0, column=0, sticky="nsew")
        
        # Scrollbars
        v_scroll = ttk.Scrollbar(tree_container, orient="vertical", command=self.tree.yview)
        v_scroll.grid(row=0, column=1, sticky="ns")
        self.tree.configure(yscrollcommand=v_scroll.set)
        
        h_scroll = ttk.Scrollbar(tree_container, orient="horizontal", command=self.tree.xview)
        h_scroll.grid(row=1, column=0, sticky="ew")
        self.tree.configure(xscrollcommand=h_scroll.set)
        
        # Configure tree columns
        self.tree["columns"] = ("action", "destination")
        self.tree.column("#0", width=300, minwidth=200)
        self.tree.column("action", width=100, minwidth=80)
        self.tree.column("destination", width=300, minwidth=200)
        
        self.tree.heading("#0", text="文件")
        self.tree.heading("action", text="操作")
        self.tree.heading("destination", text="目标目录")
        
        self._populate_tree()
        
        # Control buttons
        button_frame = ctk.CTkFrame(self.dialog)
        button_frame.grid(row=2, column=0, sticky="ew", padx=10, pady=(5, 10))
        button_frame.grid_columnconfigure(1, weight=1)
        
        ctk.CTkButton(button_frame, text="全选", width=100, command=self._select_all).grid(row=0, column=0, padx=(10, 5), pady=10)
        ctk.CTkButton(button_frame, text="全不选", width=100, command=self._select_none).grid(row=0, column=1, padx=5, pady=10)
        
        ctk.CTkButton(button_frame, text="取消", width=100, command=self._on_cancel).grid(row=0, column=2, padx=(5, 10), pady=10)
        ctk.CTkButton(button_frame, text="按所选继续", width=160, command=self._on_proceed).grid(row=0, column=3, padx=(5, 10), pady=10)
        
    def _populate_tree(self):
        """Populate the tree view with preview data."""
        # Group files by destination folder
        destinations = {}
        
        for file, dest in self.preview_results.get('would-moved', []):
            if dest not in destinations:
                destinations[dest] = {'moved': [], 'copied': []}
            destinations[dest]['moved'].append(file)
            
        for file, dest in self.preview_results.get('would-copied', []):
            if dest not in destinations:
                destinations[dest] = {'moved': [], 'copied': []}
            destinations[dest]['copied'].append(file)
        
        # Add skipped files
        if self.preview_results.get('skipped'):
            destinations['[SKIPPED]'] = {'moved': [], 'copied': [], 'skipped': []}
            for file, _ in self.preview_results.get('skipped', []):
                destinations['[SKIPPED]']['skipped'] = destinations['[SKIPPED]'].get('skipped', [])
                destinations['[SKIPPED]']['skipped'].append(file)
        
        # Populate tree
        for dest_folder, actions in sorted(destinations.items()):
            if dest_folder == '[SKIPPED]':
                folder_node = self.tree.insert("", "end", text=dest_folder, values=("", ""), open=True)
                for file in sorted(actions.get('skipped', [])):
                    self.tree.insert(folder_node, "end", text=f"📄 {file}", values=("skipped", ""), tags=("skipped",))
            else:
                folder_node = self.tree.insert("", "end", text=f"📁 {dest_folder}", values=("", ""), open=True)
                
                for file in sorted(actions.get('moved', [])):
                    file_node = self.tree.insert(folder_node, "end", text=f"📄 {file}", 
                                                values=("move", dest_folder), tags=("file", "move"))
                    self.selected_files.add(file_node)  # Default to selected
                    
                for file in sorted(actions.get('copied', [])):
                    file_node = self.tree.insert(folder_node, "end", text=f"📄 {file}", 
                                                values=("copy", dest_folder), tags=("file", "copy"))
                    self.selected_files.add(file_node)  # Default to selected
        
        # Configure tags for styling
        self.tree.tag_configure("skipped", foreground="gray")
        
        # Bind click events for selection
        self.tree.bind("<Button-1>", self._on_tree_click)
        
        self._update_tree_display()
        
    def _on_tree_click(self, event):
        """Handle tree item clicks for selection."""
        item = self.tree.identify('item', event.x, event.y)
        if item and "file" in self.tree.item(item, "tags"):
            if item in self.selected_files:
                self.selected_files.remove(item)
            else:
                self.selected_files.add(item)
            self._update_tree_display()
            
    def _update_tree_display(self):
        """Update tree display to show selected/unselected state."""
        for item in self.tree.get_children():
            self._update_item_display(item)
            
    def _update_item_display(self, item):
        """Update display for a tree item and its children."""
        if "file" in self.tree.item(item, "tags"):
            # Update file item display
            text = self.tree.item(item, "text")
            if item in self.selected_files:
                if not text.startswith("✓ "):
                    text = "✓ " + text
                    self.tree.item(item, text=text)
            else:
                if text.startswith("✓ "):
                    text = text[2:]
                    self.tree.item(item, text=text)
                    
        # Update children
        for child in self.tree.get_children(item):
            self._update_item_display(child)
            
    def _select_all(self):
        """Select all files for organization."""
        for item in self.tree.get_children():
            self._select_item_recursive(item, True)
        self._update_tree_display()
        
    def _select_none(self):
        """Deselect all files."""
        self.selected_files.clear()
        self._update_tree_display()
        
    def _select_item_recursive(self, item, select: bool):
        """Recursively select/deselect items."""
        if "file" in self.tree.item(item, "tags"):
            if select:
                self.selected_files.add(item)
            else:
                self.selected_files.discard(item)
                
        for child in self.tree.get_children(item):
            self._select_item_recursive(child, select)
            
    def _on_proceed(self):
        """User chose to proceed with selected files."""
        if not self.selected_files:
            messagebox.showwarning("未选择文件", "请至少选择一个要整理的文件。")
            return
            
        # Store selected files for later use
        self.result = True
        self.dialog.destroy()
        
    def _on_cancel(self):
        """User cancelled the operation."""
        self.result = False
        self.dialog.destroy()
        
    def get_selected_files(self) -> set:
        """Get the set of selected file tree items."""
        return self.selected_files


class OrganizerApp(ctk.CTk):
    def __init__(self) -> None:
        super().__init__()
        self._enable_windows_dpi_awareness()
        self._set_windows_appusermodel_id(APP_ID)
        self._set_app_icon()

        self.title(APP_NAME)
        self.geometry("1020x720")
        self.minsize(960, 600)

        ctk.set_appearance_mode("System")
        ctk.set_default_color_theme("blue")

        self._init_fonts()

        # Worker + UI queue
        self._worker: Optional[threading.Thread] = None
        self._queue: "queue.Queue[Tuple[str, Optional[str], str, Optional[str]]]" = queue.Queue()

        # Vars
        self.path_var = ctk.StringVar(value=os.path.expanduser("~"))
        self.include_var = ctk.BooleanVar(value=True)
        self.dryrun_var = ctk.BooleanVar(value=True)
        self.skip_hidden_var = ctk.BooleanVar(value=True)
        self.preserve_tree_var = ctk.BooleanVar(value=False)
        self.mode_var = ctk.StringVar(value="move")
        self.unknown_var = ctk.StringVar(value="")
        self.min_age_var = ctk.IntVar(value=0)
        self.min_age_label_var = ctk.StringVar(value="0天")
        # Target root directory
        self.target_root_var = ctk.StringVar(value="")
        # Junk deletion
        self.delete_junk_var = ctk.BooleanVar(value=False)
        self.junk_age_var = ctk.IntVar(value=14)
        self.junk_age_label_var = ctk.StringVar(value="14天")
        
        # Profile management
        self.active_profile_var = ctk.StringVar(value=get_active_profile_name())
        
        # Duplicate detection
        self.duplicate_action_var = ctk.StringVar(value="move_to_folder")
        self.duplicate_folder_var = ctk.StringVar(value="Duplicates")
        self.duplicate_min_size_var = ctk.IntVar(value=1)  # 1 KB minimum
        self.duplicate_keep_var = ctk.StringVar(value="first")

        # Auto monitor mode
        self.auto_mode_var = ctk.BooleanVar(value=False)
        self._auto_monitoring = False
        self._auto_stop_requested = False
        self._auto_poll_interval_ms = 10000
        self._auto_poll_after_id: Optional[str] = None
        self._auto_start_pending = False
        self._prev_dryrun_before_final = True
        self._auto_undo_start_count = 0
        self._auto_undo_target_count: Optional[int] = None
        self._auto_lock_widgets: List[Any] = []

        # Build UI
        self._build_ui()
        self.after(120, self._drain_queue_periodic)

    # ---------- Windows helpers ----------
    def _enable_windows_dpi_awareness(self) -> None:
        if os.name != 'nt':
            return
        try:
            import ctypes
            try:
                ctypes.windll.shcore.SetProcessDpiAwareness(2)
            except Exception:
                ctypes.windll.user32.SetProcessDPIAware()
        except Exception:
            pass

    def _set_windows_appusermodel_id(self, app_id: str) -> None:
        if os.name != 'nt':
            return
        try:
            import ctypes
            ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID(app_id)
        except Exception:
            pass

    def _set_app_icon(self) -> None:
        # Prefer .ico on Windows; ensure robust PNG fallback everywhere
        ico_exists = os.path.exists(ICON_PATH)
        png_exists = os.path.exists(ICON_PNG_PATH)

        # 1) Try .ico with iconbitmap (mostly Windows)
        ico_applied = False
        if ico_exists:
            try:
                self.iconbitmap(ICON_PATH)
                ico_applied = True
            except Exception:
                ico_applied = False

        # 2) Fallback or additionally set PNG via iconphoto (works cross-platform)
        if png_exists:
            try:
                # Keep a reference to avoid GC
                self._icon_photo = tk.PhotoImage(file=ICON_PNG_PATH)
                self.iconphoto(True, self._icon_photo)
            except Exception:
                pass

        # Windows taskbar and Alt-Tab icon via WinAPI
        if os.name == 'nt' and ico_exists:
            try:
                import ctypes
                LR_LOADFROMFILE = 0x0010
                IMAGE_ICON = 1
                big = ctypes.windll.user32.LoadImageW(0, ICON_PATH, IMAGE_ICON, 256, 256, LR_LOADFROMFILE)
                small = ctypes.windll.user32.LoadImageW(0, ICON_PATH, IMAGE_ICON, 32, 32, LR_LOADFROMFILE)
                WM_SETICON = 0x0080
                GCL_HICON = -14
                GCL_HICONSM = -34
                hwnd = self.winfo_id()
                if big:
                    ctypes.windll.user32.SendMessageW(hwnd, WM_SETICON, 1, big)
                if small:
                    ctypes.windll.user32.SendMessageW(hwnd, WM_SETICON, 0, small)
                try:
                    if big:
                        ctypes.windll.user32.SetClassLongPtrW(hwnd, GCL_HICON, big)
                    if small:
                        ctypes.windll.user32.SetClassLongPtrW(hwnd, GCL_HICONSM, small)
                except Exception:
                    pass
            except Exception:
                pass

    # ---------- Fonts ----------
    def _init_fonts(self) -> None:
        self.font_title = ("Segoe UI", 20, "bold")
        self.font_heading = ("Segoe UI", 15, "bold")
        self.font_body = ("Segoe UI", 13)
        self.font_small = ("Segoe UI", 11)

    # ---------- Build UI ----------
    def _build_ui(self) -> None:
        self.grid_rowconfigure(0, weight=1)
        self.grid_columnconfigure(0, weight=1)

        top = ctk.CTkFrame(self, corner_radius=0)
        top.grid(row=0, column=0, sticky="nsew")
        top.grid_rowconfigure(1, weight=1)
        top.grid_columnconfigure(0, weight=1)

        # Header
        header = ctk.CTkFrame(top, corner_radius=0)
        header.grid(row=0, column=0, sticky="ew")
        header.grid_columnconfigure(0, weight=1)
        ctk.CTkLabel(header, text=APP_NAME, font=self.font_title).grid(row=0, column=0, sticky="w", padx=14, pady=10)
        ctk.CTkButton(header, text="关于", width=80, command=self._open_about).grid(row=0, column=1, padx=12, pady=10)

        # Tabs
        tabs = ctk.CTkTabview(top)
        tabs.grid(row=1, column=0, sticky="nsew", padx=10, pady=0)
        for name in ("整理", "规则", "设置"):
            tabs.add(name)
        self.tabs = tabs

        # Organize tab
        self._build_tab_organize(tabs.tab("整理"))
        # self._build_tab_duplicates(tabs.tab("重复文件"))  # 暂时注释掉重复文件tab
        self._build_tab_rules(tabs.tab("规则"))
        self._build_tab_settings(tabs.tab("设置"))

    def _build_tab_organize(self, root: ctk.CTkFrame) -> None:
        self._auto_lock_widgets = []

        def _register_lock_widget(widget: object) -> None:
            self._auto_lock_widgets.append(widget)

        root.grid_rowconfigure(1, weight=0)
        root.grid_rowconfigure(2, weight=0)
        root.grid_rowconfigure(3, weight=1)
        root.grid_columnconfigure(0, weight=1)

        # 1) Choose folder
        row = ctk.CTkFrame(root, corner_radius=12)
        row.grid(row=0, column=0, sticky="ew", padx=14, pady=(10, 6))
        row.grid_columnconfigure(0, weight=1)
        row.grid_columnconfigure(1, weight=0)
        # Add drag-and-drop label
        drop_frame = ctk.CTkFrame(row, fg_color="transparent")
        drop_frame.grid(row=0, column=0, columnspan=3, sticky="ew", padx=10, pady=(5, 0))
        ctk.CTkLabel(drop_frame, text="💡 提示：可将文件夹拖放到这里，或使用“浏览”按钮", 
                font=("Segoe UI", 10), text_color=("gray50", "gray60")).grid(row=0, column=0, sticky="w")
        # 源目录输入区
        ctk.CTkLabel(row, text="源目录", font=("Segoe UI", 11)).grid(row=1, column=0, sticky="w", padx=(10, 0), pady=(2, 0), columnspan=2)
        self.path_entry = ctk.CTkEntry(row, textvariable=self.path_var, placeholder_text="请选择文件夹…",
              height=36, font=self.font_body)
        self.path_entry.grid(row=2, column=0, sticky="ew", padx=(10, 10), pady=(0, 4))
        self.btn_choose_folder = ctk.CTkButton(row, text="浏览", width=110, command=self._choose_folder)
        self.btn_choose_folder.grid(row=2, column=1, padx=(0, 10), pady=(0, 4))
        # 目标根目录输入区
        ctk.CTkLabel(row, text="目标根目录", font=("Segoe UI", 11)).grid(row=3, column=0, sticky="w", padx=(10, 0), pady=(2, 0), columnspan=2)
        self.target_root_entry = ctk.CTkEntry(row, textvariable=self.target_root_var, placeholder_text="留空为源目录", height=36, font=self.font_body)
        self.target_root_entry.grid(row=4, column=0, sticky="ew", padx=(10, 10), pady=(0, 8))
        self.btn_choose_target = ctk.CTkButton(row, text="浏览", width=110, command=self._choose_target_folder)
        self.btn_choose_target.grid(row=4, column=1, padx=(0, 10), pady=(0, 8))
        _register_lock_widget(self.path_entry)
        _register_lock_widget(self.target_root_entry)
        _register_lock_widget(self.btn_choose_folder)
        _register_lock_widget(self.btn_choose_target)
        # Enable drag and drop
        self._setup_drag_drop()

        # 2) Options
        opt = ctk.CTkFrame(root, corner_radius=12)
        opt.grid(row=1, column=0, sticky="ew", padx=14, pady=0)
        # 优化：只让滑块那一列拉伸，其余左对齐
        for i in range(5):
            opt.grid_columnconfigure(i, weight=0)
        opt.grid_columnconfigure(3, weight=1)  # 让滑块拉伸

        ctk.CTkLabel(opt, text="2) 选项", font=self.font_heading).grid(row=0, column=0, sticky="w", padx=2, pady=0, columnspan=10)
        # 第一行：4个Switch左对齐，间距均匀
        self.switch_include = ctk.CTkSwitch(opt, text="包含子文件夹", variable=self.include_var, height=22)
        self.switch_include.grid(row=1, column=0, padx=(2, 2), pady=0, sticky="w")
        self.switch_dryrun = ctk.CTkSwitch(opt, text="先预览再整理", variable=self.dryrun_var, height=22)
        self.switch_dryrun.grid(row=1, column=1, padx=2, pady=0, sticky="w")
        self.switch_skip_hidden = ctk.CTkSwitch(opt, text="跳过隐藏文件", variable=self.skip_hidden_var, height=22)
        self.switch_skip_hidden.grid(row=1, column=2, padx=2, pady=0, sticky="w")
        self.switch_preserve_tree = ctk.CTkSwitch(opt, text="保留子目录结构", variable=self.preserve_tree_var, height=22)
        self.switch_preserve_tree.grid(row=1, column=3, padx=(2, 0), pady=0, sticky="w")
        self.switch_auto_mode = ctk.CTkSwitch(opt, text="开启自动整理", variable=self.auto_mode_var, command=self._on_auto_toggle_changed, height=22)
        self.switch_auto_mode.grid(row=1, column=4, padx=2, pady=0, sticky="w")
        _register_lock_widget(self.switch_include)
        _register_lock_widget(self.switch_dryrun)
        _register_lock_widget(self.switch_skip_hidden)
        _register_lock_widget(self.switch_preserve_tree)
        _register_lock_widget(self.switch_auto_mode)
        # 用Frame+pack模拟flex布局
        flex_row = ctk.CTkFrame(opt, fg_color="transparent", height=26)
        flex_row.grid(row=2, column=0, columnspan=10, sticky="ew", padx=0, pady=0)
        opt.grid_rowconfigure(2, minsize=26)
        flex_row.pack_propagate(False)
        flex_row.grid_columnconfigure(0, weight=1)
        # 模式标签
        lbl_mode = ctk.CTkLabel(flex_row, text="模式")
        lbl_mode.pack(side="left", padx=(4, 2), pady=0)
        # move/copy按钮
        self.seg_mode = ctk.CTkSegmentedButton(flex_row, values=["move", "copy"], variable=self.mode_var, height=22)
        self.seg_mode.pack(side="left", padx=(0, 4), pady=0)
        # 兜底目录标签
        lbl_unknown = ctk.CTkLabel(flex_row, text="兜底目录")
        lbl_unknown.pack(side="left", padx=(0, 2), pady=0)
        # 兜底目录输入框
        self.entry_unknown = ctk.CTkEntry(flex_row, textvariable=self.unknown_var, placeholder_text="例如：杂项", width=300, height=22)
        self.entry_unknown.pack(side="left", padx=(0, 2), pady=0)
        self.btn_choose_unknown = ctk.CTkButton(flex_row, text="浏览", width=54, height=22, command=self._choose_unknown_folder)
        self.btn_choose_unknown.pack(side="left", padx=(0, 4), pady=0)
        # 文件年龄标签
        lbl_age = ctk.CTkLabel(flex_row, text="整理已存在多久的文件？")
        lbl_age.pack(side="left", padx=(0, 2), pady=0)
        # 滑块（自动拉伸）
        # 滑块自适应长度：小屏幕拉伸，大屏幕最大400px
        slider_frame = ctk.CTkFrame(flex_row, fg_color="transparent")
        slider_frame.pack(side="left", fill="x", expand=True, padx=(0, 2), pady=0)
        self.age_slider = ctk.CTkSlider(slider_frame, from_=0, to=30, number_of_steps=30, command=self._on_age_changed, height=16)
        self.age_slider.set(self.min_age_var.get())
        self.age_slider.pack(side="left", pady=0)
        lbl_age_val = ctk.CTkLabel(slider_frame, textvariable=self.min_age_label_var)
        lbl_age_val.pack(side="left", padx=(0, 0), pady=0)
        spacer = ctk.CTkFrame(slider_frame, width=1, fg_color="transparent")
        spacer.pack(side="left", fill="x", expand=True, pady=0)
        # pack布局+动态宽度限制
        def _update_slider_width(event=None):
            w = slider_frame.winfo_width()
            maxw = 200
            slider_w = min(w, maxw)
            self.age_slider.configure(width=slider_w)
        slider_frame.bind("<Configure>", _update_slider_width)
        _register_lock_widget(self.seg_mode)
        _register_lock_widget(self.entry_unknown)
        _register_lock_widget(self.btn_choose_unknown)
        _register_lock_widget(self.age_slider)
        # 天数标签
        

        # ctk.CTkLabel(opt, text="垃圾文件年龄（天）").grid(row=2, column=7, sticky="e", padx=(14, 8))
        # self.junk_age_slider = ctk.CTkSlider(
        #     opt, from_=7, to=60, number_of_steps=53,
        #     command=lambda v: (self.junk_age_var.set(int(float(v))), self.junk_age_label_var.set(str(int(float(v))) + 'd')))
        # self.junk_age_slider.set(self.junk_age_var.get())
        # self.junk_age_slider.grid(row=2, column=8, sticky="ew", padx=(0, 12))
        # ctk.CTkLabel(opt, textvariable=self.junk_age_label_var).grid(row=2, column=9, sticky="w")
        # self._update_junk_controls()

        # 3) Run
        run = ctk.CTkFrame(root, corner_radius=12)
        run.grid(row=2, column=0, sticky="ew", padx=14, pady=6)
        run.grid_columnconfigure(0, weight=1)
        self.progress = ctk.CTkProgressBar(run)
        self.progress.set(0)
        self.progress.grid(row=0, column=0, sticky="ew", padx=14, pady=(10, 6), columnspan=3)
        self.progress_label = ctk.CTkLabel(run, text="就绪", font=self.font_small, text_color=("gray25", "gray70"))
        self.progress_label.grid(row=0, column=2, sticky="e", padx=14)
        self.btn_start_organize = ctk.CTkButton(run, text="开始整理", width=140, height=38, command=self._on_organize_clicked)
        self.btn_start_organize.grid(row=1, column=0, sticky="w", padx=14, pady=(2, 10))
        self.btn_undo = ctk.CTkButton(run, text="撤销上次", width=120, height=38, command=self._on_undo_clicked)
        self.btn_undo.grid(row=1, column=1, padx=5, pady=(2, 10))
        self.btn_open_folder = ctk.CTkButton(run, text="打开文件夹", width=120,
                  command=lambda: os.startfile(self.path_var.get()) if os.name == 'nt' and os.path.isdir(self.path_var.get()) else None)
        self.btn_open_folder.grid(row=1, column=2, sticky="e", padx=14, pady=(2, 10))
        _register_lock_widget(self.btn_start_organize)
        _register_lock_widget(self.btn_undo)
        _register_lock_widget(self.btn_open_folder)

        # Console
        console = ctk.CTkFrame(root, corner_radius=12)
        console.grid(row=3, column=0, sticky="nsew", padx=14, pady=(6, 12))
        console.grid_rowconfigure(1, weight=1)
        console.grid_columnconfigure(0, weight=1)
        ctk.CTkLabel(console, text="活动日志", font=self.font_heading).grid(row=0, column=0, sticky="w", padx=14, pady=(8, 0))
        self.btn_clear_log = ctk.CTkButton(console, text="清空日志", width=100, command=self._clear_log)
        self.btn_clear_log.grid(row=0, column=1, padx=14, pady=(8, 0))
        _register_lock_widget(self.btn_clear_log)
        self.log = ctk.CTkTextbox(console, height=200, font=("Consolas", 12))
        self.log.grid(row=1, column=0, columnspan=2, sticky="nsew", padx=10, pady=10)
        self.log.insert("end", "已就绪。请配置选项后点击“开始整理”。\n")
        self.log.configure(state="disabled")

    def _build_tab_duplicates(self, root: ctk.CTkFrame) -> None:
        root.grid_rowconfigure(2, weight=1)
        root.grid_columnconfigure(0, weight=1)
        
        # 1) Folder selection (reuse from organize tab)
        folder_frame = ctk.CTkFrame(root, corner_radius=12)
        folder_frame.grid(row=0, column=0, sticky="ew", padx=14, pady=(10, 6))
        folder_frame.grid_columnconfigure(0, weight=1)
        
        ctk.CTkLabel(folder_frame, text="1) 选择要扫描重复文件的目录", font=self.font_heading).grid(row=0, column=0, sticky="w", padx=14, pady=(10, 2), columnspan=2)
        ctk.CTkEntry(folder_frame, textvariable=self.path_var, placeholder_text="请选择文件夹…",
                    height=36, font=self.font_body).grid(row=1, column=0, sticky="ew", padx=(14, 10), pady=(5, 10))
        ctk.CTkButton(folder_frame, text="浏览", width=110, command=self._choose_folder).grid(row=1, column=1, padx=(0, 14), pady=(5, 10))
        
        # 2) Duplicate detection options
        options_frame = ctk.CTkFrame(root, corner_radius=12)
        options_frame.grid(row=1, column=0, sticky="ew", padx=14, pady=6)
        options_frame.grid_columnconfigure(1, weight=1)
        
        ctk.CTkLabel(options_frame, text="2) 重复文件处理选项", font=self.font_heading).grid(row=0, column=0, sticky="w", padx=14, pady=(10, 2), columnspan=4)
        
        # Action selection
        ctk.CTkLabel(options_frame, text="操作方式：").grid(row=1, column=0, sticky="w", padx=(14, 8), pady=8)
        action_menu = ctk.CTkOptionMenu(options_frame, 
                   values=["move_to_folder", "delete", "skip"], 
                   variable=self.duplicate_action_var)
        action_menu.grid(row=1, column=1, sticky="w", padx=(0, 16), pady=2)

        ctk.CTkLabel(options_frame, text="保留哪一个：").grid(row=2, column=0, sticky="w", padx=(14, 8), pady=2)
        keep_menu = ctk.CTkOptionMenu(options_frame, 
                 values=["first", "shortest_path", "largest_path"],
                 variable=self.duplicate_keep_var,
                 width=140)
        keep_menu.grid(row=2, column=1, sticky="w", padx=(0, 16), pady=2)

        # Minimum file size
        ctk.CTkLabel(options_frame, text="最小大小（KB）：").grid(row=2, column=2, sticky="w", padx=(0, 8), pady=2)
        size_entry = ctk.CTkEntry(options_frame, textvariable=self.duplicate_min_size_var, width=120)
        size_entry.grid(row=2, column=3, sticky="w", padx=(0, 14), pady=2)
        
        # 3) Scan and results
        results_frame = ctk.CTkFrame(root, corner_radius=12)
        results_frame.grid(row=2, column=0, sticky="nsew", padx=14, pady=(6, 12))
        results_frame.grid_rowconfigure(2, weight=1)
        results_frame.grid_columnconfigure(0, weight=1)
        
        # Scan controls
        scan_controls = ctk.CTkFrame(results_frame)
        scan_controls.grid(row=0, column=0, sticky="ew", padx=10, pady=(10, 5))
        scan_controls.grid_columnconfigure(1, weight=1)
        
        ctk.CTkButton(scan_controls, text="扫描重复文件", width=140, height=38, command=self._scan_duplicates).grid(row=0, column=0, padx=(0, 10), pady=5)
        ctk.CTkButton(scan_controls, text="处理重复文件", width=140, height=38, command=self._handle_duplicates).grid(row=0, column=1, padx=10, pady=5)
        
        # Progress bar
        self.duplicate_progress = ctk.CTkProgressBar(results_frame)
        self.duplicate_progress.set(0)
        self.duplicate_progress.grid(row=1, column=0, sticky="ew", padx=10, pady=5)
        
        # Results log
        ctk.CTkLabel(results_frame, text="重复文件扫描结果", font=self.font_heading).grid(row=2, column=0, sticky="w", padx=10, pady=(10, 0))
        self.duplicate_log = ctk.CTkTextbox(results_frame, height=200, font=("Consolas", 12))
        self.duplicate_log.grid(row=3, column=0, sticky="nsew", padx=10, pady=(5, 10))
        self.duplicate_log.insert("end", "已准备好扫描重复文件。\n")
        self.duplicate_log.configure(state="disabled")
        
        # Store for later use
        self.duplicate_results = {}

    def _build_tab_rules(self, root: ctk.CTkFrame) -> None:
        root.grid_rowconfigure(1, weight=1)
        root.grid_rowconfigure(3, weight=1)
        root.grid_columnconfigure(0, weight=1)

        # 文件类型规则区
        ctk.CTkLabel(root, text="文件类型规则（扩展名 → 目标目录）", font=self.font_heading).grid(row=0, column=0, sticky="w", padx=14, pady=(10, 6))
        body = ctk.CTkScrollableFrame(root, corner_radius=12)
        body.grid(row=1, column=0, sticky="nsew", padx=14, pady=(0, 8))
        body.grid_columnconfigure(0, weight=1)
        self.rules_body = body

        # Header row for extension rules
        hdr = ctk.CTkFrame(body)
        hdr.grid(row=0, column=0, sticky="ew", padx=8, pady=(8, 4))
        for i in range(3):
            hdr.grid_columnconfigure(i, weight=1 if i == 1 else 0)
        ctk.CTkLabel(hdr, text="扩展名", width=160).grid(row=0, column=0, sticky="w")
        ctk.CTkLabel(hdr, text="目标目录（相对路径）").grid(row=0, column=1, sticky="w")
        ctk.CTkButton(hdr, text="添加规则", width=90, command=self._add_rule_row).grid(row=0, column=2, padx=6)

        # 高级文件名规则区
        ctk.CTkLabel(root, text="高级规则：文件名模式（filename_pattern）", font=self.font_heading).grid(row=2, column=0, sticky="w", padx=14, pady=(10, 6))
        advanced_body = ctk.CTkScrollableFrame(root, corner_radius=12)
        advanced_body.grid(row=3, column=0, sticky="nsew", padx=14, pady=(0, 8))
        advanced_body.grid_columnconfigure(0, weight=1)
        self.advanced_rules_body = advanced_body

        # Header row for advanced rules
        adv_hdr = ctk.CTkFrame(advanced_body)
        adv_hdr.grid(row=0, column=0, sticky="ew", padx=8, pady=(8, 4))
        for i in range(4):
            adv_hdr.grid_columnconfigure(i, weight=1 if i == 1 else 0)
        ctk.CTkLabel(adv_hdr, text="Pattern").grid(row=0, column=0, sticky="w")
        ctk.CTkLabel(adv_hdr, text="Destination (relative)").grid(row=0, column=1, sticky="w")
        ctk.CTkLabel(adv_hdr, text="是否启用").grid(row=0, column=2, sticky="w")
        ctk.CTkButton(adv_hdr, text="添加高级规则", width=120, command=self._add_advanced_filename_rule_row).grid(row=0, column=3, padx=6)

        self._load_rules_into_ui()

        # Footer
        foot = ctk.CTkFrame(root)
        foot.grid(row=4, column=0, sticky="ew", padx=14, pady=(8, 10))
        ctk.CTkButton(foot, text="重新加载", command=self._load_rules_into_ui).grid(row=0, column=0, padx=(0, 8))
        ctk.CTkButton(foot, text="保存", command=self._save_rules_from_ui).grid(row=0, column=1)

    def _build_tab_settings(self, root: ctk.CTkFrame) -> None:
        root.grid_columnconfigure(1, weight=1)
        
        # Profiles section
        ctk.CTkLabel(root, text="整理配置档", font=self.font_heading).grid(row=0, column=0, sticky="w", padx=14, pady=(10, 10), columnspan=2)
        
        profile_frame = ctk.CTkFrame(root, corner_radius=8)
        profile_frame.grid(row=1, column=0, columnspan=2, sticky="ew", padx=14, pady=(0, 10))
        profile_frame.grid_columnconfigure(1, weight=1)
        
        ctk.CTkLabel(profile_frame, text="当前配置档：").grid(row=0, column=0, sticky="w", padx=10, pady=10)
        self.profile_dropdown = ctk.CTkOptionMenu(profile_frame, values=get_available_profiles(), 
                                                 variable=self.active_profile_var, 
                                                 command=self._on_profile_changed)
        self.profile_dropdown.grid(row=0, column=1, sticky="ew", padx=10, pady=10)
        
        button_frame = ctk.CTkFrame(profile_frame, fg_color="transparent")
        button_frame.grid(row=1, column=0, columnspan=2, sticky="ew", padx=10, pady=(0, 10))
        
        ctk.CTkButton(button_frame, text="另存为新配置", width=140, command=self._save_profile_as_new).grid(row=0, column=0, padx=(0, 5))
        ctk.CTkButton(button_frame, text="删除配置", width=120, command=self._delete_current_profile).grid(row=0, column=1, padx=5)
        
        # Appearance section
        ctk.CTkLabel(root, text="外观", font=self.font_heading).grid(row=2, column=0, sticky="w", padx=14, pady=(20, 0))
        ctk.CTkOptionMenu(root, values=["System", "Dark"], command=lambda m: ctk.set_appearance_mode(m)).grid(row=2, column=1, sticky="w", padx=14, pady=(20, 0))
        # ctk.CTkLabel(root, text="主题色", font=self.font_heading).grid(row=3, column=0, sticky="w", padx=14, pady=(10, 0))
        # ctk.CTkOptionMenu(root, values=["blue", "dark-blue", "green"], command=lambda t: ctk.set_default_color_theme(t)).grid(row=3, column=1, sticky="w", padx=14, pady=(10, 0))
        # ctk.CTkLabel(root, text="界面缩放", font=self.font_heading).grid(row=4, column=0, sticky="w", padx=14, pady=(10, 0))
        # ctk.CTkSlider(root, from_=0.8, to=1.3, number_of_steps=10, command=lambda v: ctk.set_widget_scaling(float(v))).grid(row=4, column=1, sticky="ew", padx=14, pady=(10, 0))
        # ctk.CTkLabel(root, text="字体大小", font=self.font_heading).grid(row=5, column=0, sticky="w", padx=14, pady=(10, 0))
        # ctk.CTkOptionMenu(root, values=["Small", "Normal", "Large"], command=self._apply_text_size).grid(row=5, column=1, sticky="w", padx=14, pady=(10, 0))

    # ---------- Rules helpers ----------
    def _config_path(self) -> str:
        return os.path.join(os.path.dirname(os.path.dirname(__file__)), "config.json")

    def _load_rules_into_ui(self) -> None:
        # Clear extension rules
        for child in list(self.rules_body.winfo_children())[1:]:
            child.destroy()
        
        # Clear advanced rules
        for child in list(self.advanced_rules_body.winfo_children())[1:]:
            child.destroy()
        
        # Load active profile data
        try:
            profile_data = get_profile_data()
            rules: Dict[str, str] = profile_data.get('rules', {})
            advanced_rules = profile_data.get('advanced_rules', [])
        except Exception as e:
            messagebox.showerror("错误", f"加载配置档数据失败：\n{e}")
            return
        
        # Populate extension rules
        r = 1
        for ext, dest in sorted(rules.items()):
            self._add_rule_row(ext, dest, row=r)
            r += 1
        
        # Populate advanced filename pattern rules
        ar = 1
        non_filename_rule_count = 0
        for rule in advanced_rules:
            if rule.get('type') == 'filename_pattern':
                pattern = rule.get('pattern', '')
                dest = rule.get('destination', '')
                enabled = rule.get('enabled', True)
                self._add_advanced_filename_rule_row(pattern, dest, enabled, row=ar)
                ar += 1
            else:
                non_filename_rule_count += 1
        
        # Display info about non-filename rules
        if non_filename_rule_count > 0:
            self._append_log(f"已加载 {non_filename_rule_count} 条非文件名高级规则（date/size），将原样保留")

    def _add_rule_row(self, ext: str = "", dest: str = "", row: Optional[int] = None) -> None:
        if row is None:
            row = max(1, len(self.rules_body.winfo_children()))
        frame = ctk.CTkFrame(self.rules_body)
        frame.grid(row=row, column=0, sticky="ew", padx=8, pady=4)
        frame.grid_columnconfigure(1, weight=1)
        e = ctk.CTkEntry(frame, width=120)
        e.insert(0, ext)
        e.grid(row=0, column=0, padx=(6, 10), pady=4)
        d = ctk.CTkEntry(frame)
        d.insert(0, dest)
        d.grid(row=0, column=1, sticky="ew", padx=(0, 10), pady=4)
        ctk.CTkButton(frame, text="删除", width=70, command=frame.destroy).grid(row=0, column=2, padx=4)

    def _add_advanced_filename_rule_row(self, pattern: str = "", dest: str = "", enabled: bool = True, row: Optional[int] = None) -> None:
        """添加高级文件名规则行到UI。"""
        if row is None:
            row = max(1, len(self.advanced_rules_body.winfo_children()))
        frame = ctk.CTkFrame(self.advanced_rules_body)
        frame.grid(row=row, column=0, sticky="ew", padx=8, pady=4)
        frame.grid_columnconfigure(1, weight=1)
        
        # Pattern输入框
        p_entry = ctk.CTkEntry(frame, placeholder_text="文件名模式")
        p_entry.insert(0, pattern)
        p_entry.grid(row=0, column=0, padx=(6, 10), pady=4)
        # Destination输入框
        d_entry = ctk.CTkEntry(frame, placeholder_text="目标目录")
        d_entry.insert(0, dest)
        d_entry.grid(row=0, column=1, sticky="ew", padx=(0, 10), pady=4)
        # 启用复选框
        e_var = ctk.BooleanVar(value=enabled)
        r_check = ctk.CTkCheckBox(frame, text="", variable=e_var)
        r_check.grid(row=0, column=2, padx=(0, 10), pady=4)
        # 绑定变量到frame，便于后续读取
        frame._pattern_entry = p_entry
        frame._dest_entry = d_entry
        frame._enabled_var = e_var
        # 删除按钮
        ctk.CTkButton(frame, text="删除", width=70, command=frame.destroy).grid(row=0, column=3, padx=4)

    def _save_rules_from_ui(self) -> None:
        new_rules: Dict[str, str] = {}
        for child in self.rules_body.winfo_children()[1:]:
            entries = [c for c in child.winfo_children() if isinstance(c, ctk.CTkEntry)]
            if len(entries) < 2:
                continue
            ext = entries[0].get().strip().lower()
            dest = entries[1].get().strip()
            if not ext:
                continue
            if not ext.startswith('.'):
                ext = '.' + ext
            if os.path.isabs(dest) or dest.startswith(('\\', '/')) or any(part in ('..', '') for part in dest.split(os.sep)):
                messagebox.showerror("目标路径无效", f"目标目录必须是简单相对路径：{dest}")
                return
            new_rules[ext] = dest

        # 收集高级 filename_pattern 规则
        new_filename_pattern_rules = []
        for child in list(self.advanced_rules_body.winfo_children())[1:]:
            # 通过 frame 属性获取控件和变量
            p_entry = getattr(child, '_pattern_entry', None)
            d_entry = getattr(child, '_dest_entry', None)
            e_var = getattr(child, '_enabled_var', None)
            if not (p_entry and d_entry and e_var):
                continue
            pattern = p_entry.get().strip()
            destination = d_entry.get().strip()
            enabled = bool(e_var.get())
            if not pattern:
                messagebox.showerror("高级规则无效", "文件名模式不能为空，请检查所有高级规则行。")
                return
            if os.path.isabs(destination) or destination.startswith(('\\', '/')) or any(part in ('..', '') for part in destination.split(os.sep)):
                messagebox.showerror("高级规则无效", f"目标目录必须是简单相对路径：{destination}")
                return
            new_filename_pattern_rules.append({
                "type": "filename_pattern",
                "pattern": pattern,
                "destination": destination,
                "enabled": enabled,
                "use_regex": False
            })

        try:
            current_profile_data = get_profile_data()
            current_profile_data['rules'] = new_rules
            # 合并高级规则，保留非 filename_pattern
            existing = current_profile_data.get("advanced_rules", [])
            preserved = [r for r in existing if r.get("type") != "filename_pattern"]
            current_profile_data["advanced_rules"] = preserved + new_filename_pattern_rules
            active_profile_name = get_active_profile_name()
            if save_profile(active_profile_name, current_profile_data):
                messagebox.showinfo("已保存", f"扩展名规则与高级文件名规则已保存到配置档“{active_profile_name}”")
            else:
                messagebox.showerror("错误", f"保存规则到配置档“{active_profile_name}”失败")
        except Exception as e:
            messagebox.showerror("错误", f"保存规则失败：{e}")

    # ---------- Actions ----------
    def _choose_folder(self) -> None:
        folder = filedialog.askdirectory()
        if folder:
            self.path_var.set(folder)
            
    def _choose_target_folder(self) -> None:
        folder = filedialog.askdirectory()
        if folder:
            self.target_root_var.set(folder)

    def _choose_unknown_folder(self) -> None:
        folder = filedialog.askdirectory()
        if not folder:
            return

        # unknown_destination 必须是相对路径：优先相对到目标根目录，其次相对到源目录。
        base_root = self.target_root_var.get().strip() or self.path_var.get().strip()
        if base_root and os.path.isdir(base_root):
            try:
                rel = os.path.relpath(folder, start=base_root)
                if rel != '.' and not rel.startswith('..') and not os.path.isabs(rel):
                    self.unknown_var.set(rel)
                    return
            except Exception:
                pass

        # 若不在可相对化范围内，退化为目录名，确保仍是合法相对目标。
        self.unknown_var.set(os.path.basename(folder.rstrip("\\/")) or "杂项")
            
    def _setup_drag_drop(self) -> None:
        """Set up drag and drop functionality for the main window."""
        try:
            # Try to enable drag and drop using tkinter dnd (basic support)
            # This works on Windows and some Linux distributions
            if hasattr(self, 'tk'):
                # Enable drag and drop events
                self.drop_target_register(tk.DND_FILES)
                self.dnd_bind('<<Drop>>', self._on_drop)
        except Exception:
            # If drag and drop isn't available, that's okay
            pass
            
        # Alternative: Bind to window drag events (works on most platforms)
        try:
            # Register for file drop events
            self.bind('<Button-1>', self._on_window_click)
            self.path_entry.bind('<Button-1>', self._on_path_entry_click)
            
            # For systems that support it, listen for drop events
            self.bind('<Drop>', self._on_drop)
            self.path_entry.bind('<Drop>', self._on_drop)
            
        except Exception:
            pass
            
    def _on_drop(self, event) -> None:
        """Handle file/folder drop events."""
        try:
            # Get dropped file paths
            if hasattr(event, 'data'):
                files = event.data.split()
            elif hasattr(event, 'widget') and hasattr(event.widget, 'selection_get'):
                try:
                    files = [event.widget.selection_get()]
                except Exception:
                    return
            else:
                return
                
            # Use the first dropped item if it's a directory
            for file_path in files:
                file_path = file_path.strip('{}')  # Remove braces if present
                if os.path.isdir(file_path):
                    self.path_var.set(file_path)
                    self._append_log(f"已通过拖放选择文件夹：{file_path}")
                    break
                    
        except Exception as e:
            self._append_log(f"拖放出错：{e}")
            
    def _on_window_click(self, event) -> None:
        """Handle window click (for focus)."""
        pass
        
    def _on_path_entry_click(self, event) -> None:
        """Handle path entry click."""
        pass

    def _on_age_changed(self, v: float) -> None:
        self.min_age_var.set(int(float(v)))
        self.min_age_label_var.set(f"{self.min_age_var.get()}天")

    def _update_junk_controls(self) -> None:
        state = "normal" if self.delete_junk_var.get() else "disabled"
        try:
            self.junk_age_slider.configure(state=state)
        except Exception:
            pass

    def _clear_log(self) -> None:
        self.log.configure(state="normal")
        self.log.delete("1.0", "end")
        self.log.insert("end", "日志已清空。\n")
        self.log.configure(state="disabled")

    def _append_log(self, line: str) -> None:
        self.log.configure(state="normal")
        self.log.insert("end", line + "\n")
        self.log.see("end")
        self.log.configure(state="disabled")

    def _undo_log_path(self) -> str:
        return os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "undo_log.json")

    def _get_undo_operation_count(self) -> int:
        try:
            with open(self._undo_log_path(), 'r', encoding='utf-8') as f:
                data = json.load(f)
            return len(data.get('operations', []))
        except Exception:
            return 0

    def _set_auto_controls_locked(self, locked: bool) -> None:
        state = "disabled" if locked else "normal"
        for w in self._auto_lock_widgets:
            try:
                w.configure(state=state)
            except Exception:
                pass
        # 自动整理按钮始终可操作，用于停止监听。
        try:
            self.switch_auto_mode.configure(state="normal")
        except Exception:
            pass

    def _on_auto_toggle_changed(self) -> None:
        if self.auto_mode_var.get():
            if not self._auto_monitoring:
                self._append_log("已开启自动整理选项。点击“开始整理”后进入监听模式。")
            return

        if self._auto_monitoring:
            self._request_stop_auto_monitoring()

    def _request_stop_auto_monitoring(self) -> None:
        self._auto_stop_requested = True
        self._append_log("已请求停止自动监听：当前轮次完成后停止。")
        if not (self._worker and self._worker.is_alive()):
            self._stop_auto_monitoring_now()

    def _stop_auto_monitoring_now(self) -> None:
        self._auto_monitoring = False
        self._auto_stop_requested = False
        if self._auto_poll_after_id:
            try:
                self.after_cancel(self._auto_poll_after_id)
            except Exception:
                pass
            self._auto_poll_after_id = None

        current_count = self._get_undo_operation_count()
        if current_count > self._auto_undo_start_count:
            self._auto_undo_target_count = self._auto_undo_start_count

        self._set_auto_controls_locked(False)
        self.auto_mode_var.set(False)
        self._append_log("自动监听已停止。")

    def _schedule_auto_poll(self, delay_ms: Optional[int] = None) -> None:
        if not self._auto_monitoring:
            return
        if delay_ms is None:
            delay_ms = self._auto_poll_interval_ms
        if self._auto_poll_after_id:
            try:
                self.after_cancel(self._auto_poll_after_id)
            except Exception:
                pass
        self._auto_poll_after_id = self.after(delay_ms, self._auto_poll_tick)

    def _auto_poll_tick(self) -> None:
        if not self._auto_monitoring:
            return
        if self._worker and self._worker.is_alive():
            self._schedule_auto_poll(1000)
            return
        self._worker = threading.Thread(target=self._auto_check_and_maybe_organize, daemon=True)
        self._worker.start()

    def _auto_check_and_maybe_organize(self) -> None:
        path = self.path_var.get().strip()
        include = self.include_var.get()
        mode = self.mode_var.get()
        unknown = self.unknown_var.get().strip() or None
        preserve = self.preserve_tree_var.get()
        min_age = int(self.min_age_var.get()) if self.min_age_var.get() > 0 else None
        skip_hidden = self.skip_hidden_var.get()
        target_root = self.target_root_var.get().strip() or None

        try:
            preview = organize_folder(
                path,
                on_file_processed=None,
                include_subfolders=include,
                mode=mode,
                dry_run=True,
                unknown_destination=unknown,
                allow_dangerous=False,
                preserve_tree=preserve,
                min_age_days=min_age,
                skip_hidden=skip_hidden,
                delete_junk=False,
                junk_min_age_days=None,
                target_root=target_root,
            )
            pending = len(preview.get('would-moved', [])) + len(preview.get('would-copied', []))
            if pending > 0:
                self._queue.put((f"自动监听：发现 {pending} 个可整理文件，开始执行整理。", None, "auto-log", None))
                self._run_organize_with_dry(False, "自动监听")
            else:
                self._queue.put(("自动监听：未发现可整理文件。", None, "auto-log", None))
        except Exception as e:
            self._queue.put((f"自动监听检查失败：{e}", None, "auto-log", None))
        finally:
            self.after(0, self._on_auto_cycle_finished)

    def _on_auto_cycle_finished(self) -> None:
        if not self._auto_monitoring:
            return
        if self._auto_stop_requested:
            self._stop_auto_monitoring_now()
            return
        self._schedule_auto_poll(self._auto_poll_interval_ms)

    def _format_log_line(self, file: str, dest: Optional[str], status: str, info: Optional[str]) -> str:
        sym = {
            'moved': '➡',
            'copied': '⧉',
            'skipped': '⟳',
            'deleted': '🗑',
            'would-move': '…',
            'would-copy': '…',
            'would-delete': '⋯',
            'error': '✖',
            'info': 'ℹ',
        }.get(status, '•')
        if status == 'error' and info:
            return f"{sym} {file}（错误 - {info}）"
        if dest:
            return f"{sym} {file} → {dest}（{status}）"
        return f"{sym} {file}（{status}{' - ' + info if info else ''}）"

    def _on_organize_clicked(self) -> None:
        path = self.path_var.get().strip()
        if not path or not os.path.isdir(path):
            messagebox.showerror("文件夹无效", "请选择有效的文件夹。")
            return
            
        # 校验目标根目录
        target_root = self.target_root_var.get().strip()
        if target_root:
            if not os.path.isdir(target_root):
                messagebox.showerror("目标根目录无效", f"目标根目录不存在或不是有效目录：{target_root}")
                return
        if self.delete_junk_var.get() and not self.dryrun_var.get():
            if not messagebox.askyesno("确认删除", "已启用垃圾文件删除。这将永久删除超过阈值的匹配文件。是否继续？"):
                return
        if self._worker and self._worker.is_alive():
            messagebox.showinfo("忙碌中", "请等待当前操作完成。")
            return

        # 自动监听模式：点击开始整理后进入监听状态。
        if self.auto_mode_var.get():
            if self._auto_monitoring:
                messagebox.showinfo("监听中", "自动整理已在运行。")
                return
            self._auto_monitoring = True
            self._auto_stop_requested = False
            self._auto_start_pending = True
            self._auto_undo_start_count = self._get_undo_operation_count()
            self._set_auto_controls_locked(True)
            self._append_log("自动监听已启动。正在进行首次检查…")
            self._show_enhanced_preview(auto_mode=True)
            return
            
        # Enhanced preview for dry-run mode
        if self.dryrun_var.get():
            self._show_enhanced_preview()
        else:
            # Direct organization for non-dry-run
            self.progress.set(0)
            self.progress_label.configure(text="处理中…")
            self._worker = threading.Thread(target=self._run_organize, daemon=True)
            self._worker.start()

    def _show_enhanced_preview(self, auto_mode: bool = False) -> None:
        """Show enhanced preview dialog for dry-run."""
        self._auto_start_pending = auto_mode
        # First run a quick dry-run to get preview data
        self.progress.set(0)
        self.progress_label.configure(text="正在生成预览…")
        
        # Run dry-run in background thread
        self._preview_worker = threading.Thread(target=self._generate_preview, daemon=True)
        self._preview_worker.start()
        
    def _generate_preview(self) -> None:
        """Generate preview data in background thread."""
        try:
            # Get organize parameters
            path = self.path_var.get().strip()
            include = self.include_var.get()
            mode = self.mode_var.get()
            unknown = self.unknown_var.get().strip() or None
            preserve = self.preserve_tree_var.get()
            min_age = int(self.min_age_var.get()) if self.min_age_var.get() > 0 else None
            skip_hidden = self.skip_hidden_var.get()
            delete_junk = False
            junk_age = None
            target_root = self.target_root_var.get().strip() or None
            
            # Run dry-run organize
            results = organize_folder(
                path,
                on_file_processed=None,  # No callback for preview
                include_subfolders=include,
                mode=mode,
                dry_run=True,
                unknown_destination=unknown,
                allow_dangerous=False,
                preserve_tree=preserve,
                min_age_days=min_age,
                skip_hidden=skip_hidden,
                delete_junk=False,
                junk_min_age_days=None,
                target_root=target_root,
            )
            
            # Show preview dialog on main thread
            self.after(0, lambda: self._show_preview_dialog(results))
            
        except Exception as e:
            error_msg = str(e)
            self.after(0, lambda: self._on_preview_error(error_msg))
            
    def _show_preview_dialog(self, results: Dict) -> None:
        """Show the preview dialog with results."""
        self.progress.set(0)
        self.progress_label.configure(text="就绪")
        
        if not any(results.get(key, []) for key in ['would-moved', 'would-copied']):
            if self._auto_start_pending:
                self._append_log("自动监听：首次检查未发现可整理文件，进入定时监听。")
                self._auto_start_pending = False
                self._schedule_auto_poll(self._auto_poll_interval_ms)
            else:
                messagebox.showinfo("无需整理", "未找到匹配当前规则的文件。")
            return
            
        # Show enhanced preview dialog
        preview_dialog = EnhancedPreviewDialog(self, results)
        if preview_dialog.show():
            # User chose to proceed - run actual organization
            messagebox.showinfo("正在继续", "将按所选文件开始整理…")
            self._prev_dryrun_before_final = self.dryrun_var.get()
            self.dryrun_var.set(False)  # Temporarily disable dry-run
            self.progress.set(0)
            self.progress_label.configure(text="处理中…")
            self._worker = threading.Thread(target=self._run_organize_final, daemon=True)
            self._worker.start()
        else:
            # User cancelled
            self._append_log("用户已取消整理")
            if self._auto_start_pending:
                self._auto_start_pending = False
                self._stop_auto_monitoring_now()
            
    def _run_organize_final(self) -> None:
        """Run the final organization after preview confirmation."""
        prev_dry = self._prev_dryrun_before_final
        try:
            self._run_organize()
        finally:
            # Re-enable dry-run mode
            self.after(0, lambda: self.dryrun_var.set(prev_dry))
            if self._auto_start_pending:
                self._auto_start_pending = False
                if self._auto_stop_requested:
                    self.after(0, self._stop_auto_monitoring_now)
                else:
                    self.after(0, lambda: self._schedule_auto_poll(self._auto_poll_interval_ms))
            
    def _on_preview_error(self, error_msg: str) -> None:
        """Handle preview generation error."""
        self.progress.set(0)
        self.progress_label.configure(text="就绪")
        messagebox.showerror("预览错误", f"生成预览失败：{error_msg}")
        self._append_log(f"预览错误：{error_msg}")
        if self._auto_start_pending:
            self._auto_start_pending = False
            self._stop_auto_monitoring_now()

    def _on_undo_clicked(self) -> None:
        if self._worker and self._worker.is_alive():
            messagebox.showinfo("忙碌中", "请等待当前操作完成。")
            return

        # 监听模式结束后：一次撤销监听期间所有整理（回退方案）。
        if self._auto_undo_target_count is not None:
            current = self._get_undo_operation_count()
            if current > self._auto_undo_target_count:
                result = messagebox.askyesno(
                    "确认撤销",
                    "将撤销本次自动监听期间的所有整理操作。\n\n是否继续？"
                )
                if not result:
                    return
                merged = {'reverted': [], 'errors': [], 'info': []}
                while self._get_undo_operation_count() > self._auto_undo_target_count:
                    undo_result = undo_last_operation()
                    merged['reverted'].extend(undo_result.get('reverted', []))
                    merged['errors'].extend(undo_result.get('errors', []))
                    merged['info'].extend(undo_result.get('info', []))
                    if not undo_result.get('reverted') and not undo_result.get('info'):
                        break
                self._auto_undo_target_count = None

                if merged['errors']:
                    messagebox.showerror("撤销错误", "\n".join(merged['errors']))
                elif merged['reverted'] or merged['info']:
                    messagebox.showinfo("撤销完成", "\n".join(merged['reverted'] + merged['info']))
                else:
                    messagebox.showinfo("无需撤销", "未找到可撤销的监听期操作。")

                for msg in merged['reverted']:
                    self._append_log(f"撤销：{msg}")
                for msg in merged['info']:
                    self._append_log(f"撤销：{msg}")
                for err in merged['errors']:
                    self._append_log(f"撤销错误：{err}")
                return
            self._auto_undo_target_count = None
            
        result = messagebox.askyesno("确认撤销", 
                       "将尝试撤销上一次整理操作。\n"
                       "文件会被移回原始位置。\n\n"
                       "是否继续？")
        if not result:
            return
            
        try:
            undo_result = undo_last_operation()
            
            # Display results
            messages = []
            if undo_result['reverted']:
                messages.extend(undo_result['reverted'])
            if undo_result['info']:
                messages.extend(undo_result['info'])
                
            if undo_result['errors']:
                error_msg = "撤销完成，但存在错误：\n\n" + "\n".join(undo_result['errors'])
                if messages:
                    error_msg += "\n\n成功操作：\n" + "\n".join(messages)
                messagebox.showerror("撤销错误", error_msg)
            elif messages:
                messagebox.showinfo("撤销完成", "\n".join(messages))
            else:
                messagebox.showinfo("无需撤销", "未找到可撤销的近期操作。")
                
            # Update log
            for msg in messages:
                self._append_log(f"撤销：{msg}")
            for err in undo_result['errors']:
                self._append_log(f"撤销错误：{err}")
                
        except Exception as e:
            messagebox.showerror("撤销失败", f"撤销操作失败：{e}")
            self._append_log(f"撤销错误：{e}")

    def _run_organize_with_dry(self, dry: bool, summary_prefix: str = "完成") -> Dict:
        path = self.path_var.get().strip()
        include = self.include_var.get()
        mode = self.mode_var.get()
        unknown = self.unknown_var.get().strip() or None
        preserve = self.preserve_tree_var.get()
        min_age = int(self.min_age_var.get()) if self.min_age_var.get() > 0 else None
        skip_hidden = self.skip_hidden_var.get()
        delete_junk = False
        junk_age = None
        target_root = self.target_root_var.get().strip() or None

        def callback(file: str, dest: Optional[str], status: str, info: Optional[str]) -> None:
            self._queue.put((file, dest, status, info))

        try:
            results = organize_folder(
                path,
                on_file_processed=callback,
                include_subfolders=include,
                mode=mode,
                dry_run=dry,
                unknown_destination=unknown,
                allow_dangerous=False,
                preserve_tree=preserve,
                min_age_days=min_age,
                skip_hidden=skip_hidden,
                delete_junk=False,
                junk_min_age_days=None,
                target_root=target_root,
            )
        except Exception as e:
            self._queue.put(("", None, "error", str(e)))
            results = {}

        # Summary
        moved = len(results.get('moved', []))
        copied = len(results.get('copied', []))
        skipped = len(results.get('skipped', []))
        deleted = len(results.get('deleted', []))
        errs = len(results.get('errors', []))
        wm = len(results.get('would-moved', []))
        wc = len(results.get('would-copied', []))
        wd = len(results.get('would-deleted', []))
        summary = f"{summary_prefix}。已移动={moved}，已复制={copied}，已删除={deleted}，预览将移动={wm}，预览将复制={wc}，预览将删除={wd}，已跳过={skipped}，错误={errs}"
        self._queue.put((summary, None, "summary", None))
        return results

    def _run_organize(self) -> None:
        self._run_organize_with_dry(self.dryrun_var.get(), "完成")

    def _drain_queue_periodic(self) -> None:
        try:
            while True:
                file, dest, status, info = self._queue.get_nowait()
                if status == "auto-log":
                    self._append_log(file)
                    continue
                if status == "summary":
                    self._append_log(file)
                    self.progress.set(1)
                    self.progress_label.configure(text="完成")
                    continue
                self._append_log(self._format_log_line(file, dest, status, info))
        except queue.Empty:
            pass
        self.after(120, self._drain_queue_periodic)

    def _apply_text_size(self, choice: str) -> None:
        if choice == "Small":
            self.font_title = ("Segoe UI", 18, "bold")
            self.font_heading = ("Segoe UI", 14, "bold")
            self.font_body = ("Segoe UI", 12)
            self.font_small = ("Segoe UI", 10)
        elif choice == "Large":
            self.font_title = ("Segoe UI", 22, "bold")
            self.font_heading = ("Segoe UI", 16, "bold")
            self.font_body = ("Segoe UI", 14)
            self.font_small = ("Segoe UI", 12)
        else:
            self._init_fonts()
        # Rebuild header texts that reference fonts (simple refresh)
        for w in self.winfo_children():
            w.destroy()
        self._build_ui()

    # ---------- Duplicate Detection Methods ----------
    def _scan_duplicates(self) -> None:
        """Scan for duplicate files in the selected folder."""
        path = self.path_var.get().strip()
        if not path or not os.path.isdir(path):
            messagebox.showerror("文件夹无效", "请选择有效的文件夹。")
            return
            
        if self._worker and self._worker.is_alive():
            messagebox.showinfo("忙碌中", "请等待当前操作完成。")
            return
            
        # Clear previous results
        self.duplicate_results = {}
        self.duplicate_progress.set(0)
        
        # Start scanning in background
        self._duplicate_worker = threading.Thread(target=self._run_duplicate_scan, daemon=True)
        self._duplicate_worker.start()
        
    def _run_duplicate_scan(self) -> None:
        """Run duplicate scan in background thread."""
        try:
            path = self.path_var.get().strip()
            min_size_kb = self.duplicate_min_size_var.get()
            min_size_bytes = max(1, min_size_kb * 1024)  # Convert KB to bytes
            
            # Progress callback
            def progress_callback(filename: str, processed: int, total: int):
                progress = processed / total if total > 0 else 0
                self.after(0, lambda: self.duplicate_progress.set(progress))
                self.after(0, lambda: self._append_duplicate_log(f"扫描中：{filename}"))
            
            self.after(0, lambda: self._append_duplicate_log("开始扫描重复文件…"))
            
            # Find duplicates
            duplicates = find_duplicate_files(
                path,
                include_subfolders=self.include_var.get(),
                skip_hidden=self.skip_hidden_var.get(),
                min_file_size=min_size_bytes,
                hash_algorithm='md5',
                on_progress=progress_callback
            )
            
            # Store results and update UI
            self.duplicate_results = duplicates
            self.after(0, lambda: self._display_duplicate_results(duplicates))
            
        except Exception as e:
            error_msg = str(e)
            self.after(0, lambda: self._on_duplicate_scan_error(error_msg))
            
    def _display_duplicate_results(self, duplicates: Dict[str, List[Tuple[str, str]]]) -> None:
        """Display duplicate scan results."""
        self.duplicate_progress.set(1)
        
        if not duplicates:
            self._append_duplicate_log("未发现重复文件！")
            return
            
        total_duplicates = sum(len(files) - 1 for files in duplicates.values())  # -1 because we keep one
        duplicate_groups = len(duplicates)
        
        self._append_duplicate_log(f"\n扫描完成！")
        self._append_duplicate_log(f"发现 {duplicate_groups} 组重复文件")
        self._append_duplicate_log(f"重复文件总数：{total_duplicates}")
        
        # Show details of each group
        for i, (file_hash, files) in enumerate(duplicates.items(), 1):
            self._append_duplicate_log(f"\n第 {i} 组（{len(files)} 个文件）：")
            for full_path, relative_path in files:
                try:
                    file_size = os.path.getsize(full_path)
                    size_str = f"{file_size / 1024:.1f} KB" if file_size < 1024*1024 else f"{file_size / (1024*1024):.1f} MB"
                    self._append_duplicate_log(f"  • {relative_path} ({size_str})")
                except OSError:
                    self._append_duplicate_log(f"  • {relative_path}（大小未知）")
                
        self._append_duplicate_log(f"\n已可处理重复文件。点击“处理重复文件”继续。")
        
    def _handle_duplicates(self) -> None:
        """Handle detected duplicates according to user settings."""
        if not self.duplicate_results:
            messagebox.showwarning("无重复文件", "请先扫描重复文件。")
            return
            
        action = self.duplicate_action_var.get()
        if action == "delete":
            result = messagebox.askyesno("确认删除", 
                                       "这将永久删除重复文件。"
                                       "确定要继续吗？")
            if not result:
                return
                
        # Start handling in background
        self._duplicate_worker = threading.Thread(target=self._run_handle_duplicates, daemon=True)
        self._duplicate_worker.start()
        
    def _run_handle_duplicates(self) -> None:
        """Handle duplicates in background thread."""
        try:
            action = self.duplicate_action_var.get()
            duplicate_folder = self.duplicate_folder_var.get()
            keep_criteria = self.duplicate_keep_var.get()
            
            def progress_callback(filename: str, dest: Optional[str], status: str, info: Optional[str]):
                log_msg = f"{status.upper()}: {filename}"
                if dest:
                    log_msg += f" -> {dest}"
                if info:
                    log_msg += f" ({info})"
                self.after(0, lambda: self._append_duplicate_log(log_msg))
            
            self.after(0, lambda: self._append_duplicate_log(f"\n开始处理重复文件，操作方式：{action}"))
            
            # Handle duplicates
            results = handle_duplicates(
                self.duplicate_results,
                action=action,
                duplicate_folder=duplicate_folder,
                keep_criteria=keep_criteria,
                dry_run=False,  # Always execute for now
                on_file_processed=progress_callback
            )
            
            # Show results
            self.after(0, lambda: self._show_duplicate_handle_results(results))
            
        except Exception as e:
            error_msg = str(e)
            self.after(0, lambda: self._on_duplicate_handle_error(error_msg))
            
    def _show_duplicate_handle_results(self, results: Dict) -> None:
        """Show results of duplicate handling."""
        moved = len(results.get('moved', []))
        deleted = len(results.get('deleted', []))
        skipped = len(results.get('skipped', []))
        errors = len(results.get('errors', []))
        
        summary = f"\n重复文件处理完成！"
        summary += f"\n已移动：{moved}，已删除：{deleted}，已跳过：{skipped}，错误：{errors}"
        
        self._append_duplicate_log(summary)
        
        if errors > 0:
            messagebox.showwarning("处理完成但有错误", 
                                 f"重复文件处理已完成，但出现 {errors} 个错误。"
                                 "请查看日志获取详情。")
        else:
            messagebox.showinfo("完成", "重复文件处理成功完成！")
            
    def _on_duplicate_scan_error(self, error_msg: str) -> None:
        """Handle duplicate scan error."""
        self.duplicate_progress.set(0)
        self._append_duplicate_log(f"扫描错误：{error_msg}")
        messagebox.showerror("扫描错误", f"扫描重复文件失败：{error_msg}")
        
    def _on_duplicate_handle_error(self, error_msg: str) -> None:
        """Handle duplicate handling error."""
        self._append_duplicate_log(f"处理错误：{error_msg}")
        messagebox.showerror("处理错误", f"处理重复文件失败：{error_msg}")
        
    def _append_duplicate_log(self, text: str) -> None:
        """Append text to duplicate log."""
        self.duplicate_log.configure(state="normal")
        self.duplicate_log.insert("end", text + "\n")
        self.duplicate_log.see("end")
        self.duplicate_log.configure(state="disabled")

    # ---------- Profile Management ----------
    def _on_profile_changed(self, profile_name: str) -> None:
        """Handle profile selection change."""
        if set_active_profile(profile_name):
            self.active_profile_var.set(profile_name)
            # Reload rules into the Rules tab
            self._load_rules_into_ui()
            messagebox.showinfo("配置已切换", f"已切换到配置档：{profile_name}")
        else:
            messagebox.showerror("错误", f"切换配置档失败：{profile_name}")
            # Revert dropdown to current active profile
            self.active_profile_var.set(get_active_profile_name())
    
    def _save_profile_as_new(self) -> None:
        """Save current rules as a new profile."""
        # Get profile name from user
        try:
            from tkinter import simpledialog
            profile_name = simpledialog.askstring("新建配置档", "请输入配置档名称：")
        except ImportError:
            messagebox.showerror("错误", "无法新建配置档：simpledialog 不可用")
            return
        
        if not profile_name:
            return
            
        if profile_name in get_available_profiles():
            result = messagebox.askyesno("配置档已存在", 
                                       f"配置档“{profile_name}”已存在，是否覆盖？")
            if not result:
                return
        
        # Get current profile data and save it with new name
        current_profile = get_profile_data()
        
        if save_profile(profile_name, current_profile):
            # Update dropdown
            self.profile_dropdown.configure(values=get_available_profiles())
            messagebox.showinfo("配置已保存", f"配置档“{profile_name}”保存成功。")
        else:
            messagebox.showerror("错误", f"保存配置档“{profile_name}”失败。")
    
    def _delete_current_profile(self) -> None:
        """Delete the currently selected profile."""
        current_profile = self.active_profile_var.get()
        
        if current_profile == "default":
            messagebox.showerror("无法删除", "不能删除默认配置档。")
            return
            
        if current_profile == get_active_profile_name():
            messagebox.showerror("无法删除", "不能删除当前正在使用的配置档。")
            return
            
        result = messagebox.askyesno("确认删除", 
                                   f"确定要删除配置档“{current_profile}”吗？\n"
                                   "此操作不可撤销。")
        if not result:
            return
            
        if delete_profile(current_profile):
            # Update dropdown and switch to default
            available_profiles = get_available_profiles()
            self.profile_dropdown.configure(values=available_profiles)
            if "default" in available_profiles:
                self.active_profile_var.set("default")
                set_active_profile("default")
                self._load_rules_into_ui()
            messagebox.showinfo("配置已删除", f"配置档“{current_profile}”已删除。")
        else:
            messagebox.showerror("错误", f"删除配置档“{current_profile}”失败。")

    def _open_about(self) -> None:
        messagebox.showinfo(
            "关于",
            f"{APP_NAME}\n\n智能文件整理工具\n作者：John Tocci\n\n基于规则（config.json）进行整理，支持移动或复制与预览模式。\n支持按文件年龄安全删除垃圾文件，并针对 Windows 做了 DPI 适配。\n\n© 2025"
        )


def main() -> None:
    app = OrganizerApp()
    app.mainloop()


if __name__ == "__main__":
    main()
