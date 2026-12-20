# Kadatha - The Ultimate Nuke File Browser

## Overview

Kadatha is a highly advanced, high-performance file browser and asset management plugin built specifically for **The Foundry's Nuke** (version 15+). 

Standard file dialogs often fall short in complex visual effects pipelines. They struggle to read massive directories containing thousands of `.exr` files, they lack native video previews, and they don't understand pipeline versioning (e.g., `v01`, `v02`). Kadatha was engineered from the ground up to solve these exact problems.

**Why use Kadatha instead of the default file browser?**
- **Speed**: Kadatha uses multi-threaded background scanning. It scans your network drives in parallel, meaning you don't have to wait for the UI to freeze while it looks for files.
- **Smart Sequence Bundling**: It automatically detects padded frame numbers (`render_001.exr`, `render_002.exr`) and visually collapses them into a single, clean item (`render_####.exr`).
- **Visual Previews**: Hover over any video or image sequence to instantly watch a scrubbable "filmstrip" playback.
- **Intelligent Grouping**: Kadatha understands versioning. It groups `v01`, `v02`, and `v03` of the same asset under an expandable drop-down menu so you can keep your workspace organized.

---

## 1. Installation & Prerequisites

### Prerequisites
1. **Nuke**: Version 15.0 or higher. Kadatha utilizes `PySide6` for its modern interface, which was introduced in the Nuke 15 update.
2. **FFmpeg (Crucial for Previews)**: Kadatha uses FFmpeg under the hood to generate image thumbnails and hover-previews for video files (`.mov`, `.mp4`) and image sequences. Without FFmpeg, Kadatha will still browse files perfectly, but the preview panel will remain blank.

### Step-by-Step Installation Guide

For absolute beginners, here is exactly how to install the plugin into Nuke:

1. **Locate your `.nuke` folder**:
   - Windows: `C:\Users\YOUR_USERNAME\.nuke`
   - Mac: `/Users/YOUR_USERNAME/.nuke`
   - Linux: `/home/YOUR_USERNAME/.nuke`
2. **Copy the Plugin**: 
   - Download the Kadatha repository.
   - Copy the entire `Kadatha` folder into your `.nuke` folder (or your studio's shared plugin directory).
3. **Edit your `init.py` or `menu.py`**:
   - Inside your `.nuke` folder, look for a file called `menu.py`. If it doesn't exist, create a new text file and name it `menu.py`.
   - Open it in a text editor and add this line of python code:
     ```python
     nuke.pluginAddPath('./Kadatha')
     ```
     *(Note: If you placed it in a specific sub-folder, adjust the path accordingly).*
4. **Restart Nuke**: Close any open Nuke instances and launch it again.

---

## 2. Launching Kadatha

Once successfully installed, launching Kadatha is simple:
1. Look at the very top menu bar in Nuke.
2. Click on the **Viewer** dropdown menu.
3. Select **Kadatha**.

This will spawn the Kadatha UI as a floating window. 
**Pro-Tip**: Because Kadatha is built as a native Nuke dockable widget, you can grab the tab header and dock it anywhere in your Nuke layout. Many artists prefer to dock it right next to their Node Graph or Properties bin, or place it on a second monitor for dedicated asset browsing.

---

## 3. Deep Dive: The User Interface

Kadatha's interface is broken down into several highly functional quadrants. Here is an exhaustive breakdown of every button and panel:

### 3.1 The Top Navigation & Search Bar
- **Path Input Field**: The main text box at the top. It displays your current directory. You can click inside it, manually paste a file path from Windows Explorer, and press `Enter` to jump straight there.
- **Up Arrow Button**: Navigates exactly one folder up in the hierarchy.
- **Refresh Button**: Forces Kadatha to re-scan the current directory. Useful if a render just finished and hasn't appeared yet.
- **Favorites Bar**: Directly below the path input is a row of quick-access buttons. These are your "Favorites". Clicking any of these buttons acts as a hyper-speed shortcut to that folder.
- **Search Box**: A real-time search filter. (See section 5.1 for advanced search logic).
- **Settings (Gear Icon)**: Located in the top right. This opens the advanced Configuration Dialog.

### 3.2 The Sidebar (Tree View)
Located on the left side, the sidebar provides a classic folder hierarchy.
- **Expand/Collapse**: Click the arrows next to folders to peek inside them without actually changing your current working directory.
- **Toggle Visibility**: There is a toggle button in the UI to completely hide the sidebar if you prefer a wider view for your main files.

### 3.3 The Main File View Panel
This is the heart of Kadatha, where your files and sequences populate. You have three distinct ways to view your files, accessible via tabs/dropdowns:

1. **List View**: A flat, straightforward table. It shows:
   - *Name*: The file or sequence name.
   - *Version*: The extracted `v01` number.
   - *Frames*: The frame range (e.g., `1001-1150`).
   - *Owner*: Who created the file (fetches Windows/Linux user data).
   - *Date*: The exact date and time the file was last modified.
   - *Size*: Human-readable sizes (MB, GB) for the whole sequence combined.
   *(You can click any column header to sort alphabetically, by date, or by size!)*

2. **Tree View**: Similar to the sidebar, but includes both folders AND files in a massive nested hierarchy.
3. **Group View**: The ultimate pipeline view. It scans your folder, finds `render_v01.exr`, `render_v02.exr`, and `render_v03.exr`, and groups them under a single expandable header. The highest version is always shown at the top.

### 3.4 The Smart Preview Panel
Located at the bottom of the UI, this panel brings your assets to life before you even import them.
- **Static Thumbnail**: When you click on an asset, Kadatha talks to FFmpeg in the background to extract a single frame and display it here.
- **Hover Filmstrip**: If you hover your mouse cursor over the preview image and move it left-to-right, Kadatha will actually "scrub" through the video or sequence. It does this by extracting a tiled filmstrip image in the background and panning through it based on your mouse position.
- **Toggle Visibility**: Don't need previews? Click the preview toggle to hide the panel and save screen space.

---

## 4. Advanced Configuration (The Settings Dialog)

Click the **Gear Icon** in the top right to open the Configuration Dialog. This is where Kadatha becomes a powerhouse. Every option here is saved permanently to your `~/.nuke/Kadatha_config.json` file.

### 4.1 Filtering Options
These settings define what Kadatha actually "sees" when it scans a folder.
- **Extensions**: 
  - *What it is*: A comma-separated list of file formats.
  - *Example*: `.mov, .exr, .png, .mp4, .abc`
  - *Why you need it*: If you only care about images and geo, you don't want your browser cluttered with `.txt` or `.xml` files. If an extension isn't in this list, Kadatha pretends it doesn't exist.
- **Single Files**: 
  - *What it is*: Extensions that should *never* be treated as frame sequences.
  - *Example*: `.mov, .mp4, .wav`
  - *Why you need it*: Imagine you have `reference_01.mov` and `reference_02.mov`. Without this setting, Kadatha would try to bundle them into a sequence called `reference_##.mov`. This tells Kadatha to leave movies alone.
- **Ignore List**: 
  - *What it is*: Directory and file names to aggressively skip.
  - *Example*: `.git, __pycache__, .quarantine, thumbs.db`
  - *Why you need it*: Scanning hidden system folders or software caches takes a massive amount of time and pollutes your search results.

### 4.2 Performance Defaults
- **Depth**: 
  - *What it is*: How deep into sub-folders the scanner should crawl.
  - *How it works*: `0` means it only looks in the exact folder you are in. `2` means it will look in the current folder, the folders inside that, and the folders inside those.
  - *Warning*: Setting this to a high number (like 10) on a massive root network drive will cause the scan to take a very long time!
- **Threads**: 
  - *What it is*: The number of parallel CPU threads dedicated to scanning.
  - *How it works*: Higher numbers (e.g., `8`) scan faster but use more CPU power. `4` is a safe default.
- **History & Favorites Limits**: Limits how many paths the "Back" button remembers, and how many items you can pin to the favorites bar.

### 4.3 Version Regex (Advanced)
- *What it is*: "Regular Expressions" (Regex) is a coding language used to find patterns in text. 
- *How Kadatha uses it*: Kadatha uses this regex to hunt for version numbers in your filenames. 
- *Example Default*: `[._]v(\d+)|v(\d+)`
  - This looks for a dot or underscore, followed by a 'v', followed by numbers (e.g., `_v001` or `.v12`).
  - If your studio uses a weird versioning convention like `_VER01_`, you can change this regex to `_VER(\d+)_` so Kadatha knows how to group your specific files!

### 4.4 FFmpeg Directory
- *What it is*: The absolute path to where `ffmpeg.exe` and `ffprobe.exe` live on your computer.
- *How to set it*: You can rely on your system `PATH` variables, but the safest way is to click **Browse...** and point it directly to the folder where you downloaded FFmpeg (e.g., `C:/ffmpeg/bin`).
- *Status Indicator*: 
  - <font color='#00ff88'>✔</font> (Green Check): Kadatha found FFmpeg and previews will work perfectly.
  - <font color='#ff4444'>✘</font> (Red Cross): Kadatha cannot find FFmpeg. Previews are disabled.

### 4.5 Preview Frames & Caching
- **Single Frame**: Which frame number should be extracted for the static thumbnail. (e.g., `2` means extract the 2nd frame of the sequence/video). We usually skip frame 1 because it's often a slate or black frame!
- **Interval**: Determines the gap between frames for the hover-playback filmstrip. (e.g., `10` means it will extract every 10th frame. A lower number like `5` means smoother playback but takes longer to generate in the background).
- **Clear Cache**: Kadatha saves generated preview thumbnails to your computer's Temp folder so they load instantly next time you browse that folder. Over months of use, this cache can grow to gigabytes. Click this button to wipe the cache clean and reclaim hard drive space.

### 4.6 File Mutations (Danger Zone)
- **Enable Delete and Rename in Context Menu**: 
  - By default, Kadatha is strictly "read-only" to prevent catastrophic pipeline accidents (like accidentally deleting a 500GB render).
  - If you are a supervisor or trust yourself, check this box. It unlocks the ability to Right-Click items and actually Rename or Delete them from your hard drive permanently.

### 4.7 Factory Reset
- Click this if you've messed up your settings, broken your regex, or cluttered your history. It will wipe all custom configurations and return Kadatha to its fresh, out-of-the-box state.

---

## 5. Core Workflows & Daily Usage

### 5.1 Smart Searching & Boolean Logic
The search bar isn't just a basic text matcher. It supports Boolean logic to help you find needles in haystacks.
- **Basic Search**: Type `comp` to show only files containing "comp".
- **AND logic (+)**: Type `comp + v02` to show files that contain BOTH "comp" and "v02".
- **NOT logic (-)**: Type `comp - v01` to show files containing "comp" EXCEPT those containing "v01". (Great for hiding older versions!).
- *Under the hood*: Kadatha's search also automatically pads numbers. If you search for "1", it knows you probably also want to see `0001`.

### 5.2 Importing Assets into Nuke
Kadatha integrates seamlessly with your active Nuke script:
- **Double Click**: Double-clicking any file or sequence in the list will instantly spawn a Nuke `Read` node in your Node Graph, pre-filled with the correct frame range.
- **Drag and Drop**: Prefer a tactile approach? Click and drag a file from Kadatha directly into the Node Graph workspace.

### 5.3 Highlight Used Assets (The Orange Text feature)
This is a lifesaver in heavy comps. Kadatha constantly cross-references the files it sees in your folder against the `Read` nodes currently existing in your open Nuke script.
- If Kadatha sees that `render_v04.exr` is currently being used in your script, it will highlight that file's text in **Orange**. 
- Furthermore, you can toggle the **"Sort Used Assets First"** setting to force all the assets you are currently using to float to the very top of the list, separating them from the unused clutter.

### 5.4 Sequence Bundling Toggle
Sometimes you *want* to see the raw individual files instead of the collapsed sequence (e.g., to check if frame 1045 is missing). 
- You can toggle "Sequence Mode" off in the UI. When disabled, Kadatha stops bundling and shows you every single `.exr` frame as a separate row in the list.

---

## 6. Context Menus (Right-Click Actions)

Right-clicking an item in the main view opens a context menu with powerful pipeline tools:

- **Add to Favorites / Remove from Favorites**: Instantly pins the selected folder path to your top navigation bar for one-click access later.
- **Open in Explorer**: Bypasses Kadatha and opens standard Windows Explorer (or Mac Finder) directly at the selected file's location.
- **Copy Path**: Copies the absolute string file path to your clipboard (useful for pasting into emails, terminal, or python scripts).
- **Rename (Requires File Mutations enabled in Settings)**: 
  - For *single files*, it simply renames the file on disk.
  - For *sequences*, Kadatha unleashes its power. It brings up an advanced dialog where you can change the prefix of the sequence, adjust the padding (e.g., changing `####` to `%04d`), and even **offset the start frame number** (e.g., shifting a sequence that starts at 0 to start at 1001). It will iteratively rename all 500 frames on your hard drive flawlessly. You can also choose to rename the parent folder containing the sequence simultaneously.
- **Delete (Requires File Mutations enabled)**: Sends the file or the *entire sequence* to the trash.

---

## 7. Troubleshooting & FAQ

**Q: The preview window is completely blank, or it says "Failed to generate".**
**A:** This is 100% an FFmpeg issue. 
1. Open Kadatha Settings (Gear Icon).
2. Check the FFmpeg Directory section. If there is a red ✘, Kadatha can't find it.
3. Download FFmpeg from the internet, extract it, click "Browse..." in Kadatha, and point it to the `bin` folder containing `ffmpeg.exe`. The red ✘ should turn into a green ✔ immediately.

**Q: Kadatha is scanning incredibly slowly, freezing for seconds at a time.**
**A:** You are likely scanning a massive network drive with a very deep sub-folder structure.
1. Open Settings and lower your **Depth** to `1` or `0`.
2. Add problem folders (like `caches`, `.sys`, `.quarantine`) to your **Ignore List**.

**Q: My image sequences aren't grouping into a single `####` item.**
**A:** Two things to check:
1. Ensure the "Bundle Sequences" toggle in the main UI is turned ON.
2. Check the "Extensions" list in Settings. If your sequence is made of `.tiff` files, but `.tiff` is missing from the list, Kadatha won't group them. 
3. Ensure the extension is NOT listed in the "Single Files" setting.

**Q: My versions (v01, v02) aren't grouping in the "Group View".**
**A:** Your studio likely uses a custom versioning naming convention that Kadatha's default Regex doesn't understand. Open Settings and adjust the **Version Regex**. (For example, if your files are named `render_v1_final`, the default regex might get confused. Ask a pipeline TD for a regex that matches your studio's standard).

**Q: Where are my settings saved? Can I share them?**
**A:** Yes! Core configuration (like extensions and regex) is saved in `~/.nuke/Kadatha_config.json`. You can literally copy this file and give it to another artist to perfectly sync your pipeline settings. User preferences (like favorites and history) are saved safely away in `~/.nuke/Kadatha_Settings.ini`.

---
*Developed by Prasannakumar T Bhat | Original FileScanner concepts by Sam Richards (xSTUDIO) | Apache License 2.0*