# Contrived

![Contrived’s animated drinking bird and overcaffeinated typing bird](assets/contrived-bird.gif)

The system made by AI and conniving men.

A supervised Windows screen-assistant prototype inspired by Skydive. It previews a selected display, asks a local Ollama vision model for one proposed click, and requires explicit approval before sending that click to Windows.

This prototype uses Windows APIs and does not use the licensed spacedesk System Integrator SDK. If Windows exposes a spacedesk display as a monitor, it may be selectable here. Capture compatibility depends on the display driver.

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

The app sends frames only when **Ask local model** is selected. It does not save captures to disk or send them to a cloud model. Ensure Ollama itself is configured for local inference. Screens may contain sensitive information, so select the display deliberately.

## Limits

This is a proof of concept. It supports one approved mouse click at a time, with no typing or autonomous loop. Input is global to the interactive Windows desktop and the screen can change after capture. Check the live target before approving. Windows may block input to higher-integrity apps or protected desktops. GDI capture may return blank images for some accelerated or protected windows.

The public spacedesk driver API requires a separate commercial license. A production integration would need the appropriate license and compatibility testing.
