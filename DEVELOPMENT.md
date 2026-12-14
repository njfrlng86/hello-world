# Development record

## Prototype status

Implemented the offline self-service path, basic photographer folder intake, first-run operator authentication, full-screen controls, event profiles, camera status polling, countdown, retake, timeout, composition, local proofs, queueing, job history, statistics, logs and operator reprints. The Windows and digiCamControl implementations are provisional.

## Architecture

| Location | Responsibility |
| --- | --- |
| main.py | Station lock, rotating logs, startup, shutdown and print worker |
| booth/ui.py, admin.py | Guest state transitions, Qt timers, worker coordination and operator tools |
| booth/config.py | Event values and validation, salted password verification |
| booth/store.py | SQLite schema, event selection, attempt history, transactional print requests and recovery |
| booth/camera.py, sample.py | Camera protocol, serialized remote commands, file intake and generated test scene |
| booth/live.py | Optional self-service preview, loopback JPEG reads, stale-frame detection and serialized shutdown |
| booth/imaging.py | Capture lifecycle, unique directories, EXIF correction, cropping, overlay, logo and output |
| booth/printing.py | Printer protocol, proof adapter, Windows discovery, raster printing and queue worker |
| booth/integrations.py | Unwired destination contract for future approved photo uses |
| assets/, examples/, docs/, tests/ | Sample art, example event, field guides and regression tests |

Each capture attempt receives a unique session ID. Retakes keep earlier attempts. Configuration snapshots accompany sessions. SQLite uses WAL and separate connections for workers. A single camera executor serializes checks, downloads and processing. A separate executor handles printer discovery. The spool worker commits its claim before calling the driver. A partial unique index prevents concurrent orders for the same session and another limits guest orders to one. Only queued jobs resume automatically. In-flight submissions become uncertain at startup. Interrupted previews remain accessible to the operator without redisplaying them to guests.

The first release uses Pillow for the full image path. OpenCV, QR generation, external delivery and background services have no required role yet. Any future destination requires a real consent and access-control check scoped to the event, photo and purpose before constructing an authorization. Guest acceptance for printing must never authorize sharing or a public display.

## Verification

- Linux x64, Python 3.12.14, PySide6 Essentials 6.9.3 and Pillow 12.2.0. 35 pytest cases passed using offscreen Qt, temporary stations and simulated or mocked devices. The process test exercises the entry point, initial password setup, countdown, capture, print worker, proof creation, authenticated dashboard and exit.
- Verified Windows x64 Python 3.12 wheel availability by download. Windows setup, executable packaging, display scaling, touchscreen and driver execution remain untested.
- Confirmed D500 registration and command handling in upstream source. No attached D500, SELPHY or Windows host was available. Canon's vendor page was blocked. See [evidence and bench checklist](docs/HARDWARE.md).
- No physical print completion signal, production qualification or long-duration load test.

## Known limitations and next steps

1. Run the physical checklist first. Confirm command output for a pinned release and test capture-specific file correlation and the optional [guest Live View](docs/LIVE_VIEW.md). The current single-camera inbox depends on unique filenames, no competing transfers and timely delivery. A late JPEG could be mistaken for a new capture. A corrupt incoming file can stall photographer intake until isolated. No RAW processing or burst guarantee.
2. Verify real copy counts, paper metrics and margins. Test stalled drivers and consider process isolation if a driver blocks shutdown. The queue distinguishes blocked preparation from uncertain submission exceptions. There is no application-side cancellation, aggregate event quota or physical completion tracking.
3. Exercise storage loss and power interruption. Add disk-space alerts, guided reconciliation of orphan files, reprocessing of incomplete attempts, gallery pagination, schema migrations and supervised credential recovery. Current recovery retains files and records but does not resume abandoned guest interactions.
4. Harden the Windows kiosk, secure local files, qualify accessibility and small-screen layouts, add operator auto-lock and run a full offline event rehearsal. The dashboard should be closed before returning the station to guests.
5. Defer secondary displays, individual and team identity, QR retrieval, galleries, wireless transfer, uploads, messaging, AI and green-screen effects, templates, payments, sponsorships, analytics, remote administration, multiple stations and Lightroom until the core workflow is validated.

## Live View update

Guest preview supports normal and mirrored framing, overlays, countdown, cancellation, retakes, timeout and fallback. Existing profiles default to Off. Additional offscreen tests used a local HTTP JPEG source with simulated command responses, repeated frames and simulation fallback. They verified command ordering and unmirrored capture. The operator confirmed Live View in digiCamControl. Embedded preview, actual shutter timing, camera shutdown and window focus in Windows remain unverified.

### Live View window handling

The operator saw digiCamControl open a separate foreground window. Its Show handler activates the window, and Hide uninitializes Live View. Fundy now sends digiCamControl's All_Minimize before Show to set the owner state and again afterwards for saved layouts, then makes a single Qt focus request. The test feed checks the command sequence for initial preview, capture, retake and idle shutdown. Verify actual Windows foreground behaviour on the operator laptop, including saved window layouts and any secondary monitor.

### Missing preview follow-up

The operator still saw no preview after the window update. The root cause on Windows remains unconfirmed. Added a read-only check-live.cmd diagnostic, an adjacent-port MJPEG fallback with separate freshness checks, and a fresh timeout budget after startup finishes. Verified with simulated HTTP sources, including two distinct frozen endpoints. Physical testing remains pending.

### Diagnostic report

The previous console-only run produced no visible result on the operator laptop. The Windows launcher now starts a report in %TEMP% before running Python, records errors, opens the report in Notepad and pauses. An extracted standalone copy uses Python 3.12 and the standard library to detect changing JPEG bytes. It skips Qt rendering. Windows launcher behaviour still requires validation.

### Print troubleshooting

Added a standalone read-only report for the active event, recent job outcomes, pending order count, Windows queue and GDI paper dimensions. Tests cover a saved printer change, a recorded error and mocked postcard, A4 and missing paper metrics. Windows PowerShell, driver behaviour and physical output remain unverified. The operator's current print failure requires the current report to diagnose.

### Multi-printer release

The Brother diagnostic showed normal status, an empty Windows queue and Letter paper. The previous 4 × 6-only check stopped that submission. New events and migrated settings use Auto and Fit. The per-event Printing tab includes asynchronous sheet preview, paper selection, copy limits, exact 4 × 6 placement and Letter pairs. booth/layout.py shares inch-based geometry across proof rendering and Windows GDI. Explicit paper changes use DeviceCapabilities and a private DocumentPropertiesW buffer, followed by a second dimension check. No system printer preference is changed. Each order stores the printer, paper option and layout. Pre-submission failures show blocked with their reason. Existing queued orders retain the original 4 × 6 request.

Linux simulation and mocked GDI tests cover the new settings, job migration, driver mismatch and page geometry. A five-copy PDF was rendered and checked for three Letter pages and a single photo on the final sheet. Physical Brother and Canon output, Windows driver overrides and Adobe PDF prompts remain unverified. Test using docs/HARDWARE.md. Images still use the booth's 3:2 processed resolution and may have borders on other paper.
