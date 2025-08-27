#!/usr/bin/env python3
"""
CLCL-like Clipboard Manager
A Python implementation of a clipboard caching utility similar to CLCL
"""

import tkinter as tk
from tkinter import ttk, messagebox, Menu
import pyperclip
import threading
import time
import json
import os
import sys
from datetime import datetime
import re
from PIL import Image, ImageTk
import io
import base64

class ClipboardManager:
    def __init__(self):
        self.root = tk.Tk()
        self.root.withdraw()  # Hide main window
        self.root.title("Clipboard Manager")
        
        # Configuration
        self.max_items = 50
        self.check_interval = 0.5  # seconds
        self.config_file = "clipboard_config.json"
        self.history_file = "clipboard_history.json"
        
        # Data storage
        self.clipboard_history = []
        self.templates = []
        self.ignored_windows = []
        self.custom_paste_keys = {}
        
        # Current clipboard content
        self.current_clipboard = ""
        
        # GUI elements
        self.popup_menu = None
        self.settings_window = None
        
        # Threading
        self.monitoring = True
        self.monitor_thread = None
        
        # Load configuration and history
        self.load_config()
        self.load_history()
        
        # Setup system tray (simplified - using tkinter menu)
        self.setup_tray()
        
        # Setup hotkeys
        self.setup_hotkeys()
        
        # Start clipboard monitoring
        self.start_monitoring()
        
    def setup_tray(self):
        """Setup system tray menu (simplified version)"""
        # Create a simple menu bar for the hidden window
        menubar = Menu(self.root)
        self.root.config(menu=menubar)
        
        # File menu
        file_menu = Menu(menubar, tearoff=0)
        menubar.add_cascade(label="CLCL", menu=file_menu)
        file_menu.add_command(label="Show Clipboard History (Alt+C)", command=self.show_popup)
        file_menu.add_separator()
        file_menu.add_command(label="Settings", command=self.show_settings)
        file_menu.add_command(label="Clear History", command=self.clear_history)
        file_menu.add_separator()
        file_menu.add_command(label="Exit", command=self.quit_app)
        
    def setup_hotkeys(self):
        """Setup keyboard shortcuts"""
        # Bind Alt+C for popup menu
        self.root.bind_all('<Alt-c>', lambda e: self.show_popup())
        self.root.bind_all('<Alt-C>', lambda e: self.show_popup())
        
    def start_monitoring(self):
        """Start clipboard monitoring thread"""
        self.monitor_thread = threading.Thread(target=self.monitor_clipboard, daemon=True)
        self.monitor_thread.start()
        
    def monitor_clipboard(self):
        """Monitor clipboard for changes"""
        while self.monitoring:
            try:
                current = pyperclip.paste()
                if current != self.current_clipboard and current.strip():
                    self.current_clipboard = current
                    self.add_to_history(current)
            except Exception as e:
                print(f"Clipboard monitoring error: {e}")
            
            time.sleep(self.check_interval)
            
    def add_to_history(self, content):
        """Add content to clipboard history"""
        # Avoid duplicates - move to top if exists
        if content in [item['content'] for item in self.clipboard_history]:
            self.clipboard_history = [item for item in self.clipboard_history 
                                    if item['content'] != content]
        
        # Add new item at the beginning
        new_item = {
            'content': content,
            'timestamp': datetime.now().isoformat(),
            'type': self.detect_content_type(content)
        }
        
        self.clipboard_history.insert(0, new_item)
        
        # Limit history size
        if len(self.clipboard_history) > self.max_items:
            self.clipboard_history = self.clipboard_history[:self.max_items]
            
        # Save history
        self.save_history()
        
    def detect_content_type(self, content):
        """Detect the type of clipboard content"""
        if not content:
            return "empty"
        
        # Check if it's a URL
        url_pattern = re.compile(r'https?://(?:[-\w.])+(?:\:[0-9]+)?(?:/(?:[\w/_.])*(?:\?(?:[\w&=%.])*)?(?:\#(?:[\w.])*)?)?')
        if url_pattern.match(content):
            return "url"
            
        # Check if it's an email
        email_pattern = re.compile(r'\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Z|a-z]{2,}\b')
        if email_pattern.match(content):
            return "email"
            
        # Check if it's a file path
        if os.path.isfile(content) or (len(content.split()) == 1 and ('\\' in content or '/' in content)):
            return "file_path"
            
        # Check if it's numeric
        try:
            float(content)
            return "number"
        except ValueError:
            pass
            
        # Default to text
        return "text"
        
    def show_popup(self):
        """Show clipboard history popup menu"""
        if self.popup_menu:
            self.popup_menu.destroy()
            
        self.popup_menu = tk.Toplevel(self.root)
        self.popup_menu.title("Clipboard History")
        self.popup_menu.geometry("600x400")
        self.popup_menu.attributes('-topmost', True)
        
        # Center the popup
        self.popup_menu.transient(self.root)
        self.popup_menu.grab_set()
        
        # Create listbox with scrollbar
        frame = ttk.Frame(self.popup_menu)
        frame.pack(fill=tk.BOTH, expand=True, padx=10, pady=10)
        
        # Listbox for history items
        listbox_frame = ttk.Frame(frame)
        listbox_frame.pack(fill=tk.BOTH, expand=True)
        
        scrollbar = ttk.Scrollbar(listbox_frame)
        scrollbar.pack(side=tk.RIGHT, fill=tk.Y)
        
        self.history_listbox = tk.Listbox(listbox_frame, yscrollcommand=scrollbar.set, 
                                         font=('Consolas', 10))
        self.history_listbox.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        scrollbar.config(command=self.history_listbox.yview)
        
        # Populate listbox
        for i, item in enumerate(self.clipboard_history):
            content = item['content']
            # Limit display length and show preview
            preview = content.replace('\n', ' ').replace('\r', '')[:100]
            if len(content) > 100:
                preview += "..."
                
            display_text = f"[{item['type']}] {preview}"
            self.history_listbox.insert(tk.END, display_text)
            
        # Bind events
        self.history_listbox.bind('<Double-Button-1>', self.paste_selected)
        self.history_listbox.bind('<Return>', self.paste_selected)
        self.history_listbox.bind('<Escape>', lambda e: self.popup_menu.destroy())
        
        # Buttons
        button_frame = ttk.Frame(frame)
        button_frame.pack(fill=tk.X, pady=(10, 0))
        
        ttk.Button(button_frame, text="Paste", command=self.paste_selected).pack(side=tk.LEFT, padx=(0, 5))
        ttk.Button(button_frame, text="Delete", command=self.delete_selected).pack(side=tk.LEFT, padx=(0, 5))
        ttk.Button(button_frame, text="Preview", command=self.preview_selected).pack(side=tk.LEFT, padx=(0, 5))
        ttk.Button(button_frame, text="Close", command=self.popup_menu.destroy).pack(side=tk.RIGHT)
        
        # Focus on listbox
        self.history_listbox.focus_set()
        if self.clipboard_history:
            self.history_listbox.selection_set(0)
            
        # Position popup near mouse cursor
        x = self.root.winfo_pointerx()
        y = self.root.winfo_pointery()
        self.popup_menu.geometry(f"+{x-300}+{y-200}")
        
    def paste_selected(self, event=None):
        """Paste the selected item to clipboard"""
        selection = self.history_listbox.curselection()
        if selection:
            index = selection[0]
            if index < len(self.clipboard_history):
                content = self.clipboard_history[index]['content']
                pyperclip.copy(content)
                self.popup_menu.destroy()
                
    def delete_selected(self):
        """Delete the selected item from history"""
        selection = self.history_listbox.curselection()
        if selection:
            index = selection[0]
            if index < len(self.clipboard_history):
                del self.clipboard_history[index]
                self.save_history()
                self.show_popup()  # Refresh popup
                
    def preview_selected(self):
        """Show preview of selected item"""
        selection = self.history_listbox.curselection()
        if selection:
            index = selection[0]
            if index < len(self.clipboard_history):
                item = self.clipboard_history[index]
                
                preview_window = tk.Toplevel(self.popup_menu)
                preview_window.title(f"Preview - {item['type']}")
                preview_window.geometry("500x300")
                
                text_widget = tk.Text(preview_window, wrap=tk.WORD)
                text_widget.pack(fill=tk.BOTH, expand=True, padx=10, pady=10)
                
                text_widget.insert(tk.END, item['content'])
                text_widget.config(state=tk.DISABLED)
                
    def show_settings(self):
        """Show settings window"""
        if self.settings_window:
            self.settings_window.destroy()
            
        self.settings_window = tk.Toplevel(self.root)
        self.settings_window.title("CLCL Settings")
        self.settings_window.geometry("500x400")
        self.settings_window.attributes('-topmost', True)
        
        notebook = ttk.Notebook(self.settings_window)
        notebook.pack(fill=tk.BOTH, expand=True, padx=10, pady=10)
        
        # General tab
        general_frame = ttk.Frame(notebook)
        notebook.add(general_frame, text="General")
        
        ttk.Label(general_frame, text="Maximum history items:").pack(anchor=tk.W, pady=(10, 0))
        max_items_var = tk.StringVar(value=str(self.max_items))
        ttk.Entry(general_frame, textvariable=max_items_var).pack(fill=tk.X, pady=(5, 10))
        
        ttk.Label(general_frame, text="Check interval (seconds):").pack(anchor=tk.W)
        interval_var = tk.StringVar(value=str(self.check_interval))
        ttk.Entry(general_frame, textvariable=interval_var).pack(fill=tk.X, pady=(5, 10))
        
        # Templates tab
        templates_frame = ttk.Frame(notebook)
        notebook.add(templates_frame, text="Templates")
        
        ttk.Label(templates_frame, text="Templates (one per line):").pack(anchor=tk.W, pady=(10, 0))
        templates_text = tk.Text(templates_frame, height=10)
        templates_text.pack(fill=tk.BOTH, expand=True, pady=(5, 10))
        templates_text.insert(tk.END, '\n'.join(self.templates))
        
        # Save button
        def save_settings():
            try:
                self.max_items = int(max_items_var.get())
                self.check_interval = float(interval_var.get())
                self.templates = [line.strip() for line in templates_text.get(1.0, tk.END).strip().split('\n') if line.strip()]
                self.save_config()
                messagebox.showinfo("Settings", "Settings saved successfully!")
                self.settings_window.destroy()
            except ValueError:
                messagebox.showerror("Error", "Please enter valid numbers for numeric fields.")
                
        ttk.Button(self.settings_window, text="Save", command=save_settings).pack(pady=10)
        
    def clear_history(self):
        """Clear clipboard history"""
        if messagebox.askyesno("Clear History", "Are you sure you want to clear all clipboard history?"):
            self.clipboard_history = []
            self.save_history()
            
    def load_config(self):
        """Load configuration from file"""
        try:
            if os.path.exists(self.config_file):
                with open(self.config_file, 'r', encoding='utf-8') as f:
                    config = json.load(f)
                    self.max_items = config.get('max_items', 50)
                    self.check_interval = config.get('check_interval', 0.5)
                    self.templates = config.get('templates', [])
                    self.ignored_windows = config.get('ignored_windows', [])
                    self.custom_paste_keys = config.get('custom_paste_keys', {})
        except Exception as e:
            print(f"Error loading config: {e}")
            
    def save_config(self):
        """Save configuration to file"""
        try:
            config = {
                'max_items': self.max_items,
                'check_interval': self.check_interval,
                'templates': self.templates,
                'ignored_windows': self.ignored_windows,
                'custom_paste_keys': self.custom_paste_keys
            }
            with open(self.config_file, 'w', encoding='utf-8') as f:
                json.dump(config, f, indent=2, ensure_ascii=False)
        except Exception as e:
            print(f"Error saving config: {e}")
            
    def load_history(self):
        """Load clipboard history from file"""
        try:
            if os.path.exists(self.history_file):
                with open(self.history_file, 'r', encoding='utf-8') as f:
                    self.clipboard_history = json.load(f)
        except Exception as e:
            print(f"Error loading history: {e}")
            
    def save_history(self):
        """Save clipboard history to file"""
        try:
            with open(self.history_file, 'w', encoding='utf-8') as f:
                json.dump(self.clipboard_history, f, indent=2, ensure_ascii=False)
        except Exception as e:
            print(f"Error saving history: {e}")
            
    def quit_app(self):
        """Quit the application"""
        self.monitoring = False
        if self.monitor_thread:
            self.monitor_thread.join(timeout=1)
        self.root.quit()
        
    def run(self):
        """Run the application"""
        print("CLCL-like Clipboard Manager started!")
        print("Press Alt+C to show clipboard history")
        print("The application will run in the background.")
        
        # Show initial message
        messagebox.showinfo("CLCL Clipboard Manager", 
                          "Clipboard Manager is now running!\n\n" +
                          "• Press Alt+C to show clipboard history\n" +
                          "• Right-click system tray for options\n" +
                          "• Application runs in background")
        
        try:
            self.root.mainloop()
        except KeyboardInterrupt:
            self.quit_app()

def main():
    """Main function"""
    # Check if required modules are installed
    required_modules = ['pyperclip', 'PIL']
    missing_modules = []
    
    for module in required_modules:
        try:
            __import__(module)
        except ImportError:
            missing_modules.append(module)
    
    if missing_modules:
        print("Missing required modules:")
        for module in missing_modules:
            if module == 'PIL':
                print(f"  pip install Pillow")
            else:
                print(f"  pip install {module}")
        print("\nPlease install these modules and run again.")
        return
    
    # Create and run the application
    app = ClipboardManager()
    app.run()

if __name__ == "__main__":
    main()
