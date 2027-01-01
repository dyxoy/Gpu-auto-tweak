# Gpu-auto-tweak

**English** · [Français](README.fr.md)

**Automatically find the best validated settings for your graphics card, on Windows.**

Gpu-auto-tweak is free, open source software (GPL-3.0) for **NVIDIA GeForce** (GTX 16, RTX 20 and newer) and **AMD Radeon** (RX 6000, RX 7000, RX 9000). One click starts the search: it tries settings on your card, tests them for a long time, keeps the best ones that stay stable, then shows you what you gain. You apply them with one click, and you can keep them after every PC restart.

It tunes the card through the manufacturer's official interface, which comes with the driver (NVML for NVIDIA, ADLX for AMD), and uses well-known test tools (FurMark, Blender Benchmark, memtest_vulkan, SuperTuxKart) that it installs by itself.

> **AMD: never tested on a real AMD card.** Support for Radeon cards (search, settings, fans) was written from AMD's official documentation and has only run on simulated cards. It may not work, or not as expected on yours: tell us in a [GitHub issue](../../issues/new/choose). On a PC with both an NVIDIA and an AMD card, the NVIDIA card is tuned. Intel cards are not supported.
>
> **Entirely “vibe-coded” project.** All the code, tests and documentation were written by an AI (Claude), from the author's requests. Keep this in mind, especially since the software changes your graphics card's settings.
>
> **Only tested on an RTX 5070 so far.** It is the only real card it has been tried on. For other NVIDIA cards, it has only run on simulated cards. Not every feature, nor every recent fix, has been checked again on that card either: what remains to be checked is listed in [SPEC.md](SPEC.md) and [TESTS_PC.md](TESTS_PC.md) (in French). A problem? Tell us in a [GitHub issue](../../issues/new/choose).

## Install and use

1. Go to the project's **Releases** page (right-hand column on GitHub) → download `Gpu-auto-tweak-setup-….exe` and run it. If Windows shows “Windows protected your PC”: **More info** → **Run anyway** (the program is not signed, see “Download and verification”).
2. The installer downloads the test tools (about 1 GB), then Gpu-auto-tweak opens by itself.
3. Save your work, close your other apps, choose one of the three modes and click **START**. The estimated duration is shown before anything begins (several hours: the best time is when you are not using the PC). Anything running on the processor's own graphics chip does not disturb the tests; in the **Options** tab, one box makes your browsers run on it while Gpu-auto-tweak is open (everything is put back when it closes), and another lets you count that chip too.
4. At the end, the card is back to its original settings. In **My results**, look at the measured gains, then click **APPLY**. To keep the settings after a restart, tick the box at the bottom of the window.

If the PC crashes or restarts during a search, that is expected: the settings that caused it are discarded, the card goes back to its original settings and the search resumes by itself when Windows opens.

## Languages

The software and its installer follow the language of your Windows. To use another one, open the **Options** tab and pick it in the list: the window changes right away, and your choice is kept. They speak 28 languages:

English, Français, Deutsch, Español, Italiano, Português (Brasil), Português (Portugal), Nederlands, Polski, Русский, Українська, Čeština, Magyar, Română, Ελληνικά, Svenska, Türkçe, العربية, اردو, हिन्दी, বাংলা, 简体中文, 繁體中文, 日本語, 한국어, ไทย, Tiếng Việt, Bahasa Indonesia.

If your Windows is in another language, everything is in English. Words that players say in English everywhere, such as “undervolting”, stay in English, except where a country's community really uses another word.

These translations were written by an AI and **have not been proofread by native speakers yet**. Found a mistake? Tell us in a [GitHub issue](../../issues/new/choose), or correct it yourself: see [docs/TRADUCTIONS.md](docs/TRADUCTIONS.md).

## Three modes

1. **Overclocking (“More performance”)**: more performance, more heat. Higher clocks, power limit at the maximum allowed by the manufacturer, voltage never above the original. If the card does not allow this limit to be raised, it is respected: the software looks for higher clocks at the same power draw. An “Options” menu lets you choose what is tuned: core, memory (both on by default) and undervolting. With undervolting: if the card is held back by its power limit, a lower voltage can let it go a little further; it is only kept if the card is faster, and light games may then run slower.
2. **Overclocking + undervolting (“A little more performance, without extra heat”)**: same heat, more performance. Lower voltage, and higher clocks as long as the power drawn under load stays at its original level (+3% at most).
3. **Undervolting (“A little less heat and noise”)**: same performance, less heat: the original clock is kept, and only the voltage goes down, to the lowest your own card can handle.

The result is called **“best validated settings”**, never “perfect settings”: no test can guarantee stability in every game.

**Pause**: the “Pause” button stops right away and saves your progress. Closing the window, shutting down or restarting Windows, or unplugging a laptop also pauses the search: nothing is lost. Even if the search stops without validated settings, the stable settings already found stay in “My results”, with the reason it stopped. In “My results”, you can then apply what has already been found (it has not passed the long test yet: a warning reminds you), then “Resume the search” to continue from where it stopped and go further. Resuming brings you back to the search screen, with “Pause” and “Stop”. During and after each search, the screen lists the stable settings found, with their exact figures (score, watts, degrees, number of tests).

**Long test**: once the limit is found, the software backs off a little, then runs all the tests in a loop with those settings, for 1 h to 1 h 20. At the slightest problem, it backs off further and starts again.

**Card cooled for the comparison**: once the setting is found, the card is measured at its original settings, then with the new one. Before each of these measurements, the fans run at full speed until the card is cool (2 minutes at most), then the card takes them back: both start from the same temperature. The "Cool the card before each test" box, at the top of the home page, does the same before every performance test of the search, which is then longer and louder. The long check is always done with a hot card.

**Quick search**: tick the box at the top of the screen for a shorter climb and a shorter final check (about 1 h 30 to 3 h 30 instead of 3 to 5 h). Near the limit, the tests stay as long as usual. The final settings are checked for less time, so a late crash in a game is a little more likely.

**Screen for the tests**: with several screens, choose in the **Options** tab where the test windows open. Preferably a screen connected to the card being tuned. You can change it during a search, on the search screen: the test window moves there right away.

**Run it overnight**: during the search, tick “Shut down the PC when finished”. At the end you have 60 seconds to cancel, then the PC shuts down. The result is shown the next time you open the software; you then only have to apply it. “Pause” and “Stop” never shut down the PC.

**Custom settings**: in “My results”, “Enter my values…” lets you apply values you already know, without a new search: one slider per setting (Core Clock, Memory Clock, Power Limit), as in well-known overclocking software, and an “Undervolting” part you can open. A warning is shown before anything is written: these settings are not tested by Gpu-auto-tweak. The safety rules stay the same (voltage never above the original, manufacturer's limits, values read back), and the settings can be restored at every startup.

**Keep the settings after a restart**: the card's settings are cleared when the PC restarts. Tick “Keep my settings after a PC restart” at the bottom of the window: the applied settings are then restored by themselves each time Windows starts (except after a crash or a driver update). Nothing is kept without this click. Untick it to stop. After a driver update, the settings are removed for safety and a notification at the bottom right of the screen says so (one click opens Gpu-auto-tweak to restore them). To keep them anyway, also tick “Even after a driver update”.

**Fans** (new, “Fans” tab, desktop cards): choose “Quiet”, “Balanced” or “Cool”, or draw your own curve with the mouse. The three presets are found by tests on your card (about 1 h 30), at 80% of its power limit, as in a heavy game: the quietest speeds with no measurable performance loss (less than 1%). With every curve, the fans are off below 60 °C if the card can do it, and at 100% from 90 °C. The curve is followed even when the window is closed. If anything goes wrong, the card takes its fans back. On an AMD card, the AMD driver follows the curve itself: nothing runs in the background, and the driver decides when a cold card stops its fans. Not tried on a real card yet.

**Hot spot and thermal paste** (new): Gpu-auto-tweak also reads the hottest point of the chip. If it is more than 30 °C above the card temperature under heavy load, a note suggests having the thermal paste replaced if the card is no longer under warranty. AMD cards give this temperature directly, and RTX 20, 30 and 40 cards through their driver. On RTX 50 cards, NVIDIA no longer gives it: Gpu-auto-tweak installs [PawnIO](https://pawnio.eu), a small free driver also used by other monitoring programs, at the start of a search, and removes it by itself at the end or when you pause. So it is not there while you play, when a game anti-cheat could refuse it. If you already had PawnIO, it is left in place. NVIDIA does not document this reading, so it never stops a test. Not tried on a real card yet.

## Safety

- Never any voltage above the original, unlocking or BIOS flashing.
- Original power limit, except in mode 1 (“More performance”): at most the maximum allowed by the card's manufacturer.
- Stops and goes back to the original settings if there is too much heat, if the sensors go silent, if something crashes, or if you press “Stop”.
- A separate watchdog process restores the original settings if the software freezes.
- After a PC crash, the test in progress is marked unstable and the PC restarts with the original settings.
- Only one search at a time: a second window refuses to touch the card.
- What comes from the Internet is checked: encrypted connections only, tools and updates verified by their fingerprint. From the community results, the software only keeps numbers, within safe limits.

Overclocking and undervolting remain at your own risk: unstable settings can crash a game or the driver. Save your work before a search.

## Privacy and updates

**Update**: when a new regular version exists, a button appears at the top right. One click: Gpu-auto-tweak downloads the new version, checks it and installs it while the window stays open, then the new version takes its place. No installer to run, nothing to accept again. Results, settings and ticked boxes are kept. Nothing is installed without your click.

**Betas**: betas are trial versions (the “demos”), with the latest new features but less testing. To get them, tick “I want the beta versions” in the “Options” tab: an “Update now” button appears next to it when a newer beta exists, and “Check for updates” otherwise. The button at the top right is for regular versions only.

**Uninstall**: if you uninstall then reinstall, the results remain and the software offers to restore your settings.

**Community results**: in “My results”, each mode shows the gain obtained by people who have the same card. To add yours: “Share my result” opens a GitHub page that is already filled in, which you submit with your GitHub account (free). Only the card, the mode, the measured gains, the settings found and the software version are shared; they are public, with your GitHub name. Without this click, nothing is shared.

Once two people have shared their settings for the same card and mode, a new search starts from one of the most cautious ones, so fewer tests are needed. Nothing is applied without testing: everything is checked on your card.

The software never sends any data by itself. It only connects to the Internet for three things: reading the community results on GitHub (when “My results” is shown and when a search starts), asking GitHub, once each time the window opens, whether a new version exists (never when Windows starts; again if you click “Search again” or install an update), and downloading the tools listed in [OUTILS_EXTERNES.md](OUTILS_EXTERNES.md), directly from their publishers and verified by their fingerprint. You can export an anonymized report.

## Download and verification

Versions are built by GitHub Actions and published in **Releases** with a `SHA256SUMS.txt` file. The program **is not signed**: Windows SmartScreen may show “Unknown publisher” (More info → Run anyway). Check the fingerprint first:

```powershell
Get-FileHash .\Gpu-auto-tweak-setup-X.Y.Z.exe
```

and compare it with the matching line of `SHA256SUMS.txt`.

## Help the project by testing your PC (5 minutes, read-only)

These tests **read** information about your graphics card, without changing any setting. They are used to check that the software understands your card model correctly. The results file is written in French; you do not have to understand it to send it.

**Easiest way**: once Gpu-auto-tweak is installed, Start menu → Gpu-auto-tweak → Advanced tests → **Test my PC (read-only)**. Notepad opens on the results file: press **Ctrl+A**, **Ctrl+C**, and paste the text into a [new GitHub issue](../../issues/new/choose).

**Another way, without the installer** (you install Python yourself):

**1. Install Python (only once)**
1. Go to **python.org** → **Downloads** → **Windows**, and download the **Python 3.12** installer (“Windows installer (64-bit)”). Take the one from the site: the Microsoft Store version does not have the `py` command that the script needs.
2. Run the installer. At the bottom of the first window, tick **“Add python.exe to PATH”**, then click **Install Now**.
3. At the end, click **Close**.

Without Python, tests 1 to 4 still work; only test 5 is skipped.

**2. Download the project**
1. At the top of this GitHub page, click the green **Code** button, then **Download ZIP**.
2. In your Downloads folder, right-click `Gpu-auto-tweak-main.zip` → **Extract All…**, type `C:\gpu-tuner` as the destination, then **Extract**.
3. If you had already downloaded it, download it again: the scripts change often.

**3. Run the tests**
1. Open the folder `C:\gpu-tuner\Gpu-auto-tweak-main`.
2. Double-click **`LANCER_TESTS.bat`**. If file extensions are hidden, the file is just called `LANCER_TESTS`, with a gear icon.
3. If Windows shows “Windows protected your PC”, click **More info**, then **Run anyway**. This is the normal warning for a file that comes from the Internet.
4. A black window opens and shows the tests (in French). Wait about one minute.

**4. Send the result**
1. At the end, Notepad opens on `C:\gpu-tuner-tests\resultats_partie1.txt`.
2. Press **Ctrl+A** (select all), then **Ctrl+C** (copy).
3. Paste the text into a [new GitHub issue](../../issues/new/choose). The file contains neither a serial number nor a computer name.
4. Press any key in the black window to close it.

**If something goes wrong**
- *“Le fichier outils_pc\partie1_lecture.ps1 est introuvable” (file not found)*: the ZIP was not extracted. Do step 2 again (right-click → Extract All), then run the file from the extracted folder.
- *“Python n'est pas installé” (Python is not installed)* even though you have just installed it: close the black window and run `LANCER_TESTS.bat` again. If the message comes back, reinstall Python from python.org.
- *A red error is displayed*: copy it too and send it. It is useful information.

The next tests (6 to 16) are described step by step in [TESTS_PC.md](TESTS_PC.md) (in French). The “Tests partie …” shortcuts were removed from the Start menu: these parts are run with the scripts of the `outils_pc` folder (see TESTS_PC.md) or with `LANCER_PARTIE2.bat` / `LANCER_PARTIE3.bat` (still to be tested on a PC).

## Try it without a card (developers)

Demonstration on a simulated card (Python 3.12 or newer):
```
pip install -e ".[dev]"
python -m gpu_tuner diagnostic --simulation nvidia
python -m gpu_tuner rechercher --simulation nvidia --mode oc-uv --duree rapide
python -m gpu_tuner.interface.gui
```

`python -m gpu_tuner --langue en …` forces a language (`en`, `de`, `pt-BR`…); the commands and the code are in French.

## Contribute

See [CONTRIBUTING.md](CONTRIBUTING.md) (in French). The most useful things: **report a card that was tested successfully** (“Validated card” form), which removes the “experimental” banner for its generation, and **correct a translation** in your language ([docs/TRADUCTIONS.md](docs/TRADUCTIONS.md), instructions in English).

## Licences

**Gpu-auto-tweak is free software, under the [GPL-3.0](LICENSE) licence.** In plain words:
- you can use it for free, study it, change it and share it;
- if you distribute a modified version, it must stay under GPL-3.0, with its source code;
- it comes **without any warranty**: you use it at your own risk.

The text of the licence prevails, not this summary. The exact source code of each version is on this page, under the tag of the same name.

**Included in the installer**

| Component | Used for | Licence |
|---|---|---|
| Python | Running the software | PSF |
| Qt / PySide6 | The window | LGPL-3.0 (unmodified, replaceable libraries) |
| nvidia-ml-py | Talking to the NVIDIA driver | BSD |
| amd-adlx | Talking to the AMD driver | MIT |
| PawnIO | Reading the hot spot of RTX 50 cards, only during a search | GPL-2.0 or later, with exceptions |
| PawnIO module “Nvidia” | The same | LGPL-2.1 or later |
| PyInstaller launcher | Starting the `.exe` files | GPL-2.0 or later, with an exception |
| Inno Setup | The installer and its translations | Inno Setup licence |
| Chakra Petch, Titillium Web | Fonts | SIL OFL 1.1 |
| memtest_vulkan | Testing video memory | zlib |

**Downloaded from the publisher during installation**

| Tool | Used for | Licence |
|---|---|---|
| FurMark 2 (Geeks3D) | Heating the card | Proprietary, free. **Professional use: read its licence first** |
| Blender Benchmark (Blender Foundation) | Measuring performance | GPL for Blender |
| SuperTuxKart (SuperTuxKart Team), optional | Testing with a game | GPL-3.0; images and sounds under GPL, CC-BY, CC-BY-SA or public domain |

These tools remain the property of their publishers. Gpu-auto-tweak does not modify them: it runs them as separate programs. Details (in French): [NOTICE](NOTICE), [licences of the components](donnees/licences), [licences of the tools](donnees/LICENCES_OUTILS.txt), [list of tools](OUTILS_EXTERNES.md). The same texts are copied into the folder of the installed program.

**Trademarks**: NVIDIA, GeForce and RTX are trademarks of NVIDIA Corporation; AMD and Radeon, of Advanced Micro Devices, Inc. Gpu-auto-tweak is an independent project, neither affiliated with nor endorsed by these companies.

## Publish a version (maintainer)

GitHub → **Actions** → **publication** → **Run workflow**, from the `main` branch:
- demo version: `vX.Y.Z-demoN` (for example `v0.1.0-demo14`), published as a pre-release;
- real version: `vX.Y.Z` (for example `v0.1.0`), and in the confirmation field, exactly `PUBLIER v0.1.0`. Without this phrase, the button refuses.

The number shown by `gpu-tuner --version` is the one of the tag. The text of the release page is in `.github/notes/`.
