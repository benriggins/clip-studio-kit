# Audio guide: help them find the right sound, and the right to use it

The song decides the edit. Settle it before cutting. Walk them through it one question at a time.

## Step 1: do they have a sound already?
Ask: **"Do you already have a song or sound for this, or should we find or make one?"**

- **"I have a file."** Ask where it came from. If they made it, bought it, licensed it or got it from a free library, keep
  it: `sound.py add <file> --title … --source … --license …`.
- **"I want that trending song / a famous song."** Don't download it. Two good routes:
  1. **Add it in the app (best for reach).** The edit is cut to the song's beat, exported without music, and they add
     the song from the app's own library when posting. See Step 4.
  2. **Something with the same feel** that they can use anywhere: Step 2 or 3.
- **"No idea."** Ask how the video should feel, then run `sound.py audition` with three or four fitting styles and let
  them pick by ear.

## Step 2: make one (free, on their computer, theirs)
`sound.py make --style phonk --seconds 30 --seed 4`. Styles: `sound.py styles`. Change `--seed` for a new tune, `--bpm` for
energy, `--key` for colour. Tracks have a proper intro, build, half a beat of silence, and a drop at an exact time, so cuts
land perfectly. They are simple instrumental beats: honest, hard, good under an edit. For a full song with vocals or a
richer mix, use Step 3.

If they already pay for a music service, `sound.py brief --style … --seconds …` writes the prompt. Check that their plan
allows the use they want. If ElevenLabs is already set up for `produce.py`, its music works too.

## Step 3: download one they may use
Help them search and check. They click download themselves; you never sign up, accept terms or buy for them.

| Place | Good for | Check before using |
|---|---|---|
| YouTube Studio → Audio Library | free tracks and sound effects | some need a credit line; read the licence shown for the track |
| Meta Sound Collection | Facebook and Instagram posts, business accounts too | it is meant for Meta's apps; don't assume it covers YouTube or TikTok |
| TikTok Commercial Music Library | TikTok posts for a business, brand or sponsor | cleared for TikTok only |
| Pixabay Music, Free Music Archive, Incompetech | free downloads | each track has its own licence; some need a credit, some bar commercial use, and some are still claimed automatically on YouTube |
| Epidemic Sound, Artlist, Soundstripe, Uppbeat | wide choice, clear licences | paid or limited free plans; cover is tied to their account |

How to choose with them:
1. Search by mood, tempo and length, not by artist: "phonk 140 bpm instrumental", "dark trap no copyright drop".
2. Listen for: a clear drop in the first 30 seconds, no vocals fighting a voice, drums you can feel on a phone.
3. When the file is in `inbox/`, run `sound.py add … ` with the page address, the licence name and any credit line. That
   record is their proof if a platform ever asks.
4. Look at the beat map it draws. If the drop or tempo is wrong, fix it: `beats.py <song> --bpm 140 --drop 13.7`.

## Step 4: cut to a song they will add in the app
No file needed. Ask them to open the song in the app and tell you:
- the tempo (search "<song> bpm"), and
- the second where the part they want drops, on the app's own timeline.

Then: `beats.py --grid --bpm 142 --drop 7.4 --seconds 40 --out projects/<p>/song.beats.json` and give that file to
`hype.py plan --song`. Post the `-no-music.mp4` file: it keeps the plates, voices and hits. Tell them the exact second to
start the song at (`song.start` in hype.json) and to slide it by a hair until the first hit lands. Say plainly that
this last nudge is by ear, because apps don't let us set it to the frame.

## The rules on rights (say these simply, once)
- **Personal account, song from the app's library:** normal use.
- **Business account, sponsored post, or anything that sells:** the hit songs are usually not covered. Use the app's
  commercial library, a licence, or an original track.
- "Royalty free", "no copyright" in a video title, "only 10 seconds" and "I gave credit" are not permission.
- Never rip audio from YouTube, TikTok, Instagram, Spotify or a film, and never help someone hide a song from a
  copyright filter. That includes shifting its pitch or speed.
- This is practical guidance, not legal advice. For an ad campaign, check the licence itself.

## Sound beyond music
- **Their own sound is gold.** Plates landing, chalk, breath, an engine, a crowd. `natural_db` in hype.json controls it, and
  look `raw` is built on it. Ask them to film with the sound on.
- Hits, booms, risers and whooshes come from `sound.py sfx`, made on the computer. Their own files go in `my-studio/sfx/`.
- One big sound per big moment. If every cut has a whoosh, none of them matter.
