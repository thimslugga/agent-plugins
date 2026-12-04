---
name: transcribe-anything
description: Transcribes audio, video, or YouTube/URL media to text, SRT, VTT, and JSON with the transcribe-anything CLI (Whisper backends, optional speaker diarization and word timestamps). Use when asked to transcribe, caption, subtitle, or translate speech from a media file or link, or to install or troubleshoot transcribe-anything.
compatibility: Requires Python 3.10+, uv (or pipx/pip), and network access on first run to download backend environments and models. GPU backends need an NVIDIA CUDA, Intel Arc, or Apple Silicon machine.
---

# Transcribe Anything

`transcribe-anything` ([zackees/transcribe-anything](https://github.com/zackees/transcribe-anything)) is one CLI in front of several Whisper implementations. Give it a local file or a URL (YouTube, Rumble, anything `yt-dlp` handles). It writes `out.txt`, `out.srt`, `out.vtt` and `out.json`. Some backends also write `speaker.json`, which splits the text by speaker. Everything runs locally, so no audio leaves the machine.

Each backend runs in its own isolated `uv` environment, built on first use. This keeps CUDA and torch out of your own Python. It bundles `static-ffmpeg`, so no system ffmpeg is needed.

## Installation

Check first: `command -v transcribe-anything`. If it is missing, install it as an isolated tool.

```bash
uv tool install --python 3.12 transcribe-anything   # preferred
# or: python3 -m pip install transcribe-anything
# or: pipx install transcribe-anything
transcribe-anything --help                          # success: prints usage
```

- Pin a stable Python (`--python 3.12`) when the system default is very new. The project documents 3.10+ and has not been tested on newer interpreters.
- The `SyntaxWarning: invalid escape sequence` from `webvtt` on startup is harmless.
- The first run of each backend builds its environment and downloads models. The `insane` backend downloads about 10 GB, so warn the user before starting it.
- The backend cache lives in `~/.cache/transcribe-anything`. Set `TRANSCRIBE_ANYTHING_CACHE_DIR` to move it.
- Upgrade with `uv tool upgrade transcribe-anything`.

## When to use

Use it when the task is speech to text from a media file or link:

- transcript, captions, or subtitles for a video, podcast, meeting recording, or YouTube link
- translating speech to English (`--task translate`)
- knowing who said what (diarization)
- subtitles burned into a video (`--embed`)

Do not use it for:

- real-time dictation (the optional daemon streaming mode exists but needs extra setup)
- text already available as captions (try `yt-dlp --write-subs` first)
- bulk remote hierarchies (the author's sister project, transcribe-everything, covers those)

## Choose a backend

Pass `--device`. If it is omitted, the tool auto-detects. Pick explicitly when the host is known.

| Situation | `--device` | Notes |
| --- | --- | --- |
| No GPU, or unsure | `cpu` | Reference OpenAI Whisper. Works everywhere, slowest. Full Whisper flags. |
| NVIDIA GPU, speed matters | `insane` | Much faster. Diarization with `--hf_token`. Writes `speaker.json`. |
| NVIDIA GPU, FlashAttention2 required | `insane-flash` | Fails early if no pinned wheel fits. Python 3.11, CUDA 12.8 stack. |
| Word-level timing or diarization, one tool | `whisperx` | VAD, wav2vec2 alignment, `--diarize`. |
| Apple Silicon | `mlx` | Fast on Metal. Supports `--initial_prompt`. |
| Intel Arc GPU | `xpu` | Experimental. |
| Chinese/Japanese/Korean/Cantonese heavy audio | `sensevoice` | FunASR SenseVoice. Models come from ModelScope (`--hub hf` for Hugging Face). |
| `cuda` | `cuda` | Original OpenAI model on GPU. More stable, much slower than `insane`. No `speaker.json`. |

Always pass `--output_dir` so you know where the results go.

## Workflow

1. Confirm the input (path or URL) and what the user wants out: plain text, subtitles, or speakers.
2. Pick the backend from the table. On a host with no GPU, use `cpu` and a smaller model for long files.
3. Run the command with an explicit `--output_dir`.
4. Check the result: the output directory contains `out.txt`, `out.srt`, `out.vtt` and `out.json`, and `out.txt` is not empty. Read the start of `out.txt` and report the path.
5. For GPU out-of-memory errors, rerun with a smaller `--batch-size` (`insane`) or `--batch_size` (`mlx`, `whisperx`).

## Examples

```bash
# Basic: local file, CPU, small model
transcribe-anything talk.mp4 --device cpu --model small --output_dir out/talk

# YouTube URL, auto-detected device
transcribe-anything "https://www.youtube.com/watch?v=VIDEO_ID" --output_dir out/yt

# Fast NVIDIA path; lower the batch size on 8-12 GB cards
transcribe-anything talk.mp4 --device insane --model large-v3 --batch-size 8 --output_dir out/talk

# Known language and translation to English
transcribe-anything entrevista.mp3 --device cpu --language es --task translate --output_dir out/es

# Apple Silicon with domain vocabulary
transcribe-anything lecture.mp4 --device mlx --initial_prompt "PyTorch, TensorFlow, LoRA" --output_dir out/lec

# Speaker labels (needs your own Hugging Face token, see Diarization)
transcribe-anything meeting.mp4 --device insane --hf_token "$HF_TOKEN" --min-speakers 2 --max-speakers 5 --output_dir out/mtg

# WhisperX: diarization plus word timing
transcribe-anything meeting.mp4 --device whisperx --diarize --hf_token "$HF_TOKEN" --output_dir out/mtg

# Word-level timestamps on the fast path
transcribe-anything talk.mp4 --device insane --align --output_dir out/talk

# Burn subtitles into a video
transcribe-anything talk.mp4 --embed --output_dir out/talk
```

Python API:

```python
from transcribe_anything import transcribe
transcribe(url_or_file="talk.mp4", output_dir="out/talk", model="small", device="cpu")
```

## Diarization

Speaker labels (`SPEAKER_00`, `SPEAKER_01`) need a Hugging Face token that the user creates. They must also accept the user conditions for the pyannote models, for example `pyannote/segmentation-3.0`. Without that step, pyannote raises runtime errors.

- Read the token from an environment variable (`$HF_TOKEN`). Never write it into files, commands you save, or logs.
- `speaker.json` is produced by `insane` and `whisperx`, not by `cpu` or `cuda`.
- Each entry has `speaker`, `timestamp` (`[start, end]`), `text` and `reason` (`beginning` or `speaker-switch`).

## Gotchas

- Arguments the tool does not recognise are passed to the backend. Flags differ by backend: `insane` uses `--batch-size` (hyphen), while `mlx` and `whisperx` use `--batch_size` (underscore). The `insane` backend rejects Whisper flags such as `--temperature` and `--beam_size`.
- Do not use `--model distil-whisper/distil-large-v2`. The README reports severe stuttering.
- `--device insane` with `large-v3` and large batches is fastest but can repeat text and misalign `.srt` timestamps. Add `--align` or use `whisperx` when timing matters.
- Run long jobs in the background. Large models on CPU can take longer than real time.
- For many files on a shared GPU host, `transcribe-anything serve` keeps models loaded and the CLI sends work with `--remote URL`. Binding to a non-loopback address requires an auth token.

## References

- Full flag list: `transcribe-anything --help`
- Repository and README: <https://github.com/zackees/transcribe-anything>
- PyPI: <https://pypi.org/project/transcribe-anything/>
- Docker image: `niteris/transcribe-anything`
- Backends: [insanely-fast-whisper](https://github.com/Vaibhavs10/insanely-fast-whisper), [WhisperX](https://github.com/m-bain/whisperX), [lightning-whisper-mlx](https://github.com/mustafaaljadery/lightning-whisper-mlx), [OpenAI Whisper](https://github.com/openai/whisper), [SenseVoice](https://github.com/FunAudioLLM/SenseVoice)
- Diarization model terms: <https://huggingface.co/pyannote/segmentation-3.0>
- Sister project for large batches: <https://github.com/zackees/transcribe-everything>
