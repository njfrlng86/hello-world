# Windows bench validation

All physical checks below are **pending**. Use non-private test photos and record Windows build, driver, digiCamControl release, firmware, connection type and observed results before approving a station.

## Integration evidence

The inspected [digiCamControl source revision](https://github.com/dukus/digiCamControl/tree/c420d401483799c16c60bda8ced1269a28a76e90) registers D500 in [CameraDeviceManager](https://github.com/dukus/digiCamControl/blob/c420d401483799c16c60bda8ced1269a28a76e90/CameraControl.Devices/CameraDeviceManager.cs#L164) and implements [NikonD500](https://github.com/dukus/digiCamControl/blob/c420d401483799c16c60bda8ced1269a28a76e90/CameraControl.Devices/Nikon/NikonD500.cs). This establishes model support in source. Verify the installed release separately.

[CommandProcessor](https://github.com/dukus/digiCamControl/blob/c420d401483799c16c60bda8ced1269a28a76e90/CameraControlRemoteCmd/CommandProcessor.cs) sends a single /c argument to the GUI via a local named pipe. [PipeServerT](https://github.com/dukus/digiCamControl/blob/c420d401483799c16c60bda8ced1269a28a76e90/CameraControl.Core/Classes/PipeServerT.cs) wraps JSON results and can return errors even on exit code zero. [CommandLineProcessor](https://github.com/dukus/digiCamControl/blob/c420d401483799c16c60bda8ced1269a28a76e90/CameraControl.Core/Scripting/CommandLineProcessor.cs) defines list cameras, get camera and capture. Passing a filename can alter the GUI session template. The adapter leaves that template alone and scans a dedicated directory. This avoids a network listener and supports independent shutter transfers where the camera permits them. It cannot identify the owner of a simultaneous or late download.

Microsoft documents [StartDocW](https://learn.microsoft.com/windows/win32/api/wingdi/nf-wingdi-startdocw), [StartPage](https://learn.microsoft.com/windows/win32/api/wingdi/nf-wingdi-startpage) and [EndDoc](https://learn.microsoft.com/windows/win32/api/wingdi/nf-wingdi-enddoc). The adapter uses an installed Windows queue and GDI, with no application print dialog. Windows job IDs identify submissions. Driver prompts and finishing status depend on the installed queue. The [Canon CP1500 support page](https://www.usa.canon.com/support/p/selphy-cp1500) was inaccessible from the development environment. No specific Windows driver version, direct USB protocol or driverless path is assumed.

## Nikon D500

- [ ] Install digiCamControl from its official distribution. Check for CameraControlRemoteCmd.exe. Close other tethering applications. Connect only the D500 by USB, use external power where possible and confirm the GUI identifies it.
- [ ] Select JPEG capture, single exposure, automatic download to PC and unique filenames with no overwrites. Set a fresh dedicated per-event folder, no subfolders, and disable automatic editing and uploads. Verify card retention separately if needed.
- [ ] With the GUI running, change to its installation directory in Command Prompt. Run the following commands individually. The final command takes a picture.

```bat
CameraControlRemoteCmd.exe /c "list cameras"
CameraControlRemoteCmd.exe /c "get camera"
CameraControlRemoteCmd.exe /c "capture"
```

- [ ] Expect a banner followed by `:;response:["SERIAL"];`, `:;response:"SERIAL";` and `:;response:null;` respectively. Verify one complete new JPEG arrives. Stop if the release has a different protocol. Never use the exit code alone.
- [ ] Select Nikon D500 in the dashboard, browse to the utility and folder, and enter the exact serial without quotes. Save and verify the online indicator. Test countdown, focus failure, retake and rapid repeated taps. Check the original against the source with PowerShell Get-FileHash.
- [ ] Disconnect and reconnect at idle and during transfer. Verify recovery, including any late or incomplete files. After a timeout, stop guest use until all pending downloads are identified and isolated. Never mix physical shutter use with remote capture.
- [ ] In Photographer mode wait for online status, press the physical shutter once and verify one matching preview and record. Repeat with portrait orientation. Physical shutter delivery depends on tether configuration. Test [optional guest Live View](LIVE_VIEW.md) separately after normal capture succeeds.

## Canon SELPHY CP1500

- [ ] Check Canon's current regional instructions for Windows 11, install the supported printer queue and run a Windows test print. Confirm the queue supports GDI raster printing, physical paper metrics and noninteractive output. If unavailable, keep printing in simulation.
- [ ] Load postcard paper and matching consumables. In Windows printing preferences select postcard 100×148 mm or equivalent 4×6, one copy, default scaling and the desired border setting. Disable prompts if supported. The app checks the approximate physical paper dimensions and fits within the printable area. Driver margins and overscan can change the final crop.
- [ ] Select the physical queue by its exact name. Test landscape and portrait, colours, edges, safe margins and two copies. Compare actual output to preview. Verify one Windows job with two pages and one recorded spooler ID.
- [ ] Test offline, paper-out, queue pause, cover open and disconnect during printing. Compare queued, uncertain and submitted records to actual output. Verify reprint is explicit, and no attempted job is automatically resent.
- [ ] Restart with queued and in-flight jobs using disposable test media. Verify history survives, previews stay private and no copies are duplicated. Test with internet disabled and repeat a sustained event-length run before deployment.

## Additional print formats and Windows queues

- [ ] On the Brother with Letter defaults, preview Auto and print one real 4 × 6 at Actual size. Measure the result. Preview Fit and verify no edge is clipped.
- [ ] Order three photos using Two 4 × 6 on Letter. Confirm one Windows order, two sheets, three correctly sized photos, no reverse-side printing and no extra photos.
- [ ] For each supported paper try an explicit size different from the Windows default. Confirm width, height and margins, verify the default is unchanged, and check that rejected sizes show blocked without a spooler entry.
- [ ] Switch between physical printers and proof mode. Confirm the original order retains its settings, the reprint confirmation shows the new destination and no prior jobs repeat.
- [ ] Check local PDF size and page count in Acrobat. Test installed Adobe PDF and Microsoft Print to PDF queues under supervision for prompts, output location and driver error handling before event use.
