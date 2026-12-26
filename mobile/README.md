# Mobile capture wrapper (Android / iOS browser)

This is a mobile-first web wrapper, not a native APK. The phone captures or
selects one image, uploads it to the host, and displays the actual annotated
image, six-stage pipeline, text/status and downloadable JSON. The common
Python pipeline calls MATLAB on the host; no MATLAB license on the phone.

Install the base dependencies from the repository root:

```sh
python -m pip install -r python/requirements.txt
python mobile/server.py --backend matlab
```

Open the private URL printed in the terminal on the PC. To use a phone:

```sh
python mobile/server.py --bind 0.0.0.0 --backend matlab
```

Connect PC and phone to the same trusted Wi-Fi; replace the printed host with
the PC's LAN IP if needed (`ipconfig` on Windows, `ip addr` on Linux). Permit
TCP port 8765 only on the private network. Open the printed URL including
the randomly generated token and trailing slash. Select **Take photo** or **Choose file**, then **Process photo**. Use explicit `--backend python` on PCs
without MATLAB. No internet service is contacted.

Photos are saved under `output/jobs/inbox`; per-image outputs are
`output/jobs/results/<job-id>/`. The server directly runs the common job
runner; don't also start the folder watcher unless you need it for manual
drops. The server is single-job-at-a-time. HTTP is not encrypted: do not
port-forward or use on an untrusted network. Delete local jobs manually
when no longer necessary. Use only photos you have permission to process.
