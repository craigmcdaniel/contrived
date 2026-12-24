# Contrived

![Contrived’s animated drinking bird and overcaffeinated typing bird](assets/contrived-bird.gif)

The system made by AI and conniving men.

A supervised Windows screen-assistant prototype inspired by Skydive. It previews a selected display, asks a local Ollama vision model for one proposed click, and requires explicit approval before sending that click to Windows.

This prototype uses Windows APIs and does not use the licensed spacedesk System Integrator SDK. If Windows exposes a spacedesk display as a monitor, it may be selectable here. Capture compatibility depends on the display driver.

## Run

Requires Windows, the .NET 10 SDK, and a locally running Ollama instance with a vision model installed.

```powershell
dotnet run --project .\Contrived.csproj
```

1. Choose the display to capture. A separate display makes reviewing easier.
2. Select **Refresh local models** and enter or select a vision model.
3. Optionally enable **Live local preview**. This updates the local preview once per second.
4. Describe a single click and select **Ask local model**. This freezes a fresh frame and sends it to Ollama at `127.0.0.1:11434`.
5. Review the marked location and reason. Select **Review and execute click** only if the target is correct. Windows asks for confirmation again.
6. **Stop / clear** cancels a pending model request, stops the preview and clears the frame.

The app sends frames only when **Ask local model** is selected. It does not save captures to disk or send them to a cloud model. Ensure Ollama itself is configured for local inference. Screens may contain sensitive information, so select the display deliberately.

## Limits

This is a proof of concept. It supports one approved mouse click at a time, with no typing or autonomous loop. Input is global to the interactive Windows desktop and the screen can change after capture. Check the live target before approving. Windows may block input to higher-integrity apps or protected desktops. GDI capture may return blank images for some accelerated or protected windows.

The public spacedesk driver API requires a separate commercial license. A production integration would need the appropriate license and compatibility testing.
