# NEXORA AI 1.1

A single-user, local-first personal assistant with six specialists, a collaborating agent team, a voice book reader and scheduled briefings. Python serves a responsive browser interface. SQLite stores your conversations, documents and reading positions. Ollama runs inference locally. No paid API key is required.

## Start on Windows

**Quick launch:** With 64-bit Python 3.11 or 3.12 and Ollama installed, double-click **Launch_NEXORA.bat**. It starts the local model service if needed, reuses installed local models (or downloads Qwen3 4B when none are available), prepares the project environment and English voice model, and opens the dashboard. First launch requires internet for missing downloads. Reuse the same launcher on subsequent runs. For individual setup steps, follow the instructions below.

1. Install Python 3.11 or 3.12 (64-bit, with Python Launcher) and [Ollama](https://ollama.com/download/windows).
2. Extract the project. Double-click **setup_windows.bat** once to install document, search and speech dependencies into a project virtual environment and fetch the offline English speech model. Internet is required during setup.
3. Start Ollama and run `ollama pull qwen3:4b` in a terminal. Smaller machines can use `ollama pull qwen3:0.6b`. The smaller model can struggle with planning and tool selection.
4. Double-click **start_windows.bat**. The dashboard opens at **http://127.0.0.1:8765**. Keep the terminal running. Click the refresh button beside the model selector after installing a model.

For an existing v1 installation, stop the old server and back up its entire **data** folder. Copy that folder into the newly extracted project before starting, or use `python server.py --data "PATH_TO_EXISTING_DATA"` from the configured environment. The new tables are created alongside the existing chats, approvals, tasks and memory.

## Open a book by voice

1. Choose **Library → Choose document → Index locally**. A descriptive filename makes the book easy to request, for example **Digital Electronics.pdf**.
2. Click **Talk**, allow microphone access, say **“Open Digital Electronics”**, then click **Stop recording**. Review the transcript on stop and press **Run agent**. Turn on **Send automatically** to submit as soon as the recording ends.
3. Say **“Read aloud”**, **“Next passage”**, **“Previous passage”** or **“Resume my book”**. The same commands work in the message box, including while Ollama is offline.
4. Ask **“Explain this passage with an example.”** With Ollama running, the assistant receives the open book, passage location, excerpt and recent conversation. The book has its own persistent chat.
5. Choose **Voice options** to preview installed local voices. **Read replies** controls spoken answers. The voice list and microphone permission depend on the device and browser. The default multilingual recognizer (faster-whisper small, CPU) detects speech locally and transcribes it in its original language. It uses noise suppression and a technical vocabulary prompt. You can retry a transcript using Hindi language mode when automatic detection mishears Hinglish. First use downloads the multilingual small model (around 500 MB); subsequent use reuses the cached weights. For an offline installation set **NEXORA_WHISPER_MODEL** to an extracted faster-whisper model directory. **English (Vosk)** remains available under Voice options. The assistant follows the language of each request or an explicit instruction such as ‘Hinglish mein samjhao’. Try ‘Digital Electronics kholo’, ‘अगला पन्ना’, ‘padh ke sunao’, or ‘jahan chhoda tha’. Mixed speech and spoken book titles may need transcript correction. Automatic reading voice selection uses the device’s installed voices.
6. Reopen the app to return to your last selected chat. Opening a previous title restores that book's chat and last displayed passage. Bookmarks track the reader's passage. The **Original PDF** link opens the original layout at the corresponding page in a separate browser tab. Scrolling inside the browser's native PDF viewer does not update the NEXORA bookmark.

Audio is transcribed in memory. Submitted AI questions and replies are saved as text. Navigation updates a bookmark. Talk is push-to-talk and stops after about a minute. There is no background microphone listener. Books support text PDFs and DOCX, TXT, Markdown and CSV. Limits are 40 MiB per file, 2,000 PDF pages and 8 million extracted characters. Image-only scans need OCR before import. Text extraction can lose complex table layouts.

## Find a statement and compare sources

- Import a text PDF in **Library**, then enter a statement in **Find** or say **“Search my PDFs for”** followed by your phrase. In chat use **“Search my PDFs [phrase]”**, **“Which PDF mentions [phrase]?”**, or **“PDFs mein dhundo [phrase]”**. The reader opens the top match, shows the indexed title and page, and links to the original PDF at that page. With **Read replies** enabled, NEXORA reads the title, location and opening excerpt. Keyword matching expands common domain synonyms. Model numbers and distinctive phrases work best.
- Use **Projects** to group documents and save requirements, decisions and open work. Choose two indexed datasheets and start a comparison. The checklist shows direct excerpts and locations for supply, output, range and controller dependency, with a vendor question for each. Use **Draft assessment in chat** to ask the local model for a compatibility judgment against your requirements.
- NEXORA saves progress after each datasheet. Pause after the current source, or reopen a saved comparison and resume the remaining source. Completed comparisons export editable Word and Excel files. Run the launcher to install the export dependencies.

## Download a local model

Open **Models** in NEXORA to browse the included Ollama model shelf. Choose **Download** to have Ollama fetch the selected model and show progress. Once installed, choose it from the model selector at the top of the dashboard. Model sizes are approximate and model licenses differ, so review the model publisher's terms for your intended use. Downloads need an internet connection and can use several gigabytes of disk space.

## Personal recommendations

Open **For you → Enable learning** to start a local profile. It keeps category and format labels from the most recent 30 completed chat requests. Repeated subjects produce editable next-step suggestions. Repeated explicit format requests can influence future answers, while your current request takes priority. Book-related signals come from conversations in the reader. Pause stops collection and use. Reset clears the profile and dismissed suggestions. Your existing conversations and approved memories have their own storage. Learning is off until enabled.

## Use the workspace

| Feature | How to use it |
|---|---|
| Agent team | Choose **Agent team**. A planner assigns two or three specialists, workers can call tools, and a final model pass reviews their reports and tool receipts. Expand activity beneath the answer to inspect the handoffs. The agents share your selected model. |
| Memory and files | Ask to remember a preference or propose a new workspace file. Review the exact payload in **Approvals**. Approved memory is searchable across chats. Workspace files use simple filenames and exclusive creation. |
| Documents | Search passages locally or ask the model to cite the book and page or paragraph. Original PDFs and extracted passages stay in SQLite. |
| Research | Enable **Public web search** for one prompt. DDGS provides public snippets. English Wikipedia search is the fallback. Queries may include information from the current conversation. |
| GitHub | **Connections** fetches metadata for a public owner/repository and indexes it as a document. This integration is read-only. |
| Computer | Request a file-manager or calculator launch and approve it. Apps launch on the server computer. Linux needs a graphical session with xdg-open or a supported calculator installed. |
| Schedules | Choose a task or a local AI briefing, set the first occurrence and frequency, then approve. Briefs use approved memory and current tasks and appear as conversations. Reopen the page for updated background results. Failed briefs can be retried. |

Schedules run while the server is awake. On restart, each overdue schedule produces one catch-up occurrence. Daily and weekly repeats use fixed UTC intervals. The briefing worker runs independently of the browser and uses the same model execution lock as interactive chat. Use one server process per data directory.

## Linux and macOS

Use Python 3.11 or 3.12 and install Ollama for your system. From the project folder:

```sh
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements-optional.txt
.venv/bin/python setup_voice.py
ollama pull qwen3:4b
sh start_linux_mac.sh
```

If Ollama is not running, start `ollama serve` in a separate terminal. For a minimal text-only installation, Python alone can launch the dashboard, SQLite store and Ollama client. Add `pypdf` for PDF, `defusedxml` for DOCX, and `vosk` plus the acoustic model for speech input.

## Phones and tablets

Phone access shares the running laptop's chats, PDFs, projects, and tasks. The phone runs the dashboard in its browser. The laptop runs Ollama and has to stay awake. For HTTPS access and phone microphone support:

1. Install Tailscale on your laptop and phone and sign both into the same private network.
2. On the laptop, run `tailscale serve --https=8443 http://127.0.0.1:8766` and leave that terminal open. If Tailscale asks to enable HTTPS, follow its setup prompt. Copy the host from its HTTPS address, including **:8443**, without `https://`.
3. Close any existing NEXORA instance. Open **Launch_NEXORA_Mobile.bat** and paste the copied host. The terminal displays the private phone URL, username **nexora**, and a new password each time NEXORA starts. On Linux or macOS use `python3 launch.py --mobile-host your-laptop.example.ts.net:8443`.
4. On your phone with Tailscale connected, open the HTTPS URL and sign in. Use the same dashboard. Allow microphone access for **Talk**. You can add the page to your phone's home screen from its browser menu.

Keep the proxy target on port **8766**. The laptop dashboard uses port **8765**. Use Tailscale **Serve** for your private network. Keep the NEXORA password private. Close NEXORA to end access.

## Laptop wake phrase

Open **Voice options → Test “Hey NEXORA”** and say the phrase clearly. A successful test checks your microphone and whether the local recognizer heard the phrase. Choose **Enable wake phrase** for use. When it hears the phrase, wait for **Stop recording** to appear and then say your request. The recording ends after a short pause in speech, or you can stop it manually. Review the transcript or turn on automatic submission.

Wake listening is opt-in, runs in the open laptop browser, and stops on detection, when stopped manually, or after 30 minutes. Enable it again for another wake session. The English Vosk model detects the wake phrase. The normal voice setting handles your following request in English, Hindi or Hinglish. A microphone test checks the phrase and audio level. It does not enroll or verify a speaker.

## Local data and architecture

- **server.py** serves JSON and static assets, validates local requests, and starts scheduled work. The HTTP listener uses loopback, same-origin checks and a write token. The app has no multi-user authentication.
- **agent.py** holds the v1-compatible store, bounded tools and Ollama client. **nexora/team.py** coordinates the planner, specialists and reviewer. Model review can miss errors. Inspect the tool receipts for consequential decisions.
- **nexora/books.py** resolves spoken titles and saves reading sessions. **documents.py** extracts and retrieves passages. **integrations.py** handles speech, GitHub and allowlisted desktop actions. **automation.py** persists time-based work. **api.py** exposes dashboard commands.
- **web/** contains the responsive interface, book reader, voice selection and microphone audio worklet. No remote fonts, frontend build or cloud speech service is required.
- **data/** holds plaintext SQLite records and local workspace files. **models/** holds downloaded speech weights. Both are excluded from Git. Use trusted local accounts and keep backup copies while the server is stopped.

## Tests

Run `python -m unittest discover -s tests -v` using the environment with document dependencies installed. The suite covers baseline features, agent handoffs, approval-gated effects, one-shot and recurring schedules, brief retries, document parsing, duplicate titles, and reading/chat persistence. GitHub, search and speech adapters have deterministic contract tests.

For browser workflows, install Playwright in a development environment, run `python -m playwright install chromium` and then `python tests/browser_smoke.py`. Alternatively set **CHROMIUM_BIN** to a Chromium executable. The test exercises a real HTTP server and SQLite with a deterministic model, at three viewport sizes.


## Android companion app

The Android app is a native WebView companion that connects to NEXORA on your laptop. It provides a phone-friendly app icon, secure Tailscale HTTPS connection, microphone access for Talk, and Android document selection for PDF imports. The laptop remains on and runs Ollama and the NEXORA data store.

Download the APK from the repository's **Actions** page after the **Build Android APK** workflow completes. Open the workflow run, download the **nexora-android-debug** artifact, extract the ZIP, and install the APK. Android may ask you to allow installation from the browser or file manager you used. The build is an unsigned debug APK intended for personal testing.

Open NEXORA on the laptop using **Launch_NEXORA_Mobile.bat**. In the Android app, enter the phone HTTPS URL and password printed by the laptop. Keep Tailscale connected on both devices.
