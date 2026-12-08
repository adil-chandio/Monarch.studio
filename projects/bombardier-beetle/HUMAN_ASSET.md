# The human — asset pass

Everything the Zack D. Films look rests on, in one place, so the 45 s film can
be built on a character that already works instead of discovering problems shot
by shot. This is the asset report for the "A" direction: a plain, smooth,
slightly cartoony man who picks a live beetle off a wet counter and eats it.

Status: **head, hands, neck and hair exist and read.** Board at
`lookdev/human/head_sheet_v9.png` (front / three-quarter / profile / macro).

---

## 1. Why the first short failed, in one line

v2 was 19 cuts of a beetle in red tunnels. There was no person anywhere in the
frame, so "you swallowed a live bomb" was a caption, not a shot. Zack D.'s
format is not the cuts or the colours — it is **one plain human whose face we
read**, plus a camera that stays close enough to that face to see it react.
([tools + pipeline](https://www.autoclips.app/guides/what-does-zack-d-films-use-to-animate),
[format rules](https://www.autoclips.app/guides/how-to-make-zack-d-films-animation-with-ai))

Our stack maps onto his like this: Blender is Blender, Cycles stands in for his
render farm, and everything he buys from libraries (characters, props) has to be
built here in code. That is slower, but it is the only honest option in this
environment.

---

## 2. What the human is, technically

Built in `human_kit.py`, no assets imported.

**Skull** — a signed distance field (cranium + face block + cheekbones + jaw +
chin + brow ridge, with sockets, temples and a mouth crease subtracted) marched
out with marching cubes at 96×112×112 and Taubin-smoothed. Same technique the
beetle body in this repo already uses. A sphere with displacement maps was tried
first and produced a diamond-shaped mask; the SDF is what gives an organic skull
with no creases where parts meet.

**Face parts**

| part | how it is made | what it is for |
|---|---|---|
| eyes | sclera sphere + iris + pupil + emissive catchlight, all children of a gaze pivot | intent; the catchlight is geometry so it survives any angle |
| lids | skin caps cut from a shell a hair larger than the eye, hinged at the lid line, plus a dark lash edge | a blink is one rotation, and the lash line is what says "open" |
| brows | rounded boxes on pivots set on the brow ridge | the cheapest acting tool there is |
| nose | lofted wedge hugging the measured face surface, + two nostrils | profile and scale reference |
| mouth | cavity ellipsoid behind the lip line, two lip tubes that meet at rest, teeth on two arcs, tongue on the jaw | swallowing has to be visible |
| jaw | shape key + a pivot for the lower lip, teeth and tongue | opens wide enough to take the beetle |
| skin | subsurface 0.30 + pore bump | stops the plastic look |
| hair | shell raycast onto the skull, proud above a curved hairline and sunk under the skin below it | a bald head reads as a mannequin |
| neck / shoulders | capsule + ellipsoid + collar | head has to sit on a body |

**Hands** — palm, thenar pad, four fingers of three phalanges each and a
two-segment thumb, every joint on its own pivot so fingers curl and squash on
contact. A beetle that is held without finger deformation reads as composited.

**Units** — the head is authored with radius 1.0 (an eye is 0.2, the mouth is
0.5 wide); `HEAD_SCALE = 0.105` puts it in metres. Every shot value is in metres
now, because mixing the two is what put a 48 cm beetle inside the camera.

---

## 3. Where it is now, honestly

Works: proportions, eyes with real gaze, hairline, neck, subsurface skin, mouth
that opens properly, and it holds up in macro (the fourth panel of the sheet).

Still weak, and worth one more pass before a hero close-up:

1. **Profile is soft** — the nose is still a little long and the chin recedes.
   The SDF chin needs to come forward ~8 mm and the nose profile flatten.
2. **Eyes are a touch too big and too dark.** Iris should be a lighter brown
   with more visible sclera either side.
3. **No wrinkles / no age.** Fine for the format, but the mouth corners need a
   crease or the open-jaw shot will look like a puppet.
4. **Teeth still peek at rest.** They should sit behind the lips until the jaw
   opens.
5. **No ears detail** — best to keep ears out of frame (hair covers them) rather
   than model a concha properly.

None of these block the pilot: the pilot's three shots are a hand at counter
height, a macro mouth, and a gulp, none of which is a profile hero shot.

---

## 4. Pilot shot list (8 s, 3 shots) — next

| shot | frames | what has to be true |
|---|---|---|
| **P1 hand** | 0–63 | beetle on wet counter, fingers close, contact + squash, warm key, shallow background |
| **P2 mouth** | 64–127 | macro on lips, jaw drops, breath on the beetle, beetle alive in frame |
| **P3 gulp** | 128–191 | beetle tips in past the lips, jaw closes, throat moves, beetle gone |

Then the 45 s film, built beat-for-beat from this asset. Sets for the inside of
the body are already done (v2's gut / throat / machine / evert sets are 1:1
reusable — only the person is new).

---

## 5. Cost, measured

- skull march (96×112×112) + skin/hair/eyes/teeth/mouth build: **~6 s**
- a 486×864 frame with the head, 3 lights, 36 spp: **~50 s**
- so 8 s of pilot at 24 fps ≈ **16 min** at look quality, ~40 min at final spp

References: [Zack D. pipeline](https://supersets.chrisreillyportfolio.com/zackdfilms.php),
[what software](https://www.autoclips.app/guides/what-does-zack-d-films-use-to-animate),
[format rules](https://www.autoclips.app/guides/how-to-make-zack-d-films-animation-with-ai)
