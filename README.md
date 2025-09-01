# Caro 2-Way Auto Sync Bot - Installation & Usage Guide

## 📋 Requirements

- Windows OS
- Python 3.13+ (64-bit)
- Piskvork (32-bit gomoku AI application)
- Web browser with papergames.io open

## 🚀 Installation

1. **Install Python dependencies:**
```bash
pip install pyautogui pillow numpy pywinauto pyperclip
```

2. **Download and setup:**
   - Download `caro_sync_2way_auto.py`
   - Place it in your desired folder

## 🎯 Setup Instructions

### 1. Prepare Applications
- Open **Piskvork** and start a new game
- Open the **Log window** in Piskvork (View → Log Window)
- Keep the Log window visible during gameplay
- Open **papergames.io** in your browser and start a Gomoku/Caro game

### 2. Run the Bot
```bash
python caro_sync_2way_auto.py
```

### 3. Calibrate Coordinates
**IMPORTANT: You must calibrate coordinates before first use!**

1. **Web Coordinates:**
   - Position your mouse at the **top-left corner** of the web game board
   - Click "Grab Web TL" button
   - Position your mouse at the **bottom-right corner** of the web game board  
   - Click "Grab Web BR" button

2. **App Coordinates:**
   - Position your mouse at the **top-left corner** of the Piskvork game board
   - Click "Grab App TL" button
   - Position your mouse at the **bottom-right corner** of the Piskvork game board
   - Click "Grab App BR" button

3. **Test Setup:**
   - Click "Test Click Center (Web)" to verify web board calibration
   - Click "Test Click Center (App)" to verify app board calibration
   - Click "Detect Log Window" to scan and test Piskvork Log window access
   - Both test clicks should hit the center position (7,7) of their respective boards

### 4. Configure Game Mode
- **App/AI first**: Bot immediately places center move on web, then syncs moves
- **Web/Human first**: Bot waits for human move on web, then syncs with app

### 5. Start Synchronization
- Click **Start** to begin auto-sync
- The bot will automatically detect and synchronize moves between web and app
- Click **Stop** to end synchronization

## 🎮 How It Works

### App/AI First Mode:
1. Click Start → Bot immediately places (7,7) on web
2. Bot waits for human move on web → automatically clicks same position on app  
3. Bot waits for AI move in Piskvork log → automatically clicks same position on web
4. Repeats steps 2-3 until game ends

### Web/Human First Mode:
1. Click Start → Bot waits for human move on web
2. Human makes move on web → Bot clicks same position on app
3. AI responds in Piskvork → Bot clicks AI move on web  
4. Repeats steps 2-3 until game ends

## ⚙️ Parameters

- **Board Size**: Usually 15 for standard Gomoku
- **Center Ratio**: How much of each cell center to analyze (0.3-0.7)
- **Poll Interval**: How often to check for moves (seconds)
- **Click Delay**: Pause before clicking (seconds)

## 🔥 Hotkeys

- **F8**: Start/Stop synchronization
- **F9**: Reset web board snapshot

## 🐛 Troubleshooting

### "Cannot access Piskvork Log window"
- The bot now automatically scans for Piskvork Log windows
- Use the "Detect Log Window" button to manually test and select the correct window
- Make sure Piskvork is running with the Log window open (View → Log Window)
- The bot will retry automatically if the window becomes temporarily unavailable
- Check the log output for detailed window scanning results

### "Configuration Error" 
- Calibrate all four coordinates (Web TL/BR, App TL/BR)
- Ensure Top-Left coordinates are above and left of Bottom-Right

### Moves not detected properly
- Try adjusting the "Center Ratio" parameter
- Click "Reset Snapshot (Web)" to refresh baseline
- Ensure good lighting and contrast between pieces and board

### Bot clicks wrong positions
- Re-calibrate coordinates more precisely
- Make sure board areas are clearly visible
- Avoid overlapping windows during gameplay

## 💡 Tips

- **New**: Use "Detect Log Window" button to test Piskvork Log access before starting
- The bot automatically scans for available windows on startup
- Save your configuration after calibrating coordinates
- Use "Always on Top" to keep bot window visible
- Monitor the log output for debugging information
- The bot includes debounce logic to avoid false positives from animations
- Log window detection is now robust and handles window title variations

## 🚨 Safety Notes

- pyautogui.FAILSAFE is enabled - move mouse to top-left corner to emergency stop
- The bot will not function if Piskvork log window is not accessible
- All moves are logged for debugging and verification

Enjoy your automated Gomoku synchronization! 🎯