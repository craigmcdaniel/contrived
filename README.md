# Contrived

![Contrived’s animated drinking bird and overcaffeinated typing bird](assets/contrived-bird.gif)

The system made by AI and conniving men.

A supervised Windows screen-assistant prototype with an optional OpenAI Computer Use adapter. The desktop panel also supports local Ollama vision suggestions and explicitly approved clicks.

Windows provides display capture and input. A spacedesk virtual display can be used when Windows exposes it as a monitor. The project does not call the proprietary spacedesk SDK. Capture compatibility depends on the display driver.

## OpenAI Computer Use integration

The optional Python adapter uses OpenAI's published `AsyncComputerToolset` with a Windows display driver. It is an independent integration with the [Computer Use SDK](https://developers.openai.com/api/docs/guides/tools-computer-use), following the supervised interaction approach described for [Skydive](https://openai.com/index/meet-skydive/). It does not connect to the ChatGPT Skydive desktop feature or a Skydive-specific API.

The adapter runs separately from the .NET panel. It captures one selected Windows display, limits tool actions to screenshots and optional approved left clicks, and writes local JSONL event metadata. MCP integration is still planned.

### Set up the adapter

On Windows with Python 3.11 or newer, from the repository folder

```powershell
py -3.11 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r .\integrations\openai_computer\requirements.txt
.\.venv\Scripts\python.exe .\integrations\openai_computer\driver.py --list-displays
```

Check the displayed coordinates and dimensions to identify the intended monitor. Set `OPENAI_API_KEY` in your environment before running a task. Keep the key out of the repository.

### Run a read-only task

```powershell
.\.venv\Scripts\python.exe .\integrations\openai_computer\driver.py --display 1 --send-screen-to-openai --task "Describe the selected display."
```

Replace `1` with the desired display index. Screenshots are sent to OpenAI for the task and API usage may incur charges. Select a display without private information. The `--send-screen-to-openai` flag is required for each run.

For a task that needs a left click, add `--allow-clicks`. Each click requires typing `CLICK` in the terminal. The adapter rejects other actions and stops if the display layout changes. Windows pointer input affects the interactive desktop globally.

Logs are written to `%LOCALAPPDATA%\Contrived\logs\openai-computer.jsonl`. They include event types, display indices and click coordinates when applicable. Screenshots, task text and API keys are excluded.

### Check the adapter

```powershell
py -3.11 -m unittest discover -s .\integrations\openai_computer -p "test_*.py"
```

These offline tests cover action restrictions and display-layout checks. A live Windows run requires the SDK, a key and explicit screenshot consent.

## Frigate snapshots and attribution

The optional [Frigate API](https://docs.frigate.video/integrations/api/event-snapshot-events-event-id-snapshot-jpg-get/) adapter retrieves event JPEGs and writes a JSON provenance sidecar beside each image. It records the source URL, event ID, camera, label, sub-label, zones, available attributes, scores, timestamps, snapshot options and SHA-256. Empty attributes remain empty.

Set `FRIGATE_URL` to your server's URL. If required, set `FRIGATE_TOKEN` to the existing Frigate session token in your environment. The adapter uses HTTPS by default and refuses to send tokens over HTTP or follow redirects.

```powershell
$env:FRIGATE_URL = "https://frigate.example"
python .\integrations\frigate\snapshot.py --latest 3 --bbox --timestamp
```

Use `--event EVENT_ID` for one event or `--camera CAMERA_NAME` to filter recent events. A trusted local HTTP endpoint can be used without a token by explicitly adding `--allow-http`.

Files are saved locally under `frigate-snapshots` by default. Camera images and metadata may be private. They are ignored by Git in that directory. This adapter does not send them to OpenAI or connect them to the computer-control loop.

```powershell
python -m unittest discover -s .\integrations\frigate -p "test_*.py"
```

## First-run walkthrough

You'll need Windows, the .NET 10 SDK, and Ollama running locally with a vision model installed.

### 1. Start Contrived

From the repository folder, run

```powershell
dotnet run --project .\Contrived.csproj
```

The window opens with a display selector, preview, model selector, and action controls.

### 2. Choose a display

Select the display you want to inspect and click **Capture selected display**. Display names and numbers depend on your Windows setup. For example, select your LG monitor if that's where you want to run the demo.

Enable **Live local preview** for a refreshed image every second. Previewing stays local.

### 3. Select a vision model

Click **Refresh local models** and select or enter an installed Ollama vision model. Contrived connects to `127.0.0.1:11434`.

### 4. Try a harmless task

Open a blank Notepad document on the selected display. In Contrived's task box, enter

> Click inside the blank Notepad document.

Select **Ask local model**. Contrived captures a fresh frame and asks the model to propose one click.

### 5. Review before clicking

Look for the orange crosshair and the model's explanation. If the target still looks right, select **Review and execute click**. A confirmation dialog appears before Windows moves the cursor and clicks.

Input affects the interactive desktop globally. Check the live target before approving, since the screen may have changed.

### 6. Stop

**Stop / clear** cancels a pending request, stops the preview, and clears the frame. Close Contrived to exit.

### Follow the code

| Function | Role |
|---|---|
| [`CaptureFrame()`](Program.cs#L125) | Captures the selected display. |
| [`RefreshModels()`](Program.cs#L162) | Lists local Ollama models. |
| [`AskModel()`](Program.cs#L181) | Requests a proposed click from the vision model. |
| [`ExecuteClick()`](Program.cs#L230) | Requests approval and sends the click to Windows. |

The .NET panel sends frames to Ollama only when **Ask local model** is selected. The optional OpenAI adapter sends screenshots to OpenAI only when explicitly enabled. It does not save captures to disk or send them to a cloud model. Ensure Ollama itself is configured for local inference. Screens may contain sensitive information, so select the display deliberately.

## Limits

This is a proof of concept. It supports one approved mouse click at a time, with no typing or autonomous loop. Input is global to the interactive Windows desktop and the screen can change after capture. Check the live target before approving. Windows may block input to higher-integrity apps or protected desktops. GDI capture may return blank images for some accelerated or protected windows.

The optional spacedesk display must be available to Windows. Consult the vendor for driver and licensing terms.
