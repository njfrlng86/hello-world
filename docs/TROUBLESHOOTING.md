# Operator troubleshooting

**Keep the originals.** Stop guest use if there is any doubt about whose picture appeared, the number of copies printed or whether a file was saved. Review Operator → Logs and Photos & jobs. The log on disk is `%LOCALAPPDATA%\FundyFunFactory\booth.log`.

| Symptom | Action |
| --- | --- |
| Setup fails | Confirm `py -3.12 --version` and 64-bit Python. Run setup.cmd in Command Prompt to inspect the error. Check access to PyPI or use the offline wheel instructions. |
| Booth already running | Return to the existing window. Check Task Manager for a previous process finishing a driver call. Avoid running the script and packaged application together. |
| Camera offline | Check USB cable, power, sleep settings and selected serial. Close competing camera tools. Confirm the digiCamControl GUI sees one camera and repeat the command checks in HARDWARE.md. The booth polls automatically. |
| No photo or wrong photo | Pause the station. Check focus, JPEG mode, unique filenames and the exact PC download folder. Wait for delayed transfers to settle. Inspect both source and station files privately. If the camera shows Check downloads, isolate any pending files, select a fresh dedicated folder in both apps and choose Save & activate to clear the hold. The hold is local to the running adapter, so always check downloads before restarting. Files present at initialization are deliberately skipped. |
| Processing failed | Confirm available disk space, write permission and access to both PNGs. Check the original in the attempt folder and the source in the inbox. Correct settings before capturing again. Interrupted originals without a processed JPEG require manual recovery. |
| Printer missing | Check Windows Settings → Bluetooth & devices → Printers & scanners. Test a Windows photo print. Wait for the booth's next discovery pass and reopen the dashboard. Avoid virtual file printers. |
| Job uncertain or output missing | Check the Windows spooler, printer display, media and finished prints. A submitted job may print later. Wait for it to finish or cancel it in Windows and verify cancellation before reprinting. Refresh booth history and explicitly reprint the selected photo only when safe. |
| Preview is cropped | Check orientation, crop positioning and overlay aspect ratio. If paper differs from the processed JPEG, review driver scaling, borders, paper size and overscan. |
| Password lost | No backdoor exists. Secure the workstation, preserve the complete data directory and request administrator-assisted recovery. Removing the database loses event history and queue state. |

After an abnormal shutdown, restart under the same Windows account. Review interrupted attempts and uncertain jobs. A session marked complete records the guest's choice, including completion without printing. It does not confirm physical output. Jobs still queued can resume automatically. Check the queue before reconnecting a printer.

## When the printer produces no photo

Do not reprint until Windows and the output tray have been checked. Run check-print.cmd under the booth's Windows account. The standalone copy can run from its own extracted folder using the Python 3.12 launcher. It reads the current printer and five most recent orders for the active event, then checks Windows queue status and default paper dimensions for the selected physical printer. It never submits, cancels or retries a job. The report opens in Notepad and is saved to %TEMP%\Fundy-Print-Results.txt. Review printer names and any errors before sharing.

Simulation writes local proof files. A change of printer applies to future orders. A queued order can still be sent when Fundy runs. A submitted order has a Windows ID and can still print later. For uncertain orders, inspect the recorded error, queue and finished photos. Ordinary FILE: and PORTPROMPT: ports are blocked. For unattended PDF output select Save PDF locally. For SELPHY postcard media select the correct physical printer queue and supported Postcard 100 × 148 mm or equivalent 4 × 6 driver default under Printing preferences. See the [multi-printer guide](PRINTING.md) for other sizes and blocked jobs.
