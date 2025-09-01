#!/usr/bin/env python3
"""
Caro 2-Way Auto Sync Bot
Automatically synchronizes moves between web Gomoku (papergames.io) and Piskvork AI app.

Requirements:
- Python 3.13+ with libraries: pyautogui, Pillow, numpy, pywinauto, pyperclip
- Windows OS  
- Piskvork running with Log window visible
- Web browser with Gomoku game at papergames.io

Usage:
1. Install dependencies: pip install pyautogui pillow numpy pywinauto pyperclip
2. Run: python caro_sync_2way_auto.py
3. Calibrate coordinates using "Grab" buttons
4. Select who goes first (App/AI or Web/Human)
5. Click Start to begin auto-sync

Author: AI Assistant
Version: 1.0
"""

import tkinter as tk
from tkinter import ttk, scrolledtext, messagebox
import pyautogui
import numpy as np
from PIL import Image
import pywinauto
import pyperclip
import json
import re
import time
import threading
import os
from typing import Tuple, Optional, List
from dataclasses import dataclass
from enum import Enum

# Configure pyautogui
pyautogui.FAILSAFE = True
pyautogui.PAUSE = 0.1

class GameState(Enum):
    STOPPED = "STOPPED"
    INIT = "INIT"
    TURN_WEB = "TURN_WEB" 
    TURN_APP = "TURN_APP"

class MoveSource(Enum):
    WEB = "WEB"
    APP = "APP"

@dataclass
class GameConfig:
    """Configuration data structure"""
    WEB_TL: Tuple[int, int] = (0, 0)
    WEB_BR: Tuple[int, int] = (0, 0)
    APP_TL: Tuple[int, int] = (0, 0)
    APP_BR: Tuple[int, int] = (0, 0)
    BOARD_SIZE: int = 15
    center_ratio: float = 0.5
    POLL_INTERVAL: float = 1.2
    CLICK_DELAY: float = 0.5
    MOVE_DURATION: float = 0.25
    WAIT_AFTER_CLICK: float = 0.6
    confirm_gap: float = 0.2

class CaroSyncBot:
    def __init__(self):
        # Initialize configuration
        self.config = GameConfig()
        self.config_file = "caro_sync_config.json"
        
        # Game state
        self.state = GameState.STOPPED
        self.expected_source = MoveSource.WEB
        self.ai_goes_first = False
        self.running = False
        
        # Move tracking
        self.prev_state_web = None
        self.last_web_move = None
        self.last_app_move = None
        self.ai_last_idx = -1
        self.last_log_content = ""
        
        # Piskvork log window tracking
        self.detected_log_window = None
        self.detected_copy_button = None
        
        # Debounce for web moves
        self.pending_web_move = None
        self.pending_web_time = 0
        
        # Load configuration
        self.load_config()
        
        # Create GUI
        self.create_gui()
        
        # Start monitoring thread
        self.monitoring_thread = None
        
    def create_gui(self):
        """Create the main GUI"""
        self.root = tk.Tk()
        self.root.title("Caro Sync 2-Way Auto Bot")
        self.root.geometry("800x900")
        self.root.resizable(True, True)
        
        # Main frame
        main_frame = ttk.Frame(self.root, padding="10")
        main_frame.grid(row=0, column=0, sticky=(tk.W, tk.E, tk.N, tk.S))
        
        # Configure grid weights
        self.root.columnconfigure(0, weight=1)
        self.root.rowconfigure(0, weight=1)
        main_frame.columnconfigure(1, weight=1)
        
        row = 0
        
        # Title
        title_label = ttk.Label(main_frame, text="Caro Sync 2-Way Auto Bot", 
                               font=("Arial", 16, "bold"))
        title_label.grid(row=row, column=0, columnspan=2, pady=(0, 20))
        row += 1
        
        # Control section
        control_frame = ttk.LabelFrame(main_frame, text="Controls", padding="10")
        control_frame.grid(row=row, column=0, columnspan=2, sticky=(tk.W, tk.E), pady=(0, 10))
        row += 1
        
        # Who goes first
        ttk.Label(control_frame, text="Who goes first?").grid(row=0, column=0, sticky=tk.W, padx=(0, 10))
        self.first_var = tk.StringVar(value="App/AI first")
        first_combo = ttk.Combobox(control_frame, textvariable=self.first_var, 
                                  values=["App/AI first", "Web/Human first"], 
                                  state="readonly", width=15)
        first_combo.grid(row=0, column=1, sticky=tk.W, padx=(0, 20))
        
        # Start/Stop buttons
        self.start_btn = ttk.Button(control_frame, text="Start", command=self.start_sync)
        self.start_btn.grid(row=0, column=2, padx=(0, 10))
        
        self.stop_btn = ttk.Button(control_frame, text="Stop", command=self.stop_sync, state="disabled")
        self.stop_btn.grid(row=0, column=3, padx=(0, 10))
        
        # Status labels
        self.status_label = ttk.Label(control_frame, text="Status: Stopped", font=("Arial", 10, "bold"))
        self.status_label.grid(row=1, column=0, columnspan=2, sticky=tk.W, pady=(10, 0))
        
        self.turn_label = ttk.Label(control_frame, text="Turn: N/A", font=("Arial", 10))
        self.turn_label.grid(row=1, column=2, columnspan=2, sticky=tk.W, pady=(10, 0))
        
        # Coordinate calibration
        coord_frame = ttk.LabelFrame(main_frame, text="Coordinate Calibration", padding="10")
        coord_frame.grid(row=row, column=0, columnspan=2, sticky=(tk.W, tk.E), pady=(0, 10))
        coord_frame.columnconfigure(1, weight=1)
        coord_frame.columnconfigure(3, weight=1)
        row += 1
        
        # Web coordinates
        ttk.Label(coord_frame, text="Web Coordinates:").grid(row=0, column=0, columnspan=4, sticky=tk.W, pady=(0, 5))
        
        ttk.Button(coord_frame, text="Grab Web TL", command=self.grab_web_tl).grid(row=1, column=0, padx=(0, 5))
        self.web_tl_var = tk.StringVar(value=f"{self.config.WEB_TL[0]}, {self.config.WEB_TL[1]}")
        ttk.Entry(coord_frame, textvariable=self.web_tl_var, width=10).grid(row=1, column=1, padx=(0, 10), sticky=(tk.W, tk.E))
        
        ttk.Button(coord_frame, text="Grab Web BR", command=self.grab_web_br).grid(row=1, column=2, padx=(0, 5))
        self.web_br_var = tk.StringVar(value=f"{self.config.WEB_BR[0]}, {self.config.WEB_BR[1]}")
        ttk.Entry(coord_frame, textvariable=self.web_br_var, width=10).grid(row=1, column=3, sticky=(tk.W, tk.E))
        
        # App coordinates
        ttk.Label(coord_frame, text="App Coordinates:").grid(row=2, column=0, columnspan=4, sticky=tk.W, pady=(10, 5))
        
        ttk.Button(coord_frame, text="Grab App TL", command=self.grab_app_tl).grid(row=3, column=0, padx=(0, 5))
        self.app_tl_var = tk.StringVar(value=f"{self.config.APP_TL[0]}, {self.config.APP_TL[1]}")
        ttk.Entry(coord_frame, textvariable=self.app_tl_var, width=10).grid(row=3, column=1, padx=(0, 10), sticky=(tk.W, tk.E))
        
        ttk.Button(coord_frame, text="Grab App BR", command=self.grab_app_br).grid(row=3, column=2, padx=(0, 5))
        self.app_br_var = tk.StringVar(value=f"{self.config.APP_BR[0]}, {self.config.APP_BR[1]}")
        ttk.Entry(coord_frame, textvariable=self.app_br_var, width=10).grid(row=3, column=3, sticky=(tk.W, tk.E))
        
        # Test buttons
        test_frame = ttk.Frame(coord_frame)
        test_frame.grid(row=4, column=0, columnspan=4, pady=(10, 0))
        
        ttk.Button(test_frame, text="Test Click Center (Web)", command=self.test_click_web).pack(side=tk.LEFT, padx=(0, 10))
        ttk.Button(test_frame, text="Test Click Center (App)", command=self.test_click_app).pack(side=tk.LEFT, padx=(0, 10))
        ttk.Button(test_frame, text="Reset Snapshot (Web)", command=self.reset_web_snapshot).pack(side=tk.LEFT, padx=(0, 10))
        ttk.Button(test_frame, text="Detect Log Window", command=self.detect_log_window).pack(side=tk.LEFT)
        
        # Parameters
        param_frame = ttk.LabelFrame(main_frame, text="Parameters", padding="10")
        param_frame.grid(row=row, column=0, columnspan=2, sticky=(tk.W, tk.E), pady=(0, 10))
        param_frame.columnconfigure(1, weight=1)
        param_frame.columnconfigure(3, weight=1)
        row += 1
        
        # Board size
        ttk.Label(param_frame, text="Board Size:").grid(row=0, column=0, sticky=tk.W, padx=(0, 5))
        self.board_size_var = tk.IntVar(value=self.config.BOARD_SIZE)
        ttk.Spinbox(param_frame, from_=5, to=25, textvariable=self.board_size_var, width=5).grid(row=0, column=1, sticky=tk.W, padx=(0, 20))
        
        # Center ratio
        ttk.Label(param_frame, text="Center Ratio:").grid(row=0, column=2, sticky=tk.W, padx=(0, 5))
        self.center_ratio_var = tk.DoubleVar(value=self.config.center_ratio)
        ttk.Scale(param_frame, from_=0.3, to=0.7, variable=self.center_ratio_var, orient=tk.HORIZONTAL).grid(row=0, column=3, sticky=(tk.W, tk.E))
        
        # Poll interval
        ttk.Label(param_frame, text="Poll Interval (s):").grid(row=1, column=0, sticky=tk.W, padx=(0, 5))
        self.poll_interval_var = tk.DoubleVar(value=self.config.POLL_INTERVAL)
        ttk.Spinbox(param_frame, from_=0.5, to=5.0, increment=0.1, textvariable=self.poll_interval_var, width=8).grid(row=1, column=1, sticky=tk.W, padx=(0, 20))
        
        # Click delay
        ttk.Label(param_frame, text="Click Delay (s):").grid(row=1, column=2, sticky=tk.W, padx=(0, 5))
        self.click_delay_var = tk.DoubleVar(value=self.config.CLICK_DELAY)
        ttk.Spinbox(param_frame, from_=0.1, to=2.0, increment=0.1, textvariable=self.click_delay_var, width=8).grid(row=1, column=3, sticky=tk.W)
        
        # Utility buttons
        util_frame = ttk.Frame(main_frame)
        util_frame.grid(row=row, column=0, columnspan=2, sticky=(tk.W, tk.E), pady=(0, 10))
        row += 1
        
        ttk.Button(util_frame, text="Save Config", command=self.save_config).pack(side=tk.LEFT, padx=(0, 10))
        ttk.Button(util_frame, text="Clear Last Moves", command=self.clear_last_moves).pack(side=tk.LEFT, padx=(0, 10))
        
        # TopMost checkbox
        self.topmost_var = tk.BooleanVar()
        ttk.Checkbutton(util_frame, text="Always on Top", variable=self.topmost_var, 
                       command=self.toggle_topmost).pack(side=tk.RIGHT)
        
        # Log section
        log_frame = ttk.LabelFrame(main_frame, text="Log", padding="10")
        log_frame.grid(row=row, column=0, columnspan=2, sticky=(tk.W, tk.E, tk.N, tk.S), pady=(0, 10))
        log_frame.columnconfigure(0, weight=1)
        log_frame.rowconfigure(0, weight=1)
        main_frame.rowconfigure(row, weight=1)
        
        self.log_text = scrolledtext.ScrolledText(log_frame, height=15, wrap=tk.WORD)
        self.log_text.grid(row=0, column=0, sticky=(tk.W, tk.E, tk.N, tk.S))
        
        # Bind coordinate entry changes
        self.web_tl_var.trace('w', self.on_coord_change)
        self.web_br_var.trace('w', self.on_coord_change)
        self.app_tl_var.trace('w', self.on_coord_change)
        self.app_br_var.trace('w', self.on_coord_change)
        
        # Bind hotkeys
        self.root.bind('<F8>', lambda e: self.toggle_sync())
        self.root.bind('<F9>', lambda e: self.reset_web_snapshot())
        
        self.log("Bot initialized. Configure coordinates and click Start to begin.")
        
        # Scan for available windows on startup
        self.scan_available_windows()
        
    def log(self, message: str):
        """Add message to log"""
        timestamp = time.strftime("%H:%M:%S")
        full_message = f"[{timestamp}] {message}"
        print(full_message)
        
        # Update GUI log
        self.log_text.insert(tk.END, full_message + "\n")
        self.log_text.see(tk.END)
        self.root.update_idletasks()
        
    def load_config(self):
        """Load configuration from JSON file"""
        try:
            if os.path.exists(self.config_file):
                with open(self.config_file, 'r') as f:
                    data = json.load(f)
                    
                # Update config with loaded data
                for key, value in data.items():
                    if hasattr(self.config, key):
                        if key in ['WEB_TL', 'WEB_BR', 'APP_TL', 'APP_BR']:
                            setattr(self.config, key, tuple(value))
                        else:
                            setattr(self.config, key, value)
                            
                self.log("Configuration loaded successfully.")
        except Exception as e:
            self.log(f"[ERROR] Failed to load config: {e}")
            
    def save_config(self):
        """Save current configuration to JSON file"""
        try:
            # Update config from GUI
            self.update_config_from_gui()
            
            # Convert to serializable dict
            config_dict = {
                'WEB_TL': list(self.config.WEB_TL),
                'WEB_BR': list(self.config.WEB_BR),
                'APP_TL': list(self.config.APP_TL),
                'APP_BR': list(self.config.APP_BR),
                'BOARD_SIZE': self.config.BOARD_SIZE,
                'center_ratio': self.config.center_ratio,
                'POLL_INTERVAL': self.config.POLL_INTERVAL,
                'CLICK_DELAY': self.config.CLICK_DELAY
            }
            
            with open(self.config_file, 'w') as f:
                json.dump(config_dict, f, indent=2)
                
            self.log("Configuration saved successfully.")
        except Exception as e:
            self.log(f"[ERROR] Failed to save config: {e}")
            
    def update_config_from_gui(self):
        """Update config object from GUI values"""
        try:
            # Parse coordinates
            self.config.WEB_TL = self.parse_coordinate(self.web_tl_var.get())
            self.config.WEB_BR = self.parse_coordinate(self.web_br_var.get())
            self.config.APP_TL = self.parse_coordinate(self.app_tl_var.get())
            self.config.APP_BR = self.parse_coordinate(self.app_br_var.get())
            
            # Update parameters
            self.config.BOARD_SIZE = self.board_size_var.get()
            self.config.center_ratio = self.center_ratio_var.get()
            self.config.POLL_INTERVAL = self.poll_interval_var.get()
            self.config.CLICK_DELAY = self.click_delay_var.get()
        except Exception as e:
            self.log(f"[ERROR] Failed to update config: {e}")
            
    def parse_coordinate(self, coord_str: str) -> Tuple[int, int]:
        """Parse coordinate string like '100, 200' to tuple"""
        try:
            parts = coord_str.split(',')
            if len(parts) == 2:
                x = int(parts[0].strip())
                y = int(parts[1].strip())
                return (x, y)
        except:
            pass
        return (0, 0)
        
    def on_coord_change(self, *args):
        """Handle coordinate entry changes"""
        self.update_config_from_gui()
        
    def grab_web_tl(self):
        """Grab current mouse position for Web Top-Left"""
        pos = pyautogui.position()
        self.config.WEB_TL = (pos.x, pos.y)
        self.web_tl_var.set(f"{pos.x}, {pos.y}")
        self.log(f"Web TL set to: ({pos.x}, {pos.y})")
        
    def grab_web_br(self):
        """Grab current mouse position for Web Bottom-Right"""
        pos = pyautogui.position()
        self.config.WEB_BR = (pos.x, pos.y)
        self.web_br_var.set(f"{pos.x}, {pos.y}")
        self.log(f"Web BR set to: ({pos.x}, {pos.y})")
        
    def grab_app_tl(self):
        """Grab current mouse position for App Top-Left"""
        pos = pyautogui.position()
        self.config.APP_TL = (pos.x, pos.y)
        self.app_tl_var.set(f"{pos.x}, {pos.y}")
        self.log(f"App TL set to: ({pos.x}, {pos.y})")
        
    def grab_app_br(self):
        """Grab current mouse position for App Bottom-Right"""
        pos = pyautogui.position()
        self.config.APP_BR = (pos.x, pos.y)
        self.app_br_var.set(f"{pos.x}, {pos.y}")
        self.log(f"App BR set to: ({pos.x}, {pos.y})")
        
    def test_click_web(self):
        """Test click center position on web board"""
        try:
            self.update_config_from_gui()
            center_x, center_y = self.get_web_cell_center(7, 7)
            self.log(f"Test clicking Web center at ({center_x}, {center_y})")
            self.click_position(center_x, center_y)
        except Exception as e:
            self.log(f"[ERROR] Test click web failed: {e}")
            
    def test_click_app(self):
        """Test click center position on app board"""
        try:
            self.update_config_from_gui()
            center_x, center_y = self.get_app_cell_center(7, 7)
            self.log(f"Test clicking App center at ({center_x}, {center_y})")
            self.click_position(center_x, center_y)
        except Exception as e:
            self.log(f"[ERROR] Test click app failed: {e}")
            
    def reset_web_snapshot(self):
        """Reset web baseline snapshot"""
        self.prev_state_web = None
        self.pending_web_move = None
        self.log("[WEB] Snapshot reset")
        
    def clear_last_moves(self):
        """Clear last move tracking"""
        self.last_web_move = None
        self.last_app_move = None
        self.ai_last_idx = -1
        self.last_log_content = ""
        self.log("Last moves cleared")
        
    def toggle_topmost(self):
        """Toggle window always on top"""
        self.root.attributes('-topmost', self.topmost_var.get())
        
    def toggle_sync(self):
        """Toggle start/stop sync (hotkey handler)"""
        if self.running:
            self.stop_sync()
        else:
            self.start_sync()
            
    def scan_available_windows(self):
        """Scan and log all available windows for debugging"""
        try:
            desktop = pywinauto.Desktop(backend="win32")
            windows = desktop.windows()
            
            self.log(f"[SCAN] Found {len(windows)} total windows")
            
            log_windows = []
            piskvork_windows = []
            
            for i, window in enumerate(windows):
                try:
                    title = window.window_text()
                    class_name = window.class_name()
                    
                    if title.strip():  # Only process windows with titles
                        # Check for potential log windows
                        title_lower = title.lower()
                        if "log" in title_lower:
                            log_windows.append(f"'{title}' (class: {class_name})")
                        if "piskvork" in title_lower or "gomoku" in title_lower:
                            piskvork_windows.append(f"'{title}' (class: {class_name})")
                            
                except Exception as e:
                    continue
                    
            # Report findings
            if log_windows:
                self.log(f"[SCAN] Found {len(log_windows)} Log-related windows:")
                for log_win in log_windows[:5]:  # Limit to first 5
                    self.log(f"[SCAN]   - {log_win}")
            else:
                self.log("[SCAN] No Log-related windows found")
                
            if piskvork_windows:
                self.log(f"[SCAN] Found {len(piskvork_windows)} Piskvork-related windows:")
                for pisk_win in piskvork_windows:
                    self.log(f"[SCAN]   - {pisk_win}")
            else:
                self.log("[SCAN] No Piskvork-related windows found")
                
            # Try immediate log detection
            if log_windows or piskvork_windows:
                try:
                    test_content = self.get_piskvork_log()
                    self.log(f"[SCAN] Successfully accessed Log window, content: {len(test_content)} chars")
                except Exception as e:
                    self.log(f"[SCAN] Could not access Log window automatically: {e}")
                    
        except Exception as e:
            self.log(f"[ERROR] Failed to scan windows: {e}")
            
    def detect_log_window(self):
        """Detect and list possible Piskvork Log windows"""
        try:
            desktop = pywinauto.Desktop(backend="win32")
            windows = desktop.windows()
            
            log_candidates = []
            
            # Find windows containing "Log" or "Piskvork"
            for window in windows:
                try:
                    title = window.window_text()
                    if title and ("Log" in title or "Piskvork" in title):
                        log_candidates.append((window, title, window.class_name()))
                except Exception:
                    continue
                    
            if not log_candidates:
                messagebox.showwarning("No Log Windows", 
                                     "No windows found containing 'Log' or 'Piskvork'.\n\n"
                                     "Please make sure Piskvork is running and the Log window is open.")
                self.log("[WARNING] No Piskvork Log windows detected")
                return
                
            # Show selection dialog if multiple candidates
            if len(log_candidates) == 1:
                window, title, class_name = log_candidates[0]
                result = messagebox.askyesno("Confirm Log Window", 
                                           f"Found Log window:\n\n"
                                           f"Title: '{title}'\n"
                                           f"Class: {class_name}\n\n"
                                           f"Use this window for log access?")
                if result:
                    self.test_log_window_access(window, title)
            else:
                # Multiple candidates - show list
                choice_text = "Multiple Log windows found:\n\n"
                for i, (_, title, class_name) in enumerate(log_candidates):
                    choice_text += f"{i+1}. '{title}' (class: {class_name})\n"
                choice_text += "\nPlease select the correct Piskvork Log window manually."
                
                messagebox.showinfo("Multiple Log Windows", choice_text)
                self.log("[INFO] Multiple Log window candidates found - manual selection needed")
                
        except Exception as e:
            self.log(f"[ERROR] Failed to detect log windows: {e}")
            messagebox.showerror("Detection Error", f"Failed to detect log windows:\n{e}")
            
    def test_log_window_access(self, window, title):
        """Test access to a specific log window"""
        try:
            self.log(f"[TEST] Testing access to window: '{title}'")
            
            # Try to find copy button
            copy_button = None
            
            # Method 1: Direct title match
            try:
                copy_button = window.child_window(title="&Copy to clipboard", control_type="Button")
                copy_button.wait("exists", timeout=2)
                self.log("[TEST] Found copy button using direct title match")
            except Exception:
                pass
                
            # Method 2: Regex search
            if copy_button is None:
                try:
                    copy_button = window.child_window(title_re=".*Copy.*", control_type="Button")
                    copy_button.wait("exists", timeout=2)
                    self.log("[TEST] Found copy button using regex search")
                except Exception:
                    pass
                    
            # Method 3: Search all buttons
            if copy_button is None:
                try:
                    buttons = window.descendants(control_type="Button")
                    for btn in buttons:
                        btn_text = btn.window_text()
                        if "Copy" in btn_text or "copy" in btn_text:
                            copy_button = btn
                            self.log(f"[TEST] Found copy button via search: '{btn_text}'")
                            break
                except Exception:
                    pass
                    
            if copy_button:
                # Test click
                copy_button.click()
                time.sleep(0.2)
                
                # Test clipboard
                test_content = pyperclip.paste()
                
                # Store successful detection
                self.detected_log_window = window
                self.detected_copy_button = copy_button
                
                messagebox.showinfo("Success", 
                                   f"Successfully accessed Log window!\n\n"
                                   f"Window: '{title}'\n"
                                   f"Copy button found and working.\n"
                                   f"Clipboard content length: {len(test_content)} chars")
                self.log(f"[SUCCESS] Log window access configured successfully")
            else:
                messagebox.showerror("Copy Button Not Found", 
                                   f"Found Log window '{title}' but cannot locate Copy button.\n\n"
                                   f"Please ensure the Log window is fully loaded.")
                self.log(f"[ERROR] Copy button not found in window: '{title}'")
                
        except Exception as e:
            self.log(f"[ERROR] Failed to test log window access: {e}")
            messagebox.showerror("Access Test Failed", f"Failed to test log window access:\n{e}")
            
    def validate_config(self) -> bool:
        """Validate configuration before starting"""
        self.update_config_from_gui()
        
        # Check coordinates
        if (self.config.WEB_TL == (0, 0) or self.config.WEB_BR == (0, 0) or
            self.config.APP_TL == (0, 0) or self.config.APP_BR == (0, 0)):
            messagebox.showerror("Configuration Error", 
                               "Please calibrate all four coordinates (Web TL/BR, App TL/BR) before starting.")
            return False
            
        # Check if coordinates make sense
        if (self.config.WEB_TL[0] >= self.config.WEB_BR[0] or 
            self.config.WEB_TL[1] >= self.config.WEB_BR[1] or
            self.config.APP_TL[0] >= self.config.APP_BR[0] or 
            self.config.APP_TL[1] >= self.config.APP_BR[1]):
            messagebox.showerror("Configuration Error", 
                               "Invalid coordinates. Top-Left should be above and to the left of Bottom-Right.")
            return False
            
        # Check Piskvork Log window
        try:
            test_content = self.get_piskvork_log()
            self.log(f"Piskvork Log window found and accessible. Content length: {len(test_content)} chars")
        except Exception as e:
            self.log(f"[WARNING] Piskvork Log window issue: {e}")
            result = messagebox.askokcancel("Piskvork Warning", 
                                          f"Cannot access Piskvork Log window:\n{e}\n\n"
                                          "The bot will attempt to find the Log window automatically during operation.\n\n"
                                          "To improve detection, you can:\n"
                                          "1. Click 'Detect Log Window' button to test\n"
                                          "2. Ensure Piskvork Log window is open and visible\n\n"
                                          "Continue anyway?")
            if not result:
                return False
            self.log("[INFO] Continuing with automatic Log window detection during operation")
            
        return True
        
    def start_sync(self):
        """Start the synchronization process"""
        if not self.validate_config():
            return
            
        self.running = True
        self.ai_goes_first = (self.first_var.get() == "App/AI first")
        
        # Update GUI
        self.start_btn.config(state="disabled")
        self.stop_btn.config(state="normal")
        self.status_label.config(text="Status: Running")
        
        # Initialize state
        self.state = GameState.INIT
        self.reset_web_snapshot()
        self.clear_last_moves()
        
        if self.ai_goes_first:
            self.log("[INIT] App/AI goes first mode")
            self.expected_source = MoveSource.APP
            # Immediately place center move on web
            self.root.after(100, self.place_initial_move)
        else:
            self.log("[INIT] Web/Human goes first mode - waiting for human move")
            self.expected_source = MoveSource.WEB
            self.turn_label.config(text="Turn: Web/Human")
            
        # Start monitoring thread
        self.monitoring_thread = threading.Thread(target=self.monitoring_loop, daemon=True)
        self.monitoring_thread.start()
        
    def place_initial_move(self):
        """Place initial center move for AI first mode"""
        try:
            # Take baseline snapshot first
            self.capture_web_state()
            
            # Click center on web
            center_x, center_y = self.get_web_cell_center(7, 7)
            self.log(f"[INIT] App first → push (7,7) to Web at ({center_x}, {center_y})")
            self.click_position(center_x, center_y)
            
            # Update state
            self.state = GameState.TURN_WEB
            self.expected_source = MoveSource.WEB
            self.turn_label.config(text="Turn: Web/Human")
            self.last_app_move = (7, 7)
            
            # Wait for animation to settle, then take new baseline
            self.root.after(int(self.config.WAIT_AFTER_CLICK * 1000), self.capture_web_state)
            
        except Exception as e:
            self.log(f"[ERROR] Failed to place initial move: {e}")
            
    def stop_sync(self):
        """Stop the synchronization process"""
        self.running = False
        self.state = GameState.STOPPED
        
        # Update GUI
        self.start_btn.config(state="normal")
        self.stop_btn.config(state="disabled")
        self.status_label.config(text="Status: Stopped")
        self.turn_label.config(text="Turn: N/A")
        
        self.log("Synchronization stopped.")
        
    def monitoring_loop(self):
        """Main monitoring loop running in separate thread"""
        while self.running:
            try:
                if self.state in [GameState.TURN_WEB, GameState.TURN_APP]:
                    self.check_for_moves()
                    
                time.sleep(self.config.POLL_INTERVAL)
                
            except Exception as e:
                self.log(f"[ERROR] Monitoring loop error: {e}")
                time.sleep(1)  # Brief pause before continuing
                
    def check_for_moves(self):
        """Check for new moves from both sources"""
        try:
            # Check web side
            if self.expected_source == MoveSource.WEB:
                self.check_web_moves()
                
            # Check app side  
            if self.expected_source == MoveSource.APP:
                self.check_app_moves()
                
        except Exception as e:
            self.log(f"[ERROR] Error checking moves: {e}")
            
    def check_web_moves(self):
        """Check for new moves on web side"""
        try:
            current_state = self.capture_web_state()
            if current_state is None or self.prev_state_web is None:
                return
                
            # Find differences
            diff = current_state - self.prev_state_web
            new_positions = np.where(diff != 0)
            
            if len(new_positions[0]) == 0:
                # No changes
                self.pending_web_move = None
                return
            elif len(new_positions[0]) > 1:
                # Multiple changes - likely animation/noise
                self.log("[WEB] ambiguous diff (>1 cells), retry")
                self.pending_web_move = None
                return
                
            # Single change detected
            row, col = new_positions[0][0], new_positions[1][0]
            new_move = (row, col)
            
            # Debounce logic
            current_time = time.time()
            if self.pending_web_move == new_move:
                # Same move as before
                if current_time - self.pending_web_time >= self.config.confirm_gap:
                    # Confirmed!
                    self.process_web_move(row, col, current_state[row, col])
                    self.pending_web_move = None
            else:
                # New pending move
                self.pending_web_move = new_move
                self.pending_web_time = current_time
                
        except Exception as e:
            self.log(f"[ERROR] Error checking web moves: {e}")
            
    def process_web_move(self, row: int, col: int, piece_type: int):
        """Process confirmed web move"""
        try:
            piece_name = "black" if piece_type == 1 else "white"
            self.log(f"[WEB] Confirmed move: ({row},{col}) = {piece_name}")
            
            # Click on app
            app_x, app_y = self.get_app_cell_center(row, col)
            self.log(f"[➡️ WEB→APP] Clicking ({row},{col}) at ({app_x},{app_y})")
            self.click_position(app_x, app_y)
            
            # Update state
            self.last_web_move = (row, col)
            self.expected_source = MoveSource.APP
            self.state = GameState.TURN_APP
            self.root.after(0, lambda: self.turn_label.config(text="Turn: App/AI"))
            
            # Update baseline after animation settles
            self.root.after(int(self.config.WAIT_AFTER_CLICK * 1000), self.capture_web_state)
            
        except Exception as e:
            self.log(f"[ERROR] Error processing web move: {e}")
            
    def check_app_moves(self):
        """Check for new moves from app (Piskvork log)"""
        try:
            log_content = self.get_piskvork_log()
            if log_content == self.last_log_content:
                return  # No new content
                
            # Parse moves
            moves = self.parse_log_moves(log_content)
            
            if moves:
                # Find AI moves based on parity
                ai_moves = []
                for idx, move in moves:
                    is_ai_move = (idx % 2 == 0) if self.ai_goes_first else (idx % 2 == 1)
                    if is_ai_move and idx > self.ai_last_idx:
                        ai_moves.append((idx, move))
                        
                if ai_moves:
                    # Process latest AI move
                    latest_idx, (row, col) = ai_moves[-1]
                    self.process_app_move(latest_idx, row, col)
                    
            self.last_log_content = log_content
            
        except Exception as e:
            # Don't crash on log access failures - just log and retry next time
            if "Cannot access Piskvork Log window" in str(e):
                self.log(f"[WARNING] Log window access failed, will retry: {e}")
                # Clear cached window to force re-detection
                self.detected_log_window = None
                self.detected_copy_button = None
            else:
                self.log(f"[ERROR] Error checking app moves: {e}")
            
    def process_app_move(self, move_idx: int, row: int, col: int):
        """Process confirmed app move"""
        try:
            self.log(f"[APP] AI move #{move_idx}: ({row},{col})")
            
            # Click on web
            web_x, web_y = self.get_web_cell_center(row, col)
            self.log(f"[➡️ APP→WEB] Clicking ({row},{col}) at ({web_x},{web_y})")
            self.click_position(web_x, web_y)
            
            # Update state
            self.last_app_move = (row, col)
            self.ai_last_idx = move_idx
            self.expected_source = MoveSource.WEB
            self.state = GameState.TURN_WEB
            self.root.after(0, lambda: self.turn_label.config(text="Turn: Web/Human"))
            
            # Update baseline after animation settles
            self.root.after(int(self.config.WAIT_AFTER_CLICK * 1000), self.capture_web_state)
            
        except Exception as e:
            self.log(f"[ERROR] Error processing app move: {e}")
            
    def get_piskvork_log(self) -> str:
        """Get log content from Piskvork Log window with robust detection"""
        try:
            # Use previously detected window if available
            if self.detected_log_window and self.detected_copy_button:
                try:
                    # Test if window still exists
                    self.detected_log_window.wait("exists", timeout=1)
                    
                    # Click copy button
                    self.detected_copy_button.click()
                    time.sleep(0.1)
                    
                    # Get clipboard content
                    content = pyperclip.paste()
                    return content
                    
                except Exception as e:
                    self.log(f"[WARNING] Previously detected window no longer accessible: {e}")
                    # Clear cached window and try fresh detection
                    self.detected_log_window = None
                    self.detected_copy_button = None
            
            # Fresh detection needed
            return self._detect_and_access_log_window()
            
        except Exception as e:
            raise Exception(f"Cannot access Piskvork Log window: {e}")
            
    def _detect_and_access_log_window(self) -> str:
        """Detect and access Piskvork Log window dynamically"""
        try:
            desktop = pywinauto.Desktop(backend="win32")
            windows = desktop.windows()
            
            # Find candidate windows
            log_candidates = []
            
            for window in windows:
                try:
                    title = window.window_text()
                    if not title:
                        continue
                        
                    # Check for Log window patterns
                    title_lower = title.lower()
                    if ("log" in title_lower and ("piskvork" in title_lower or "gomoku" in title_lower)) or \
                       ("log" in title_lower and window.class_name() == "#32770") or \
                       title == "Log":
                        log_candidates.append((window, title))
                        
                except Exception:
                    continue
                    
            if not log_candidates:
                raise Exception("No Piskvork Log windows found. Please ensure Piskvork is running with Log window open.")
                
            # Try each candidate
            for window, title in log_candidates:
                try:
                    self.log(f"[DEBUG] Trying Log window: '{title}'")
                    
                    # Find copy button
                    copy_button = None
                    
                    # Method 1: Standard title
                    try:
                        copy_button = window.child_window(title="&Copy to clipboard", control_type="Button")
                        copy_button.wait("exists", timeout=1)
                    except Exception:
                        pass
                        
                    # Method 2: Regex search
                    if copy_button is None:
                        try:
                            copy_button = window.child_window(title_re=".*Copy.*", control_type="Button")
                            copy_button.wait("exists", timeout=1)
                        except Exception:
                            pass
                            
                    # Method 3: Search all buttons
                    if copy_button is None:
                        try:
                            buttons = window.descendants(control_type="Button")
                            for btn in buttons:
                                btn_text = btn.window_text()
                                if "Copy" in btn_text or "copy" in btn_text.lower():
                                    copy_button = btn
                                    break
                        except Exception:
                            pass
                            
                    if copy_button:
                        # Test access
                        copy_button.click()
                        time.sleep(0.1)
                        
                        content = pyperclip.paste()
                        
                        # Cache successful detection
                        self.detected_log_window = window
                        self.detected_copy_button = copy_button
                        
                        self.log(f"[SUCCESS] Connected to Log window: '{title}'")
                        return content
                    else:
                        self.log(f"[WARNING] Copy button not found in window: '{title}'")
                        
                except Exception as e:
                    self.log(f"[WARNING] Failed to access window '{title}': {e}")
                    continue
                    
            # If we get here, no windows worked
            raise Exception("Found Log window candidates but could not access Copy button. "
                          "Please ensure the Log window is fully loaded and visible.")
            
        except Exception as e:
            raise Exception(f"Log window detection failed: {e}")
            
    def parse_log_moves(self, log_content: str) -> List[Tuple[int, Tuple[int, int]]]:
        """Parse moves from Piskvork log content"""
        moves = []
        
        # Pattern: index) [row,col], time
        pattern = r'^\s*(\d+)\)\s*\[(\d+),\s*(\d+)\]'
        
        for line in log_content.split('\n'):
            match = re.match(pattern, line.strip())
            if match:
                idx = int(match.group(1))
                row = int(match.group(2))
                col = int(match.group(3))
                moves.append((idx, (row, col)))
                
        return moves
        
    def capture_web_state(self) -> Optional[np.ndarray]:
        """Capture and analyze web board state"""
        try:
            # Calculate region
            x1, y1 = self.config.WEB_TL
            x2, y2 = self.config.WEB_BR
            width = x2 - x1
            height = y2 - y1
            
            # Capture screenshot
            screenshot = pyautogui.screenshot(region=(x1, y1, width, height))
            
            # Convert to grayscale
            gray_img = screenshot.convert('L')
            img_array = np.array(gray_img)
            
            # Analyze board state
            board_state = self.analyze_board_image(img_array)
            
            # Update previous state
            if self.prev_state_web is None:
                self.log("[WEB] Initial snapshot captured")
            self.prev_state_web = board_state.copy()
            
            return board_state
            
        except Exception as e:
            self.log(f"[ERROR] Error capturing web state: {e}")
            return None
            
    def analyze_board_image(self, img_array: np.ndarray) -> np.ndarray:
        """Analyze grayscale image to detect board state"""
        height, width = img_array.shape
        board_size = self.config.BOARD_SIZE
        center_ratio = self.config.center_ratio
        
        # Calculate cell dimensions
        cell_width = width / board_size
        cell_height = height / board_size
        
        # Calculate dynamic thresholds
        mean_intensity = np.mean(img_array)
        std_intensity = np.std(img_array)
        
        dark_th = max(40, min(140, mean_intensity - 2 * std_intensity))
        light_th = max(160, min(230, mean_intensity + 2 * std_intensity))
        
        # Initialize board state
        board_state = np.zeros((board_size, board_size), dtype=int)
        
        for row in range(board_size):
            for col in range(board_size):
                # Calculate cell boundaries
                x1 = int(col * cell_width)
                y1 = int(row * cell_height)
                x2 = int((col + 1) * cell_width)
                y2 = int((row + 1) * cell_height)
                
                # Extract center patch
                center_w = int((x2 - x1) * center_ratio)
                center_h = int((y2 - y1) * center_ratio)
                center_x1 = x1 + (x2 - x1 - center_w) // 2
                center_y1 = y1 + (y2 - y1 - center_h) // 2
                center_x2 = center_x1 + center_w
                center_y2 = center_y1 + center_h
                
                # Ensure bounds
                center_x1 = max(0, center_x1)
                center_y1 = max(0, center_y1)
                center_x2 = min(width, center_x2)
                center_y2 = min(height, center_y2)
                
                if center_x2 > center_x1 and center_y2 > center_y1:
                    center_patch = img_array[center_y1:center_y2, center_x1:center_x2]
                    mean_val = np.mean(center_patch)
                    
                    # Classify based on intensity
                    if mean_val < dark_th:
                        board_state[row, col] = 1  # Black
                    elif mean_val > light_th:
                        board_state[row, col] = 2  # White
                    else:
                        board_state[row, col] = 0  # Empty
                        
        return board_state
        
    def get_web_cell_center(self, row: int, col: int) -> Tuple[int, int]:
        """Get pixel coordinates for web board cell center"""
        x1, y1 = self.config.WEB_TL
        x2, y2 = self.config.WEB_BR
        
        width = x2 - x1
        height = y2 - y1
        
        cell_width = width / self.config.BOARD_SIZE
        cell_height = height / self.config.BOARD_SIZE
        
        center_x = int(x1 + (col + 0.5) * cell_width)
        center_y = int(y1 + (row + 0.5) * cell_height)
        
        return (center_x, center_y)
        
    def get_app_cell_center(self, row: int, col: int) -> Tuple[int, int]:
        """Get pixel coordinates for app board cell center"""
        x1, y1 = self.config.APP_TL
        x2, y2 = self.config.APP_BR
        
        width = x2 - x1
        height = y2 - y1
        
        cell_width = width / self.config.BOARD_SIZE
        cell_height = height / self.config.BOARD_SIZE
        
        center_x = int(x1 + (col + 0.5) * cell_width)
        center_y = int(y1 + (row + 0.5) * cell_height)
        
        return (center_x, center_y)
        
    def click_position(self, x: int, y: int):
        """Click at specified position with smooth movement"""
        try:
            # Add click delay
            time.sleep(self.config.CLICK_DELAY)
            
            # Move mouse smoothly
            pyautogui.moveTo(x, y, duration=self.config.MOVE_DURATION)
            
            # Click
            pyautogui.click()
            
            # Wait after click
            time.sleep(self.config.WAIT_AFTER_CLICK)
            
        except Exception as e:
            self.log(f"[ERROR] Click failed at ({x},{y}): {e}")
            
    def run(self):
        """Start the GUI application"""
        try:
            self.root.mainloop()
        except KeyboardInterrupt:
            self.log("Application interrupted by user")
        except Exception as e:
            self.log(f"[ERROR] Application error: {e}")
            

def main():
    """Main entry point"""
    print("Caro 2-Way Auto Sync Bot")
    print("=" * 40)
    print("Required libraries: pyautogui, Pillow, numpy, pywinauto, pyperclip")
    print("Make sure Piskvork is running with Log window visible.")
    print("\nHotkeys:")
    print("  F8: Start/Stop sync")
    print("  F9: Reset web snapshot")
    print("\nStarting application...")
    
    try:
        bot = CaroSyncBot()
        bot.run()
    except Exception as e:
        print(f"Failed to start application: {e}")
        input("Press Enter to exit...")
        
if __name__ == "__main__":
    main()