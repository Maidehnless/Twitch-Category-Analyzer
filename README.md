# Twitch Category Analyzer

A Windows desktop app for comparing up to 20 live Twitch categories before you stream. See how viewers are spread across channels, how many streams have just started and how smaller communities compare.

## Getting started

1. Install [Python 3.10 or newer](https://www.python.org/downloads/windows/) with Tcl/Tk. No extra packages are required.
2. [Download the ZIP](https://github.com/Maidehnless/Twitch-Category-Analyzer/archive/refs/heads/main.zip), extract it and double-click **Start.bat**.
3. Register a **Confidential** app in the [Twitch Developer Console](https://dev.twitch.tv/console/apps). Use `http://localhost:3000` for the OAuth redirect URL. Open **Manage** and select **New Secret**.
4. Open **Settings**, enter your Client ID and Client Secret, then choose **Test & apply**. Green means the Twitch connection passed its last check.
5. Select games with **Browse** and click **Scan Twitch**.

## Reading the results

- **General** shows all channels matching your filters. **Smaller Communities** shows the lowest-viewed 30% of those channels.
- **Gini** measures audience inequality. Lower values mean viewers are spread more evenly.
- **Saturation** estimates competition from a single scan. A lower score doesn't guarantee new viewers.
- **Activity Influx** groups streams by time live across all languages. **Affiliate Status** covers the entire scanned category, including excluded channels.

Click **?** or press **F1** for formulas and filter details. Use **Export CSV** to save the current results.

## Settings and updates

**Encrypt and save credentials** uses Windows account encryption. Credentials and preferences stay outside the app folder in `%LOCALAPPDATA%\TwitchCompare` for compatibility with previous versions. Keep your Client Secret private.

At startup the app checks this repository's `main` branch for a newer version. It verifies file hashes, backs up the previous code and applies updates for the next launch. Click the version in **Settings** to open GitHub.

### Publishing an update

Change `VERSION` in `updater.py` to a higher three-part version, run `python updater.py` and commit the generated `update.json` alongside the updated Python files. The updater skips locally modified runtime files.
