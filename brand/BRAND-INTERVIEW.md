# Brand interview and Style Lab (Claude Code runs this; a few questions at a time)

Offer a sensible default for every question so the user can just say "yes". If they have a website, YouTube
channel or Instagram, offer to read it first and propose the answers for them to confirm.

## Part 0: what do you want to make? (ask this first)
The answers decide everything after it, so nobody sits through questions they don't need.

A. **What kind of videos?** Offer choices, let them pick several, and accept anything else in their own words:
   gym and fitness · sports highlights · cars · events and nightlife · travel and daily life · product or fashion ·
   real estate · gaming · wedding, family or ministry · talking to camera · podcast clips · explainers and motion
   graphics · YouTube videos · carousels. Save to `video_types`. Then read their rows in `styles/VIDEO-TYPES.md`.
B. **Who is it for, and where will it go?** Themselves, a client, a business? Which apps? A business account or a paid
   post changes which music they may use (`styles/AUDIO-GUIDE.md`), so ask now and save `music.use` as personal,
   business or client.
C. **Show me what you love.** Ask for **two to five videos, or creators, whose edits make them stop scrolling**, and one
   they can't stand. Any of these works:
   - a file or screen recording: run `tools/reference.py` on it and look at the sheet;
   - screenshots: look at them;
   - a link or a name: open it if you can, otherwise ask them for a screen recording. Never download it for them.

   For each one ask **"What is it that gets you: the speed, the look, the music, the words, the way it starts?"** Their
   answer matters more than the numbers. Save each to `references` with what they said about it.
   For gym content, prompt them: a lifter they follow, a brand's ad, a film scene, a game trailer. All are good answers.
D. **What do you already have?** Clips (how many, filmed how: phone, 60 fps, sideways or upright), a song, a logo, photos.

**How much of the rest to ask**
- **Only edits without talking** (gym, cars, events, travel…): Part 1 questions 1, 3, 6, 7 and 8, then Part 2, then **Part 3b**.
  Skip the voice, the slide templates, the ChatGPT Project and Part 4.
- **Talking videos, explainers or carousels:** all parts, in order. Add Part 3b if they also want hype edits.
- If they'd rather just start: colours and accent from their logo or a reference, look `dark-iron` (or the first look for their
  type), and learn the rest from their reaction to the first edit.

## Part 1: who you are (about 5 minutes)
1. **Name and handle:** the name viewers know you by, and your main handle.
2. **What you teach or talk about:** one sentence.
3. **Who it's for:** describe the one person you most want to reach.
4. **Your promise:** what changes for that person after watching you?
5. **Voice** (saved as `voice.tone`; the ElevenLabs voice is picked later, by ear): three words for how you sound (for example: direct, warm, funny). Anything you never want to sound
   like?
6. **Your offer or call to action:** a free download, a newsletter, a product, a booking link? Its name and URL.
   (It's fine to say "none yet".)
7. **Platforms:** Instagram Reels, YouTube Shorts, YouTube long-form, LinkedIn, TikTok. Which ones, and which
   matters most?
8. **Words and claims to avoid:** anything you never say, or never want implied (results, guarantees, topics).
9. **What you film:** talking to camera, screen recordings, podcasts or interviews, walking and talking, training,
   games, products, places, events? One person or several? On a phone or a camera?

## Part 2: the look (colours and fonts)
10. **Colours:** do you have brand colours? If yes, get the hex codes, or read them from their website or logo.
    If not, offer three palettes that suit their voice:
    - **dark premium:** near-black, warm cream text, gold accent;
    - **clean light:** off-white, ink text, one bold colour;
    - **bold:** deep colour background, white text, bright accent.
    - **iron** (gym, cars, nightlife): black, bone white text, one violent accent such as signal red, acid green or orange.

    Five values are needed: background, surface (cards), text, muted text and accent. Check the contrast.
11. **Fonts:** suggest pairings from Google Fonts that match the voice:
    - **display (headlines):** DM Serif Display, Playfair Display, Fraunces, Archivo Black or Space Grotesk;
    - **body (labels):** Inter, Manrope or DM Sans;
    - **captions (must be a static, heavy font):** Anton, Bebas Neue, Archivo Black or Oswald.

    Write `my-studio/brand.json`, run `tools/fetch_fonts.py`, then continue.

## Part 3: Style Lab, part one (they choose by looking)
Run `tools/stylelab.py looks`. It renders a gallery in **their** colours and fonts and opens it in the browser.
Ask them to pick:
12. **Slide templates:** which explainer layouts they like. Pick any number of steps, compare, stat, quote,
    timeline and tiers. Every video can mix them; these become their defaults.
13. **Animation feel:** one of smooth, punchy or minimal.
14. **Caption style:** one of rise, karaoke or pop. Also ask: UPPERCASE or normal case?

Save these choices to `my-studio/brand.json`: `style.templates`, `style.feel`, `captions.style` and
`captions.uppercase`. If they want changes ("the gold is too bright", "bigger captions"), adjust and re-render
before moving on.

The gallery also asks **what they like and can't stand** (shake, flashes, slow motion, big words and so on). They click,
press **Copy my picks**, and paste the result to you. Save it to `taste` in `brand.json`: `likes`, `dislikes` and `notes`.

## Part 3b: Style Lab for edits (gym, sports, cars, events, travel, product…)
They choose by watching **their own clips** cut different ways.
12b. Ask for 5 or more clips in `inbox/`. Then run `tools/stylelab.py edits inbox --types <their types>` in the background (a
     few minutes; it renders one look at a time to go easy on the computer). It opens a page with each look, music included.
13b. They mark each look **Love it / It's OK / Never**, do the same for the list of techniques, add notes, and paste their
     picks back. Ask one follow-up about the look they loved most: **"What would make it perfect?"**
14b. **Sound:** `tools/sound.py audition <three or four fitting styles>`, or their own song. Follow `styles/AUDIO-GUIDE.md`.
15b. **Words on screen:** none, a few big ones, or lots? Any phrase that is theirs?
16b. **Lines you don't cross:** faces to avoid, injuries, other people in the gym, bodies, brands on clothing, flashing lights.

Save to `brand.json`: `hype.looks` (favourites, best first), `hype.never` (looks and effects), `hype.accent`, `hype.titles`,
`music.liked`, `music.avoid`, `taste`. A look they'd change becomes their own in `my-studio/looks.json` with `based_on`.

## Part 4: Style Lab, part two (on their first real video, after the first ChatGPT plan)
Run `tools/stylelab.py clip <clip-plan.json> <clip-id>` on the first clip. It renders the same clip three ways
from their footage and opens a comparison page:
- **A:** natural pace · wide/tight framing · rising captions
- **B:** tight pace (pauses cut out) · punch-in on hooks and payoffs · pop captions
- **C:** natural pace · one locked framing · karaoke captions

Then ask:
15. **Pace:** natural (keep the breaths) or tight (cut the pauses)?
16. **Framing:** alternate wide/tight, locked, or punch-in on key lines?
17. **Splice style** (this goes to ChatGPT): **argument** (build the strongest point from lines across the whole
    video; the default), **moment** (the single best continuous stretch, lightly trimmed), or **mixed** (decide per
    clip).
18. Anything else from what they just watched: caption size, music (none by default), graphics density
    (light / medium / heavy).

Save to `my-studio/brand.json` (`style.pace`, `style.crop`, `style.splice`, `style.graphics_density`) and update
`my-studio/MY-STYLE.md`.

## After the interview
0. **Read it back.** In five or six short lines: what they make, who for, the look, the sound, what they love, what you will
   never do. Ask "Did I get you right?" and fix what's off. This is the moment they feel understood.
1. Write `my-studio/MY-STYLE.md` from `brand/MY-STYLE.template.md`. It is **their** editing SOP, in plain
   language, with every choice and the reason they gave.
2. For talking videos: write `chatgpt-project/06-BRAND-PROFILE.md` from `brand/BRAND-PROFILE.template.md`, then ask them to upload or
   replace it in their ChatGPT Project.
3. Commit in their studio repo: `git -C my-studio add -A && git -C my-studio commit -m "Brand and style"`.
4. Whenever they change their mind later ("I want bigger captions from now on"), update `brand.json`,
   `MY-STYLE.md` and, if it affects ChatGPT, `06-BRAND-PROFILE.md`. Then commit.
