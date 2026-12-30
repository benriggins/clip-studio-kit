# Video types: which way to make each one

Claude Code reads this when the user says what kind of video they want (interview Part 0, or any time later). Pick the
row, ask only what the row says is missing, and go. If nothing fits, combine: a talking video with a hype intro, a
product video with a carousel. The kit is not limited to this list.

| They want | Made with | Start from | Ask them for |
|---|---|---|---|
| **Gym, lifting, combat sports** | hype engine (§4.10) | looks `dark-iron`, `phonk-red`, `raw`, `comic`, `golden-era`, `film-lift` | 10–20 clips, their best lift, any real numbers they want shown, a song or a mood |
| **Sports highlights, team hype** | hype engine | `game-day`, `comic` | plays in order of importance, names and numbers spelled out, final score if it matters |
| **Cars, bikes, night city** | hype engine | `night-drive`, `phonk-red` | rolling shots, details, one hero shot; engine sound kept? |
| **Events, parties, concerts, dance** | hype engine | `after-dark`, `comic` | crowd, faces, lights, the biggest moment; who must not appear |
| **Gaming, tech** | hype engine | `glitch` | captured gameplay, kill or win moments, their handle |
| **Travel, food, day in the life, family** | hype engine | `wander`, `raw`, `soft-film` | 10+ clips from different places, the order of the day, one line for the end |
| **Product, fashion, real estate** | hype engine, or produce (§4.6) if there is a script | `clean-cut` | the product's real name and price, what must be readable, the call to action |
| **Before and after, comeback, transformation** | hype engine | `film-lift`, `dark-iron`, `clean-cut` | both sets of clips with real dates. Never imply a result that isn't theirs |
| **Brand film, trailer, launch** | hype engine + voice (§4.6) | `film-lift` | the one thing to feel, the last line, the logo file |
| **Wedding, testimony, ministry, memory** | hype engine, slow | `soft-film` | the moments that matter most; a voice recording if there is one |
| **Talking to camera (Reels, Shorts)** | cinema engine (§4.4b) or clips (§4.4) | brand captions + slides | the recording; ChatGPT picks the lines (§4.2) |
| **Podcast or interview clips** | clips (§4.1–4.4) | brand captions | who is who, topics to avoid |
| **Long YouTube video** | clips, long form (04) | chapters, slides | the recording, the title promise |
| **Explainer, motion graphics** | explainers (§5), produce (§4.6) | Style Lab templates | the idea in one sentence, the numbers and their source |
| **LinkedIn teaching video** | §4.9 | frame layout | the recording or write-up |
| **Carousel, document post** | Carousel Studio (§4.8) | §4.8 recipes | the source text, images |
| **3D title, spinning product, logo in metal** | `scene3d.py`, or a scene you write | §4.12 | the words or number, the brand colour, how long |

## When they say "like this" and send a reference
Run §4.11. A reference beats any row in this table: copy its rhythm, light and type size, never its footage or music.

## Mixing speech into a hype edit
A line of speech over a montage is one of the strongest things there is.
1. Transcribe the line (`transcribe.py`), or record or generate the voice (`produce.py`, only if they have it set up).
2. Lay the edit out so the line finishes just before the drop. Turn the song down under it (`song.gain_db`), or start the
   song's build where the voice ends.
3. Put the words on screen with `words` titles, timed to the transcript. Real words only.

## Shapes and lengths
| Where | Shape | Good length for a hype edit |
|---|---|---|
| Reels, TikTok, Shorts | `--format 9:16` | 9–20 s; a story can run to 35 s |
| YouTube, website | `--format 16:9` | 20–60 s |
| Feed post | `--format 4:5` | 10–20 s |

Sideways footage in a tall video: `"fit": "crop"` follows the action; `"fit": "blur"` shows the whole frame over a
blurred copy. Look at both on one shot and choose.
