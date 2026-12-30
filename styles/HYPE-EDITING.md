# Hype editing: the craft

For gym, sports, cars, events and anything cut to a beat. Read this before the first hype edit of a session. The engine
(`hype.py`) gives a strong first cut. **You** make it great by looking at frames and changing `hype.json`.

## What separates a hard edit from a template
1. **The impact lands on the beat.** Not the cut: the *impact*. The bar locking out, the glove landing, the plate hitting the
   floor. In `hype.json` that is `peak` (the second in the source) and `hit` (where it lands in the shot). If a shot feels
   soft, the peak is wrong. Fix the peak first, before adding any effect.
2. **Tension, then release.** Slow, quiet and close before the drop. One breath of near silence. Then everything.
3. **Contrast.** Fast only feels fast next to slow. Loud only feels loud after quiet. Leave some shots clean.
4. **One hero moment.** The best rep goes on the drop, and gets the biggest treatment. Mark it `"best": true`.
5. **Start on something.** The first second is a strain, a stare, a hand on the bar. Never a logo or a wide empty room.
6. **Each trick once or twice.** A freeze cut-out is thrilling once and wallpaper by the fourth time.
7. **Real sound.** Plates, breath and shouting under the music make it feel like being there.
8. **End hard.** Cut on the last hit, or hold one image. Don't drift out.

## The loop (this is where the quality is)
1. `hype.py scan <project> <clips>` and look at `moments.jpg`. Fix `moments.json`: mark the best, skip the duds (phone in the
   mirror, someone else's face, a missed rep they don't want shown), correct any time that misses the action. Use
   `frames.py` around the moment to find the exact frame.
2. `hype.py plan <project> <name> --song … --look … --title "…"`.
3. `hype.py frames <hype.json> <times>`: look at each hit, the frame before it, every title, the first frame and the last.
4. Edit `hype.json`. Move a `peak`, swap a `src`, change a `curve`, drop an effect, retime a title.
5. `hype.py render … --draft`, then `hype.py check`. Then the final render, and `check` and `qc.py` on it.
6. Watch the contact sheet with fresh eyes and ask: would this stop someone scrolling? What is the weakest shot? Replace it.
   Two or three rounds is normal.

**Few clips?** `"zoom": 1.4` with `"focus": [0.5, 0.3]` turns one clip into two cameras: the whole lift, then hands, face or plates.
The plan does this when a clip comes back; aim the focus yourself. Stay under 1.5 on 1080p files, 2 on 4K.

## Curves: how time moves
| Curve | Feels like | Use it on |
|---|---|---|
| `ramp` | rushes in, brakes on the hit | the money shot, a punch, a jump |
| `velocity` | surges on every beat | longer takes after the drop |
| `snap` | fast, then settles | one and two beat shots |
| `freeze` | stops dead on the hit | the cut-out moment (needs a clear subject) |
| `glide` | eases into slow motion | walk-ins, details |
| `slow`, `real`, `fast` | steady | intro, `raw`, B-roll |
| `rewind`, `stutter` | runs back; machine-guns the hit | once per edit at most |
| `[[-1, 0.4], [0, 0.2], [0.6, 1.5]]` | yours | anything the names don't cover |

Slow motion is best from 60 or 120 fps footage. From 30 fps the engine builds the missing frames, which holds up to about
half speed; below that, look at the frames for smears around hands and plates.

## Effects worth knowing (all in `fx.py`)
- **Hits:** `punch`, `shake`, `flash`, `rgb`, `radial`, `strobe`, `invert`, `red-hit`, `neon-hit`, `glow-hit`, `bw-hit`, `ink-hit`,
  `glitch`, `cutout` (subject in colour with a white edge, world turned to print).
- **Whole shot:** `ink`, `halftone`, `neon`, `echo`, `mirror`, `tile`, `panels`, `thermal`, `isolate`, `bw`, `burn`, `glow`.
- **Moves:** `pulse`, `push`, `pull`, `rumble` (strain before the hit), `handheld`, `tilt`, `drift`, `swing`, `stomp`; in and out:
  `whip-in`, `whip-out`, `whip-up`, `zoom-in`, `zoom-out`, `spin-in`, `slam-in`, `drop-in`.
- **Amounts:** `"shake:1.4"`. Start lower than you think; 1.0 is already loud.
- **Titles:** `slam`, `stack`, `words`, `count`, `tally`, `tag`, `type`, `wide`. `"behind": true` puts the words behind the person.

**Flashing light:** `strobe`, `flash`, `invert` and `beatflash` can trigger seizures in some people. Keep it under three flashes in
any second, and offer a version without them for anything shown in a venue or to the public at large.

## If the look they want doesn't exist, write it
This is the biggest thing a strong model adds: an effect is thirty lines of Python. Put it in `my-studio/fx/<name>.py`:

```python
import cv2, math
def heat(img, c, amt):                       # heat haze that builds until the hit
    k = amt * max(0, 1 + c.h / 1.5) if c.h < 0 else 0
    ...
    return img
FX = {"heat": heat}
```

Then use `"heat:0.8"` in any shot. New looks go in `my-studio/looks.json`: `{"my-look": {"based_on": "dark-iron", "about": "…", …}}`.
Test on single frames with `hype.py frames` before rendering. Both files are theirs and survive updates.

## Gym specifics
- **Ask for:** the heaviest set, one failed or ugly rep, chalk, hands on the bar, plates loading, walking up, the face at the
  sticking point, the drop. Side angle for a deadlift, low front corner for a squat, behind for a press.
- **Where the peak is:** deadlift = lockout or the plates hitting the floor. Squat = the turn at the bottom, or standing up.
  Bench = the press leaving the chest. Clean = the catch. Punch = contact. Pull-up = chin over the bar.
- **Numbers are sacred.** Weight, reps and body changes only from the user. Never round up, never guess from the plates.
- **People in the background** didn't agree to be in the video. Crop them, blur them or choose another take.
- **Never reshape a body** (bigger arms, smaller waist) and never fake a lift. Colour, light and speed are fair game, but
  don't use speed to make a lift look easier when the video claims a number.
- **Music that fits:** phonk and hardstyle for rage, trap and drill for swagger, boom bap for old school, cinematic for a
  comeback, no music at all for `raw`.

## Other subjects, same craft
- **Cars:** peak = wheels level with the camera, the launch, the door shutting. Keep the engine.
- **Team sports:** peak = contact with the ball. Show the result, then the reaction. The reaction is the best shot.
- **Dance:** let the body keep time. Cut on the beat *between* moves, not through them. Use `real` speed.
- **Travel:** match movement across cuts: a door opening into a wave, a turn into a turn.
- **Product:** peak = the click, the pour, the reveal. Fewer effects, better light.
