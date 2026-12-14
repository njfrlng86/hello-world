# Guest Live View • Windows bench test

Live View is optional and defaults to Off for existing and new events. Your D500 can show Live View inside digiCamControl. These additional steps test the feed in Fundy. Use a non-private subject.

## Upgrade and test

1. Exit the booth and back up your project folder. Extract the update into a separate directory. Copy the contents into the existing project, merging the booth directory and replacing the matching source files. Keep .venv, photos and station data. No new dependencies are needed. For a separate installation, run setup.cmd once in a new folder. Both installations use the same Windows profile data. Run one at a time.
2. For a simulation, use Operator → Event & devices → + Create event with simulated camera and printer. Choose Guest Live View → Mirrored and Save & activate. Tap to begin shows the sample lighthouse. Take a photo starts the countdown. Check that the finished image has the lighthouse on the opposite side. Reactivate your original event before testing the Nikon.
3. For the Nikon, first confirm a new regular capture arrives in the correct JPEG folder. This is the exact directory where digiCamControl saves the JPEG, separate from booth Storage. Use local folders outside OneDrive for private work.

## Nikon connection and privacy

- Disconnect Wi-Fi, Ethernet and other networks for the first test. Leave the laptop offline while using this feature unless you have verified that inbound access to digiCamControl is blocked on every network profile. Its server can listen on all interfaces and expose photos. Never publish or forward this port. Keep Public webserver and Allow web commands OFF. Deny inbound network access if Windows prompts. Fundy itself requests frames exclusively from 127.0.0.1 and does not enable or disable that server.
- In digiCamControl settings expand Webserver and Pipe server. Keep the pipe server enabled, enable Use webserver, note its port (default 5513), and restart digiCamControl. Select the D500. Close the manual Live View window before using Fundy. Disable any automatic previous-photo review, mirroring, exposure aids and grid display in the digiCamControl feed. Use a single screen while testing.
- In Fundy select Nikon D500, Guest Live View → Mirrored or Normal, and the matching Live View port. Save & activate. Leave the printer simulated. Tap to begin, move a hand to verify motion, then Take a photo. Check timing, orientation, overlay, foreground window, review, retake, Cancel and inactivity. The preview fits the selected 4×6 crop. Live View and final sensor framing can differ. Test a stationary camera both horizontally and vertically.
- If the view stays blank, close Fundy and start Live View manually. Open http://127.0.0.1:5513/liveview.jpg on the same laptop, substituting the configured port. Refresh to check for changing frames. This is a still-image endpoint. Close the tab and the manual Live View window before retrying Fundy. Review booth.log if the feed fails.
- The app waits for a changed JPEG and clears stale frames. It retries briefly and offers capture without preview if the feed fails. If stopping Live View fails, check the camera and downloads before reactivating. Verify that the D500 actually leaves Live View after cancellation, timeout, exit and capture. Close it manually after a crash. If the window steals focus, camera overheats or release is unreliable, set Guest Live View to Off. Disable the web server and restart digiCamControl before reconnecting to a network.

## Source and limits

Verified against digiCamControl revision c420d401483799c16c60bda8ced1269a28a76e90. See [JPEG handler](https://github.com/dukus/digiCamControl/blob/c420d401483799c16c60bda8ced1269a28a76e90/CameraControl.Core/Classes/WebServerModule.cs#L160), [listener](https://github.com/dukus/digiCamControl/blob/c420d401483799c16c60bda8ced1269a28a76e90/CameraControl.Core/Classes/WebServer.cs#L73), [do command](https://github.com/dukus/digiCamControl/blob/c420d401483799c16c60bda8ced1269a28a76e90/CameraControl.Core/Scripting/CommandLineProcessor.cs#L396) and [window actions](https://github.com/dukus/digiCamControl/blob/c420d401483799c16c60bda8ced1269a28a76e90/CameraControl/windows/LiveViewManager.cs#L101). Fundy uses CameraControlRemoteCmd.exe with do LiveViewWnd_Show and do LiveViewWnd_Hide. Preview JPEGs remain in process memory in Fundy. Full-resolution capture still uses the separate JPEG download folder. This integration is experimental on Windows and has not been physically tested on the D500.

## Separate digiCamControl window

Fundy requests that digiCamControl minimize its own main window and Live View window during preview startup. The Live View window still exists and may appear briefly or remain on the taskbar. Leave digiCamControl running. Closing its Live View window manually stops the stream. If it stays in front, minimize it and return to Fundy with Alt+Tab. Check whether the booth shows a moving image. If the image is missing, follow the feed test above. Use Guest Live View → Off if foreground behaviour is unreliable.

The [Live View window handler](https://github.com/dukus/digiCamControl/blob/c420d401483799c16c60bda8ced1269a28a76e90/CameraControl/windows/LiveViewWnd.xaml.cs#L189) implements Show, Hide and All_Minimize. The [digiCamControl OBS integration](https://github.com/dukus/digiCamControl/blob/c420d401483799c16c60bda8ced1269a28a76e90/DccObsPlugin/DccObsImageSource.cs#L24) also minimizes the app after starting Live View.

## Missing preview diagnostic

With Fundy closed, disconnect from external networks and open Live View manually in digiCamControl. Verify the camera image moves there. Run check-live.cmd from the same directory as launch.cmd and move your hand while both checks run. The tool reads the active event and samples each loopback endpoint in memory. It does not change camera settings, trigger the shutter, save images or send them elsewhere.

- Both ports refused means neither local service accepted the connection. Check Use webserver in digiCamControl and restart it. Verify the base web server port matches the Fundy Live View port. Keep Public webserver and Allow web commands off.
- One distinct frame means there was no detected change. Check whether manual Live View is moving. Repeated JPEGs are discarded.
- OK means the checker received changing frames and rendered a Fundy image with the active settings. It does not verify automatic Live View startup or window focus. Close the manual Live View window and retest Fundy. If the booth still has no preview, collect the latest Live View log entry.
- A rendering error can come from unavailable overlay or logo files. Test with both fields blank.

Fundy checks the configured port for /liveview.jpg and tries /live on the next port after consecutive missing or stale frames. Leave Fundy set to the base port, usually 5513. Each endpoint must supply two distinct frames before a preview is displayed. Both depend on Use webserver. Upstream sources: [stream startup](https://github.com/dukus/digiCamControl/blob/c420d401483799c16c60bda8ced1269a28a76e90/CameraControl/ViewModel/LiveViewViewModel.cs#L2584) and [loopback MJPEG server](https://github.com/dukus/digiCamControl/blob/c420d401483799c16c60bda8ced1269a28a76e90/CameraControl/ViewModel/MJpegServer.cs).

The updated check-live.cmd writes %TEMP%\Fundy-Live-Results.txt and requests that Notepad open it. Each run replaces this report. The standalone diagnostic ZIP can be extracted into its own folder. Run check-live.cmd there using the installed Python 3.12 launcher. Standalone mode checks for changing JPEG bytes only. It does not test the app display. The report can include local paths in startup errors. Review before sharing.
