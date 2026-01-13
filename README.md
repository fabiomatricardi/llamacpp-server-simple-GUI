# llama-cpp-tk-gui

A lightweight Tkinter desktop GUI for starting, stopping, and monitoring a local `llama-server.exe` (llama.cpp HTTP server) on Windows. The app is designed to be packaged as a standalone `.exe` with PyInstaller.[1][2]

created with Perplexity Pro

entire chat session  [here - perplexity link](https://www.perplexity.ai/search/i-want-to-create-a-python-gui-5JwcAiprR.OPwShKavnK2Q#12)

## Requirements

- **OS**: Windows 10/11 (tested with Windows, using `CREATE_NEW_CONSOLE` for the server).[3]
- **Python**: 3.10+ (recommended).  
- **Dependencies (Python)**:
  - `tkinter` (standard library on Windows Python installs).  
  - `psutil` for process and RAM monitoring.  
- **llama.cpp**:
  - `llama-server.exe` built for Windows (placed in the same directory as the GUI executable or `main_tk.py`).[4]
  - download the latest Windows x64 binaries with Vulkan support [here](https://github.com/ggml-org/llama.cpp/releases/download/b7710/llama-b7710-bin-win-vulkan-x64.zip)
  - At least one GGUF model file (e.g. `*.gguf` quantized model).  

## Project specifications

- GUI framework: **Tkinter** with `ttk` for a simple, native‑style interface.  
- Process management:
  - Launches `llama-server.exe` via `subprocess.Popen` in a **new console window** (`CREATE_NEW_CONSOLE`).  
  - Tracks the server’s **PID** and exposes Start/Stop controls.  
  - Uses `psutil` to terminate (and if needed, kill) the server process on Stop or app exit.[5][6]
- Monitoring:
  - Polls the server process every second and displays **RAM usage** in MB.  
- Configuration:
  - Stores settings in `llama_gui_config.json` in the same folder as the GUI:
    - `model_gguf_path`: full path to the GGUF model file.  
    - `fast_attention`: boolean flag (default `true`, maps to `-fa on`).  
    - `ctx_size`: context length in tokens (always a multiple of 1024).  
    - `port`: HTTP listening port (default `8080`).  
  - On first run (or missing path), prompts the user to select a GGUF model and persists this choice.  

## Python program (main_tk.py)

The main script implements:

- A `LlamaTkApp` class that encapsulates:
  - Tkinter window and layout.  
  - Config load/save.  
  - Server start/stop logic.  
  - RAM monitoring and countdown timer to open the browser.  
- A `main()` entry point that initializes Tk, applies a basic theme, and starts the event loop.

Key behaviors:

- **App directory resolution**

  - When running as a script: uses the directory containing `main_tk.py`.  
  - When running as a PyInstaller `.exe`: uses the directory containing `main_tk.exe` (via `sys.executable`).[7][8]
  - This directory is used both for:
    - Finding `llama-server.exe`.  
    - Storing/loading `llama_gui_config.json`.

- **Configuration handling**

  - On startup:
    - Tries to read `llama_gui_config.json`.  
    - If missing or incomplete, fills in defaults and requests the GGUF model path via a file dialog.  
    - Ensures `ctx_size` is rounded to a multiple of `1024`, with bounds checking.  
    - Ensures `port` is a valid integer in `1–65535`.  
  - On any UI change (model path, fast attention, context length, port), updates the in‑memory config and writes it back to JSON.

- **GUI layout**

  - **Model configuration section**:
    - Read‑only entry showing the currently configured GGUF model path.  
    - “Browse…” button to pick a new `*.gguf` file.  
    - “Fast attention” checkbox mapped to `fast_attention`.  
    - Spinbox for context length in tokens:
      - Range: `1024` to `262144`.  
      - Step: `1024`.  
      - Any manually typed value is snapped to the nearest multiple of `1024` on blur or Enter.  
    - Spinbox for server port:
      - Range: `1` to `65535`.  
      - Default: `8080`.  
      - Manual edits are validated and persisted.  
  - **Server control section**:
    - “Start server” button (disabled while running).  
    - “Stop server” button (enabled only when running).  
  - **Status section**:
    - Label showing:
      - “Status: Stopped” when inactive.  
      - “Status: Running (PID XXXX, port YYYY)” once the server is started.  
    - Label showing current RAM usage, such as “RAM: 512.3 MB”.  
    - Label showing a countdown message:  
      - “Opening browser on port 8080 in 20 seconds…” down to 0.  

## Runtime behavior and functionalities

- **Start server**

  - Validates that:
    - The configured GGUF model exists.  
    - `llama-server.exe` exists in the app directory.  
  - Reads current settings from config:
    - `ctx_size` (context length, already multiple of 1024).  
    - `port` (listening port).  
    - `fast_attention` (enables `-fa on` when `true`).  
  - Constructs the command:

    ```text
    llama-server.exe \
      --model <GGUF_PATH> \
      --ctx-size <CTX_SIZE> \
      --port <PORT> \
      [-fa on if fast_attention is true]
    ```

  - Launches with `subprocess.Popen` and `CREATE_NEW_CONSOLE` on Windows so a dedicated console shows llama.cpp logs.  
  - Wraps the PID in a `psutil.Process` for monitoring.  
  - Updates UI:
    - Disables “Start”, enables “Stop”.  
    - Shows “Status: Running (PID …, port …)”.  

- **20‑second browser countdown**

  - Immediately after a successful start, begins a 20‑second countdown driven by `root.after(1000, ...)`.[9][10]
  - Each second:
    - Updates the countdown label with the remaining seconds and the currently used port.  
    - Checks if the server is still running; if it stops early, the countdown is cancelled.  
  - When the countdown reaches zero:
    - Clears the countdown label.  
    - Opens the default system browser to:

      ```text
      http://localhost:<port>
      ```

      using Python’s `webbrowser.open()`.[11][12]

- **RAM monitoring**

  - A periodic loop runs every 1000 ms via `root.after`:
    - If the server process is alive:
      - Reads `memory_info().rss` from `psutil.Process` and displays it in MB.  
    - If the process has exited:
      - Calls the same cleanup as a manual Stop (status reset, buttons state, RAM reset).  

- **Stop server**

  - If the process exists:
    - Attempts `terminate()` and waits up to 5 seconds.  
    - Falls back to `kill()` if the process does not exit in time.  
  - Calls a cleanup routine that:
    - Clears process references.  
    - Re‑enables “Start”, disables “Stop”.  
    - Sets “Status: Stopped” and resets RAM and countdown labels.  

- **App exit**

  - On window close:
    - If the server is running, prompts the user:
      - “Stop the llama.cpp server and exit?”  
    - If confirmed, stops the server as above, then exits the GUI cleanly.  

## Packaging notes (PyInstaller)

- The app is designed to be packaged into a single `.exe` using:

  ```bash
  pyinstaller --onefile --icon=logo.ico --name llama_gui_tk main_tk.py
  ```

- At runtime, place in the same directory:

  - `llama_gui_tk.exe` (built GUI).  
  - `llama-server.exe`.  
  - GGUF model file(s).  

The GUI will then:

- Locate `llama-server.exe` next to the executable.  
- Use `llama_gui_config.json` in that same folder to remember user preferences between runs.

[1](https://github.com/digitronik/tutorial-tkinter/blob/master/README.md)
[2](https://www.pythonguis.com/tutorials/packaging-tkinter-applications-windows-pyinstaller/)
[3](https://realpython.com/python-http-server/)
[4](https://github.com/ggml-org/llama.cpp)
[5](https://www.xanthium.in/build-cross-platform-tkinter-python-real-time-system-resource-monitor-ram-cpu-usage-metrics)
[6](https://www.linkedin.com/posts/chirag-choudhary-b4572528b_python-systemmonitoring-psutil-activity-7351823388857860096-5rqC)
[7](https://pyinstaller.org/en/stable/runtime-information.html)
[8](https://stackoverflow.com/questions/57130875/i-have-bundled-my-app-in-an-exe-but-it-cant-locate-the-other-working-files)
[9](https://pythonassets.com/posts/tk-after-function-tkinter/)
[10](https://www.geeksforgeeks.org/python/python-after-method-in-tkinter/)
[11](https://stackoverflow.com/questions/9780046/how-do-i-set-the-browser-to-open-localhost-for-webbrowser)
[12](https://koaning.io/posts/python-can-open-a-webbrowser-for-you/)
[13](https://github.com/hreikin/tkintermd)
[14](https://stackoverflow.com/questions/35733300/how-to-show-markdown-formatted-text-in-tkinter)
[15](https://git.uibk.ac.at/c102358/python-tutorials/-/blob/main/markdown/readme.md)
[16](https://www.reddit.com/r/Tkinter/comments/18mcaf6/readme_button/)
[17](https://stackoverflow.com/questions/36237477/python-docstrings-to-github-readme-md)
[18](https://thepythoncode.com/article/markdown-editor-with-tkinter-in-python)
[19](https://realpython.com/documenting-python-code/)
[20](https://github.com/pylabo/mdreader)
[21](https://github.com/rdbende/tkinter-docs)
[22](https://www.drupal.org/docs/develop/managing-a-drupalorg-theme-module-or-distribution-project/documenting-your-project/readmemd-template)
[23](https://github.com/topics/tkinter-project)
[24](https://www.youtube.com/watch?v=12trn2NKw5I)
[25](https://github.com/Alok-2002/python_tkinter_projects/blob/main/README.md)
[26](https://github.com/python-gui-application/Tkinter-GUI-Programming-by-Example/blob/master/README.md)
