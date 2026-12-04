# Smart Traffic Intersection & Corridor Controller
### Data Structures & Algorithms — Discrete-Event Simulation

## Overview
A C++ discrete-event simulation of an adaptive traffic intersection controller supporting:
- **FIFO Approach Lane Queues** (`std::deque`)
- **Emergency Priority Queue Preemption** (`std::priority_queue`)
- **Actuated Signal Phase Switching** (`GREEN -> YELLOW -> ALL_RED`)
- **Lane Incidents / Closures (`B`) & Manual Phase Holds (`H`)**
- **Interactive Console Mode, Silent Mode, and Native Graphical UI**

---

## How to Run on Windows
1. Double-click **`build.bat`** to compile `SmartTraffic.cpp` into `SmartTraffic.exe`.
2. Run **`SmartTraffic.exe`** (double-click) to launch the **Graphical Interface**.
3. Or open Command Prompt / PowerShell in this folder for Console Modes:
   - **Interactive Mode:** `SmartTraffic.exe --interactive`
   - **Silent Mode:** `SmartTraffic.exe --silent`

---

## How to Run on Linux
1. Install SDL2 dependencies (once):
   ```bash
   sudo apt update && sudo apt install -y libsdl2-dev libsdl2-ttf-dev
   ```
2. Compile and run:
   ```bash
   g++ -std=c++17 -O2 SmartTraffic.cpp -o smart_traffic -lSDL2 -lSDL2_ttf
   ./smart_traffic               # Launch Graphical UI
   ./smart_traffic --interactive # Step-by-step Interactive Console Mode
   ./smart_traffic --silent      # Instant execution to smart_traffic_output.txt
   ```