# Rezan After Dark — motivational videos

The active daily workflow now makes original **English motivational videos**, replacing English lessons for new episodes. Existing upload recovery, account isolation, midnight Asia/Dhaka schedule, backup triggers, public publication after verification, and verified Drive cleanup remain in place.

## Active production

`motivation_pipeline.py`: AI topic/title/description/tags/thumbnail concept → 12 progressive narrated chapters → 108 unique AI photographs → animated five-second shots → a 9-minute HD video → private upload → HD/metadata/captions verification → public publication → cleanup.

- Qwen3-4B-Instruct-2507 writes fresh motivational topics and practical scripts, using recent episode titles to avoid repeats. A relatable hook opens immediately; the final chapter gives a small concrete action. No fabricated studies, celebrity quotations or guaranteed outcomes.
- Narration is generated separately from image prompts, with a natural 95–150-word acceptance range. Short passages are extended with a new practical example rather than rewriting every sentence to an exact count. Duplicate sentences are ignored, complete sentences are never cut, and six attempts bound the work. Prompt-derived seeds vary repair generations. Completed chapter narration and visuals are checkpointed in `motivation-draft.json` so a retry can resume instead of discarding completed chapters.
- Kokoro `am_michael` narrates in English at neutral pitch. Twelve measured chapters are paced to 45 seconds each; extreme speed correction is rejected. Final duration must be 8–10 minutes (current target: 540 seconds).
- SSD-1B generates 108 distinct cinematic photographic backgrounds, matched to the narration. Eighteen independent workers generate six images each; a separate image worker generates a topic-specific thumbnail. No previous cartoon presenters or static thumbnail character are used.
- Backgrounds change every five seconds at 1280×720 / 30 fps. Oversampled slow zoom, alternating pan direction, restrained colour grading, vignette and short fades provide visual motion. These are animated AI stills, not actual filmed action or full image-to-video generation.
- The AI supplies a 2–5-word thumbnail headline. Large yellow/white text is composited over an AI image; unfit copy is rejected instead of cropped.
- English sentence captions are uploaded as a selectable track. Caption timing is estimated from the chapter narration and word proportions, not phoneme-level alignment. Descriptions include twelve chapter timestamps from the final fixed chapter timeline.
- Education category, English audio/metadata language, not-made-for-kids audience, standard license and synthetic-media disclosure are set. Disclosure is verified against the insert/update response and saved with the exact video ID, because YouTube omits it from `videos.list`. Description verification tolerates only terminal whitespace and CRLF normalization; actual text, chapter and paragraph changes still fail. No paid promotion is invented.

## Running and recovery

Use **Daily cinematic motivational video** in GitHub Actions. A fresh run uses the existing Drive and YouTube secrets and expected channel ID. Jobs are `prepare`, `voices`, `images[0..17]`, `thumbnail`, `render[0..17]`, `assemble`, `upload`, `verify`, `cleanup`. CPU image generation remains the costly stage; animation does not turn generated stills into live footage.

Assets and SHA-256 manifests are saved under `runs/daily-<run ID>/`. Worker retries restore matching images; assembly rejects mismatched plans/chunks, wrong durations and missing assets. An ambiguous YouTube insertion is never silently repeated. `resume_run` restores completed media for upload, and `cleanup_run` verifies before cleanup. Older English episodes retain their legacy recovery route. `motivation-history.json` is preserved when media is cleaned.

Local validation: `python -m unittest -v` (requires base dependencies and FFmpeg). Model weights are downloaded only by cloud generation stages; tests mock inference and exercise real FFmpeg rendering/pacing separately.

---

## Archived English-fluency implementation

The sections below describe the former format and are retained for existing-episode recovery. They do **not** describe new daily videos.

# English fluency conversation videos

Creates original A2 English lessons with Alex (male) and Emma (female): a white background, two 3D storybook characters, centered timed subtitles, listen/repeat/role-play sections, Python character animation, and a separately rendered white thumbnail for every video. Existing Google credentials and expected channel identity stay isolated to this repository.

## Video and thumbnail format

- 1280×720 video at 12 fps by default (24 fps is supported locally).
- Video characters include complete outer arms and elbows, white side margins and motion-safe placement. A regression check sweeps both speakers through extreme poses and rejects overlap with the subtitle mask.
- Python/Pillow character breathing, torso sway, speech-energy-driven nods and three mouth poses (closed, slightly open, open). Characters move independently; subtitles stay fixed. This is 2D puppet animation of 3D-style artwork, approximate audio-reactive mouth animation rather than phoneme-accurate lip-sync or a rigged 3D model.
- Kokoro CPU voices: Alex `am_michael`, Emma `af_heart`, speed `0.9`, neutral pitch. No horror pitch filter, atmosphere or background music.
- Daily lessons contain three original conversations, sentence repetition with speaking pauses and role play. Measured audio must be 8–20 minutes; generation stops outside that range rather than padding the lesson. The checked-in short sample uses a separate 60–90 second duration gate.
- Qwen generates a fresh situation and a complete learning benefit over two thumbnail headline lines. New runs reserve the title, headline and dialogue fingerprints before rendering so later runs can reject repeats. New thumbnails reserve a wide left region for a 4–7 word learning benefit in at least 100px display type; one large Emma portrait occupies the right region. The A2 ENGLISH badge and LISTEN / REPEAT / SPEAK label make the learning format immediately visible. Copy that cannot fit at mobile-readable size is sent back for rewriting, never truncated. Saved older lesson thumbnails retain the legacy layout for recovery. The thumbnail presenter varies her expression and pose between episodes; both Alex and Emma remain in the lesson video.

## Title and upload details

New titles lead with the specific lesson situation and include an A2 English conversation keyword phrase plus a relevant power word. Descriptions explain the actual listen, repeat and role-play exercises. Upload descriptions include chapters derived from final caption timestamps and relevant English-learning hashtags. Tags mix the situation with accurate listening, speaking and shadowing search phrases. YouTube may return different tags. Verification attempts one update and records any remaining difference as a warning. New daily lessons publish publicly after the HD upload passes all verification checks, then Drive cleanup proceeds. The script describes actual listening, repetition and speaking practice without promising learning during sleep.

Example title: **Ordering Coffee Politely | Essential A2 English Conversation**.

Uploads explicitly set English metadata language (`en`), English audio language (`en`), Education category (`27`), initial private visibility followed by verified public publication, standard YouTube license, embedding enabled, public statistics enabled and not made for kids (the lessons target adults). English SRT captions are uploaded as a separate non-draft track as well as burned into the video. The final verification checks these details, exact title and description, correct channel, successful HD processing, thumbnail confirmation and serving captions before cleanup. Location, recording date, paid promotions and other inapplicable fields are not invented. End screens/cards and comment moderation are not exposed by this uploader and retain Studio settings.

## Local preview

Install FFmpeg and Python 3.12+:

```sh
python3 -m venv .venv
. .venv/bin/activate
pip install -r requirements-fluency-preview.txt
python fluency_video.py sample --backend edge --output output/animated-sample
```

This optional preview uses Edge Jenny/Guy over the network and needs no API key. Production stays on Kokoro CPU. Outputs include `video.mp4`, `thumbnail.jpg`, `preview.jpg`, `captions.srt`, `timeline.json`, `lesson.json` and `validation.json`. Repeated lines reuse speaker-specific content-addressed speech files.

For production narration, also install `requirements.txt`, CPU PyTorch, `requirements-fluency-voice.txt` and the system `espeak-ng` dependency. Run `python fluency_voice_check.py` to test both voices. Qwen additionally needs `requirements-story.txt` (the pinned CPU wheel is intended for the Linux runner):

```sh
python fluency_video.py generate --output output/lesson
# Review/edit the generated lesson before local rendering.
python fluency_video.py render --lesson output/lesson/lesson.json --output output/lesson
python -m unittest -v
```

## GitHub daily workflow and recovery

`.github/workflows/daily-upload.yml` starts at **00:00 Asia/Dhaka**, retaining the previous cron time. This is the generation start, not a guaranteed completion time. New daily lessons publish publicly after verification. The daily job uses the same dedicated Drive folder and channel `UCwNhdtzL9XZMIAMXm81UCbw`. Required repository secrets remain `YOUTUBE_TOKEN_JSON`, `DRIVE_TOKEN_JSON`, `DRIVE_FOLDER_ID`; YouTube authorization needs `youtube.upload` and `youtube.force-ssl`. See the preserved setup notes in [docs/horror-version.md](docs/horror-version.md).

The scheduled workflow explicitly sets `DAILY_ENABLED=true`; direct `daily` invocation is disabled unless this flag is set. The example external cron remains disabled by default.

A fresh run saves the validated lesson privately before rendering, then saves completed media and a hash manifest before inserting a YouTube video. The workflow has separate jobs: Prepare → parallel Alex/Emma voice workers (with Thumbnail alongside) → Audio timing → sixteen parallel animation/render workers → Assemble → Private YouTube upload → Verify and publish publicly → Drive cleanup. Video chunks contain no audio; assembly muxes the full narration once to prevent chunk-boundary audio gaps. All render workers use global frame indices, so subtitles, mouth motion, body motion and progress stay continuous. Minimal voice dependencies and pip caching reduce repeated setup. Runtime improvement depends on runner availability and Drive transfer overhead; no fixed speed multiplier is promised. Metadata/caption/thumbnail failures retain assets.

- Fresh dispatch: leave both inputs blank.
- `resume_run= daily-<original GitHub run ID>`: restore and verify completed media, then upload only. A missing asset stops recovery; it never silently regenerates in this mode. If the video already exists, reconcile thumbnail/caption completion and run verification instead of inserting again.
- `cleanup_run= daily-<original GitHub run ID>`: verify an already completed upload and resume tagged Drive cleanup. The cleanup stage also checks older daily runs with tagged temporary media and cleans those whose existing uploads pass verification. If captions are still incomplete, use `resume_run` instead.
- An ambiguous `upload_started` state blocks a second video insertion. An ambiguous caption insertion is reconciled by listing the fixed English track name before considering another insertion.
- Saved audio and captions use exact measured timings. Video, thumbnail and SRT SHA-256 values are checked during upload-only restoration.
- Parallel voice and render jobs write separate private Drive files and manifests; no plaintext media is exposed through GitHub artifacts. Manifests bind speaker/chunks to the lesson, timing, frame rate, exact frame ranges and SHA-256 hashes. Missing or foreign assets stop assembly/upload. Disposable voice WAVs and all sixteen render chunks are included in verified cleanup.
- `--verify-only` persists verification proof without deleting media; the separate cleanup job runs only after verification success and rechecks the intended video visibility before deletion.
- The local speech cache survives retries on the same machine. A lost cloud runner cannot recover partial local narration; a normal rerun may regenerate it from the saved lesson. Upload-only recovery requires a fully saved media bundle.

The **English fluency production check** workflow runs a real Qwen lesson generation, both Kokoro voices and a complete animated sample render/FFmpeg decode without Google credentials. The component check runs all unit tests.

Workflow runs retain the job graph and code revision they started with. Updating this graph does not accelerate or restart an already active serial run. The next fresh run uses the parallel graph; the shared concurrency group and `cancel-in-progress: false` preserve the active production run.

Historical horror modules and manual workflows are preserved for old-run recovery. They are not used by the daily English workflow. The legacy automatic strict horror generation trigger is now manual-only.

No channel name, banner, external Google credentials or public visibility is changed by this migration.

## Restore the previous horror version

The exact pre-migration commit is [`ff434287f401a72cdcc02de9fa56cd1a8e3414a5`](https://github.com/Asif-Rezan/Rezan-After-Dark/commit/ff434287f401a72cdcc02de9fa56cd1a8e3414a5).

Permanent annotated GitHub tag: [`horror-before-english-fluency-2026-11-10`](https://github.com/Asif-Rezan/Rezan-After-Dark/tree/horror-before-english-fluency-2026-11-10). The original README is preserved in [docs/horror-version.md](docs/horror-version.md).

Inspect the old version without changing main:

```sh
git fetch origin --tags
git switch -c restore/horror horror-before-english-fluency-2026-11-10
```

Restore tracked project files on main with a new auditable commit (first commit/stash local changes):

```sh
git switch main
git pull --ff-only
git restore --source=horror-before-english-fluency-2026-11-10 --staged --worktree -- .
git commit -m "Restore preserved horror pipeline"
git push origin main
```

This restores tracked files, including workflow schedules. It does not restore external credentials, Google account settings, Drive data or channel branding. No force push or history deletion is needed.

Daily production sets `YOUTUBE_PUBLICATION_MODE=public`. Publication intent is saved with each new upload. Recovery reads the same video ID and verifies public visibility before cleanup. Historical uploads without a public intent retain their saved visibility.

New episode packaging (version 2) is AI-written: a situation-specific title with A2 English and conversation/speaking/listening keywords plus one truthful power word; an original description naturally covering the actual shadowing, listen-and-repeat and speaking activities; and 8–12 relevant unique tags. Validation rejects irrelevant headlines, oversized copy, missing search phrases, repeated packaging and sleep-learning/instant-fluency promises before media generation. Actual caption-based chapters continue to be appended by the uploader.

Generation recovery (2026-12-06): Long prose minLength/maxLength and regex constraints are validated against the original JSON schema in Python. Native inference receives a simplified schema to prevent llama.cpp grammar expansion crashes; required fields, types and array structure remain constrained.

Missing search labels trigger title-only repair. AI chooses a situation phrase and benefit word; the renderer-independent planner adds the accurate A2 English Conversation Practice label and validates relevance and uniqueness normally.

Headline packaging recovery: preserve all complete AI-authored words when reflowing 4-7 word benefits into two readable lines. If word count cannot fit, request only a new concise situation-specific benefit. Normal relevance, uniqueness and readability validation stays enabled; do not discard the whole package solely to resize the headline.

Headline repair now requests two independently bounded short lines (action and benefit, 18 characters each), measures their actual bundled-font pixel widths, and retries only these fields up to three times with rejected-candidate feedback. It preserves complete words and the accepted title and lesson package.
