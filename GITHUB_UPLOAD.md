# Upload source to GitHub

1. Create a new **empty** GitHub repository (do not initialize with README).
2. Extract `ClipForgeStudio_GitHub_Source.zip`.
3. Open a terminal in the extracted folder (where `main.py` and `.github` live).
4. Run:

```bash
git init
git branch -M main
git add .
git commit -m "Initial ClipForge Studio Pro source"
git remote add origin https://github.com/YOUR_USERNAME/ClipForgeStudio.git
git push -u origin main
```

Alternatively use GitHub's **Add file > Upload files**, uploading the extracted folder's **contents** (including `.github/workflows/windows-installer.yml`) to the repository root. Some browsers hide dot-folders; Git is more reliable.

## Build installer on GitHub

Open repository > Actions > Build Windows Installer > Run workflow. After the build succeeds, download `ClipForgeStudioPro-Windows-Installer` from the workflow run's Artifacts section. The build requires GitHub-hosted Windows runner access and may fail due to package/toolchain incompatibilities. The resulting installer is unsigned. See README.md for functionality and limitations.

**Do not upload API keys, personal video files, or model weights to the repository.**
