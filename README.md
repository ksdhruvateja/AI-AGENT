# OmniDesk

A local Windows office with 28 agents for sales, research, proposals, marketing, reporting and team chat. The dashboard runs at [127.0.0.1:8792](http://127.0.0.1:8792/#/home). [See the workflow diagram](WORKFLOW-PREVIEW.md).

## Set up a new PC

Use Windows 10 or 11 x64, a writable folder, an internet connection for setup, and enough RAM and disk space for the Ollama models. The core office can run without the optional NVIDIA media environment. Large models and video rendering have separate hardware requirements.

1. Install [Python for Windows](https://www.python.org/downloads/windows/) with the **py** launcher. Use Python 3.12 or later. The main app was tested with Python 3.15. Install [Git for Windows](https://git-scm.com/download/win) and [Ollama](https://ollama.com/download/windows).
2. Open Ollama. In PowerShell, verify Python and download the three models checked by the installer.

```powershell
py -3 --version
ollama pull qwen3.5:4b
ollama pull qwen3.5:9b
ollama pull qwen3-embedding:0.6b
ollama list
```

3. Clone the repository and run setup. Alternatively, download the GitHub ZIP, extract the entire folder, and double-click **Install.cmd**.

```powershell
git clone https://github.com/ksdhruvateja/AI-AGENT.git
cd AI-AGENT
.\Install.cmd
```

Setup creates `.venv`, installs the pinned Python packages and Chromium, checks Ollama on port 11434 and dashboard port 8792, tests a temporary database and dashboard assets, backs up any existing database, then starts the app. Keep the console open. Open [Home](http://127.0.0.1:8792/#/home) in a browser.

**For later sessions**, start Ollama and double-click **Start.cmd**. Use **Stop.cmd** for a clean shutdown. Optional **OfficeSetup.cmd** registers a Windows logon task and desktop shortcut for the current user. Keep the checkout in place after registering the task.

## First run

- Open **Company rotation** and choose **Add company**. Enter the business description, requirements, hours and team. Add a strategy and check the queue.
- Use **Omni Office** to inspect a desk. In **Messages**, select an agent and ask “What are you doing?” Use `@19 status` in the team channel for a summary.
- Review **Leads**, **Pipeline**, **Proposals** and **Reports** as work arrives. A fresh installation has no previous customer history.
- In **Marketing studio**, select the company and platform, open a draft and choose **Open preview**. Check the actual media and Chief review before approving publication.
- Open **Connections** and **Settings** to configure your own accounts. Mail, social posting, calendar and external APIs require separate credentials and provider permissions. Keep sending and publishing disabled until you have verified the target account and approval settings.

## Optional features

| Feature | Setup |
| --- | --- |
| Google Calendar | Run **CalendarSetup.cmd**. Place your own Google desktop OAuth client file in the opened data directory as `calendar.json`, restart and authorize the account. |
| Capture selected browser text | In a Chromium browser's extension settings, enable developer mode and load the unpacked `Capture` folder. |
| Map data | Install DuckDB with `.\.venv\Scripts\python.exe -m pip install duckdb`. See `mapdata.py` for the separate geographic index builder. Large datasets are not included. |
| Speech, images and video | Follow the media setup below. |
| Additional models | Review agent model settings and pull the exact tags with `ollama pull MODEL_TAG`. Available memory and installed models determine which tasks can run locally. |

### Optional local media setup

Use a compatible NVIDIA GPU and driver for the CUDA 12.6 PyTorch packages, Git, **Python 3.12 x64** alongside your main Python, and substantial free space. Review the third-party model terms before downloading or using assets commercially. Some repositories may require a Hugging Face account and license acceptance.

Run `.\MediaSetup.cmd` from the checkout. It asks before downloading. The script builds an isolated media environment, installs the frozen media, video and presenter package sets, checks CUDA and downloads speech models, SDXL, SadTalker and Wan assets. Model files stay outside Git. Restart OmniDesk, check the voice and video status, and test a private preview before relying on the pipeline. This optional installer has not been verified end to end on a second GPU machine.

## Storage and privacy

The default root is `%LOCALAPPDATA%\OmniDesk`. Override these paths with Windows user environment variables before starting the app. Restart your terminal after changing them.

| Variable | Default under the root | Contents |
| --- | --- | --- |
| `OMNI_DATA` | `Data` | SQLite database, local settings, logs and generated files |
| `OMNI_MODELS` | `AI-Models` | Media environments and downloaded model assets |
| `OMNI_MAPDATA` | `MapData` | Optional geographic data |
| `OMNI_MEDIA_PY` | `AI-Models\media-env\Scripts\python.exe` | Alternate media interpreter |

Ollama manages its own model storage. Credentials may also live in Windows Credential Manager. This repository excludes live databases, backups, generated customer content, account credentials, browser sessions, model weights and virtual environments. Tests include synthetic examples. On a PC with a legacy `%LOCALAPPDATA%\OmniProDesk` installation, startup can copy that data into an empty target. Back up existing data before upgrading. To reuse another existing data folder, set `OMNI_DATA` to its absolute path before setup. Never run two instances against one database.

## Verify and update

Run these from the project folder after setup. The agent test uses simulated external services and does not verify real provider credentials or media quality.

```powershell
.\.venv\Scripts\python.exe -X utf8 smoke.py
.\.venv\Scripts\python.exe -X utf8 check.py -v
.\.venv\Scripts\python.exe -X utf8 verify_all_agents.py
```

To update a Git checkout, stop OmniDesk, back up the entire data folder privately, run `git pull --ff-only`, then run **Install.cmd** again. Reconnect credentials on a new PC. Never commit local data or tokens.

## Troubleshooting

- **Python not found** — run `py -0p` and check that the Python launcher and required versions are installed.
- **Ollama unavailable** — open Ollama and check `ollama list`. The three exact tags above must be installed. Check `http://127.0.0.1:11434/api/tags`.
- **Port 8792 occupied** — stop the older OmniDesk instance before running setup.
- **Package installation failed** — check the first pip error, Python version, package index and network access. Re-run setup after correcting it.
- **Missing video or voice** — check CUDA, the model downloads, media interpreter and free disk space. The main installer only sets up the core office.
- **Dashboard does not start** — review the console and `supervisor.log` in the data directory. Keep the server on localhost.
