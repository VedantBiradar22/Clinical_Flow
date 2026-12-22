# Local browser smoke test

Run from `frontend` with Node 22 or newer, Chrome, and the backend Python dependencies installed.

```powershell
$env:PYTHON = 'D:\CLINICAL\clinicflow-backend\.venv\Scripts\python.exe'
npm run test:browser
```

Set `CHROME_PATH` if Chrome is installed outside the default Windows location. On Linux the default is `/usr/bin/google-chrome`.

The test builds the frontend into a new temporary directory, starts a loopback-only API with a fresh SQLite database, and signs in through Chrome as a patient, receptionist, clinic admin, doctor and platform admin. It checks each dashboard's API response and generates, edits, saves, approves and reloads a fictional clinical note. The AI provider is replaced with a local stub. This test does not verify live Gemini, email delivery, PostgreSQL policies or production hosting. It stops its child processes and removes its temporary files after the run.
