# Save Live Captions

**Tired of losing live captions on Windows?**  This is a simple tool to save the content of live captions! The saved text document is like following:
><img width="1187" height="477" alt="image" src="https://github.com/user-attachments/assets/78f3a0df-80f3-4e40-bc0e-9137910352c6" />

###  Features

---
- ✨Save live captions to a text file.
- 😃Minimalist floating dashboard.
- **😎Customizable save options. (save location and quality option in `config.py`)**
- Automatically opens Windows Live Captions when needed and tries to include microphone audio.

###  Installation
### Option 1: Quick Start (Executable)
You can download the latest version from the [Releases](../../releases) page.

> [!IMPORTANT]
> **Note on Antivirus Alerts:** If you encounter a malware warning for the `.exe` file, it is likely a **false positive** due to the lack of a digital signature. If you worry about this, try option 2 as follows.

### Option 2: Run from Source (Recommended for Security)
If you prefer to run the code directly, follow these steps in your bash/PowerShell/cmd:

1. **Clone this repo**:
   ```bash
   git clone https://github.com/LiveCaptionsHelper/SaveLiveCaptions.git
   ```
2. **Install dependencies**:
   ```bash
   pip install -r requirements.txt
   ```
3. **Run the tool**:
   ```bash
   python src/main.py
   ```
   > **Good News, You can now edit the `src/function/config.py` to modify the quality of saving on your own.**

### Guidelines

---

1. Launch the app to start saving captions automatically. When the app launches Windows Live Captions, it also tries to include microphone audio. If microphone status is unknown or setup fails, check **Settings > Preferences > Include microphone audio** in Live Captions. The tool saves text only.
2. Use **停止录制** to finish. Recording stays stopped until you select **开始录制** or relaunch the app. Captions are appended in order without a final rewrite. Corrections can appear as separate lines.
3. The default folder is **Documents/会议转录**. **更改目录** remembers a new destination for subsequent recordings. Click the filename to open the transcript or **打开目录** to locate it.
4. Use **×** or **Esc** to save and exit. The app leaves a previously open Live Captions window alone. Set `CLOSE_LIVE_CAPTIONS_ON_EXIT = False` to always leave it open.

![Captions File Example](./assets/captionsFile.png)

## License

This project is licensed under the MIT License.


