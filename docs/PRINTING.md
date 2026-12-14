# Printing on different printers

## Upgrade an existing station

Exit the booth. Back up the application and %LOCALAPPDATA%\FundyFunFactory with the app closed. Extract the full release, then copy its contents into the folder containing launch.cmd. Merge the booth folder and replace matching application files. Keep .venv, photos and local data. Run launch.cmd. There are no new dependencies. For a fresh folder run setup.cmd first.

On first launch the app adds the paper and layout columns to the local queue. Previous orders keep their printer and 4 × 6 setting. Existing events use Auto and Fit to page until you save other settings. Queued jobs can resume. Submitted, blocked and uncertain jobs are never automatically reprinted. After saving new settings use the updated application for this station.

## Set up a printer

1. Install and test the queue in Windows. Load the correct stock and set the driver to one copy, 100% scale, one page per sheet and single-sided output. Check tray and media settings in Windows. Auto reads the Windows default at dispatch time. It cannot sense paper loaded in the tray.
2. In Operator → Event & devices select the event. Open **Printing** and choose the printer. Set paper size, print layout and maximum photo copies. A different event can have a different combination. Wait for Windows printer discovery and reopen Operator if a recently installed queue is missing.
3. Select **Preview sample**. The preview reports page size in inches, sheet count and the number on the first sheet. This makes no order. For a real photo, choose it in **Active event • Photos & jobs** and press **Preview selected print**. This uses the settings currently displayed in Printing. Changing settings clears the preview. The sample lighthouse only demonstrates page placement.
4. Choose **Save & activate**. Guest orders and operator reprints use the saved settings. In the gallery, **Reprint selected photo** uses the current saved destination even if the original order went elsewhere. Review the printer and quantity in the confirmation before continuing. Check Windows and the physical output before retrying any old order.
5. To switch devices or sizes, change Printing and save again. Every queued order stores its own printer, layout and requested paper option. Auto follows that printer's default at print time. Select an explicit size for a fixed media request.

| Goal | Printer | Paper | Layout |
| --- | --- | --- | --- |
| One 4 × 6 photo centred on a larger sheet | Brother MFC-J5830DW | Letter or Auto with Letter default | Actual size (4 × 6) |
| Two identical cutouts | Brother MFC-J5830DW | Letter | Two 4 × 6 on Letter, order 2 copies |
| Large image on Letter | Brother MFC-J5830DW | Letter | Fit to page |
| Postcard media | Canon SELPHY CP1500 | 4 × 6 or Auto with postcard default | Fit to page |
| Check page placement without printing | Save PDF locally | Select the desired size | Any compatible layout |

## Paper and copies

Auto supports the page size and margins reported by the installed driver. Explicit options include 4 × 6 (including postcard), 5 × 7, 8 × 10, Letter, A4 and Legal. If the chosen size differs from the default, the Windows adapter looks up supported forms, requests a private per-job DEVMODE and checks the resulting physical dimensions. It leaves the Windows defaults unchanged. If the driver cannot honour that request, select the stock in Windows Printing preferences and retry Preview sample with Auto.

The processed image remains 1200 × 1800 or 1800 × 1200 pixels. Fit preserves its aspect ratio and uses the available printable area. It can leave white borders on different aspect ratios. Enlarging the image reduces the effective resolution. Actual size preserves a physical 4 × 6 and requires enough printable space, including printer margins. Preview is an estimate. Driver overscan, scaling, tray settings and physical tolerances affect the final print.

The two-photo layout uses two 6 × 4 slots on Letter. It prints the same image twice when two copies are ordered. Three copies produce two sheets, with one empty slot on the last sheet. Copies always count photos. **Preview copies only** changes the preview, not the guest's order. Set Max copies per order to at least two to allow pairs.

## Proofs and job outcomes

- **Save PDF locally** writes one multipage proof-<job>.pdf beside the processed photo. No printer or Adobe software is needed. Open the file in Acrobat and print at Actual size if measuring the cutouts. **Simulation** writes a JPEG per sheet. Both use a marginless virtual page and Auto means 4 × 6 unless using the Letter pair layout.
- Installed Adobe PDF and Microsoft Print to PDF queues receive an output path beside the photo (driver-<job>.pdf). Some drivers ignore that path and may open a dialog, block or use their own output folder. Only use these under supervision. Prefer Save PDF locally at an unattended station.
- Refresh the gallery to see the most recent printer, settings and result for the selected photo. **blocked** means preparation failed before Windows submission. **uncertain** requires checking the spooler and output. **submitted** is a Windows job receipt, not confirmation of a physical print. **pdf** records local PDF creation. The guest completion screen confirms queueing only.
