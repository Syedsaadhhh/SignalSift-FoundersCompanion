# Deploy (owner runs these; nothing was deployed by the build agent)

The app needs no secrets. It opens on the start screen and the demo replay works with no key.

## Streamlit Community Cloud

1. Go to https://share.streamlit.io, sign in with GitHub, choose **Create app**, then **Deploy a public app from GitHub**.
2. Repository `Syedsaadhhh/SignalSift-FoundersCompanion`, branch `main`, main file `streamlit_app.py`. Python version 3.13 under Advanced settings.
3. Leave Secrets empty. Deploy.
4. Check logged out (private window): press "Try with demo data, no key needed", walk to the memo. The top bar must say "Demo replay · 0 AI calls".
5. Optional live runs for judges: paste a free key under "Advanced" in the app (session only). Do not add your own key as a deployed secret: judges would spend your free quota.

## Hugging Face Spaces

1. Create a Space: SDK **Streamlit**, hardware CPU basic (free), visibility of your choice.
2. Push the repo to the Space (`git remote add space https://huggingface.co/spaces/<you>/signalsift` then `git push space main`), or link it from the Space settings.
3. The Space needs this header at the top of its README.md (keep it only in the Space copy if you prefer GitHub's README clean):

```yaml
---
title: SignalSift
emoji: 🔎
colorFrom: indigo
colorTo: yellow
sdk: streamlit
sdk_version: 1.68.0
app_file: streamlit_app.py
pinned: false
license: mit
---
```

4. No secrets. Check the demo logged out, as above.

## Before recording the video

- Open the app with `?video=1` at the end of the URL: developer expanders (run log, matrix, action log, technical details) are hidden and the timer shows whole minutes.
- Use **Reset demo** in the footer to get the clean starting state between takes.
- Never show `.env`, a key field with a value, or a terminal.
