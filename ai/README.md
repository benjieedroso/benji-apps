# Offline AI (runs on your own computer)

All five apps ship an **offline AI assistant** for Pro users. It talks to a small language model
running locally through [llama.cpp](https://github.com/ggml-org/llama.cpp) — no API key, no cloud,
no data leaving the machine.

| App | What the AI does |
|-----|------------------|
| WarrantyVault | Answers questions about your items, warranties, return windows and claim contacts |
| RentProof | Drafts a polite message to your landlord from the lease, payments and open issues |
| CareCircle | Writes a short daily care briefing from meds, doses, appointments and notes |
| DuesDesk | Drafts payment reminders and treasurer updates from the real dues/attendance figures |
| OncoSync | Summarises a case record for clinician handover (facts only, no advice) |

## What is installed

```
C:\Users\benji\ai\
├── llama.cpp\        llama.cpp Windows CPU build (llama-server.exe + DLLs)
└── models\
    └── qwen2.5-1.5b-instruct-q4_k_m.gguf   (~1.1 GB, 4-bit, 1.5B params)
```

Qwen2.5-1.5B-Instruct at 4-bit is a good fit for a laptop: about **1.2 GB RAM**, starts in
~1 second, and answers short prompts in roughly **0.5–4 seconds** on a modern CPU.

## Start it

```bat
C:\Users\benji\apps\ai\start-ai.bat
```

or on Linux/macOS:

```bash
./ai/start-ai.sh
```

Leave that window open while using the apps. Check it is up:

```bash
curl http://127.0.0.1:8080/health
```

The Django apps read these settings (defaults shown):

| Variable | Default | Meaning |
|----------|---------|---------|
| `AI_ENABLED` | `1` locally, `0` on Render | Turn the panel on/off |
| `AI_BASE_URL` | `http://127.0.0.1:8080` | llama.cpp server address |
| `AI_MODEL_NAME` | `qwen2.5-1.5b-instruct` | Name sent to the server (informational) |
| `AI_MAX_TOKENS` | `220` | Cap on answer length |
| `AI_TIMEOUT` | `90` | Seconds before giving up |

## Install on another machine

1. Download the Windows CPU build from
   <https://github.com/ggml-org/llama.cpp/releases> (`llama-bXXXXX-bin-win-cpu-x64.zip`) and unpack
   it into `%USERPROFILE%\ai\llama.cpp`.
2. Download `qwen2.5-1.5b-instruct-q4_k_m.gguf` from
   <https://huggingface.co/Qwen/Qwen2.5-1.5B-Instruct-GGUF> into `%USERPROFILE%\ai\models`.
3. Run `start-ai.bat` (or point `LLAMA_SERVER` / `AI_MODEL` at your own paths).

Want a smaller/faster model? Any GGUF instruct model works — e.g. `Qwen2.5-0.5B-Instruct` for
very low-end machines, or `Llama-3.2-3B-Instruct` for better quality. Set `AI_MODEL` to its path.

## Deploying to Render

`AI_ENABLED` defaults to **off** whenever `RENDER` is set, so the AI panel shows a short
"turned off on this deployment" note instead of calling a server that does not exist there.
The rest of each app works normally. Local AI stays a desktop-only feature unless you host a
model server yourself and point `AI_BASE_URL` at it.
