# Next-level run: offline work package

Video nahi ban rahi. Yeh package un 5 cheezon ke liye hai jo **bina render, bina
Blender** 45 s cut ko aapke benchmark ke qareeb le jaati hain — aur jo film
banane se pehle hi verify ho jaati hain, baad me nahi.

Abhi chal raha hai: v2 ki maujooda 1080 plates pe **look pass + type pass**
(`/tmp/short_bomb/locked/`, ~25 min CPU, 0 min Blender). Jab wo khatam hoga,
`look_gate.py` poore 45 s file pe chalega aur batayega 10 me se kitne band pass
hue. Isse pehle ke aage kuch banayein, woh number chahiye.

---

## 1. Ek palette, lock ho gaya — aur woh data hai, code nahi

`craft/look_default.json` — film ke saath versioned:

```json
"accent": [255,172,56],  "sat_mean": 0.47,  "exposure_anchor": 0.345,
"toe_rgb": [0.93,0.99,1.10],  "shoulder_rgb": [1.18,1.02,0.80],
"contrast": 1.30,  "black_lift": 0.020,
"captions": { "line_y": 1442, "base_px": 64, "max_words": 2, "fade_in_ms": 120 }
```

Nayi film isko copy karti hai, sirf `accent` aur `hue_anchor_deg` badalti hai.
Look dobara code me decide nahi hota — **waris** me milta hai.

## 2. Captions: ek style, ek line, ek maalik

`craft/caption_style.py` ek `.ass` file likhta hai, aur `libass` usko picture me
jalata hai. Koi doosra type nahi likhta. Naap ke saath:

| | v2 | ab | benchmark |
|---|---|---|---|
| line | 2 | **1** | 1 |
| words per card | 4 | **≤2** | 2 |
| cap height | 45–64 px, max 186 | **45 px hard** (64 pt) | 45 px, p50 = p90 |
| type coverage | 0.0128 | target **≤0.006** | 0.0030 |
| animation | per-word spring pop | **120 ms fade, hard out** | none |
| accent colours | gold + cyan + coral + white | **ek accent** (`#FFAC38`) + 1 support | 1 accent |

Do cheezein isme machini thi aur dono pakdi gayi:
- **Variable font ne dhoka diya.** `Montserrat-VF.ttf` ka default instance Thin
  hai; libass usko Thin render karta hai. Pehla burn 1 px hairline nikla — yaani
  v2 se *bhi* chhota. `scripts/fonts/make_cap_font.py` ek static 800-weight cut
  banata hai jiska apna family name hai (`MonarchCap ExtraBold`), kyunki instance
  bana ke bhi family name "Montserrat Thin" hi rehta hai aur name-match chup-chaap
  fallback ho jaata hai.
- **Do callers.** `compose_short` captions ko do baar lagata tha (main + CTA).
  Ab ek ASS file hai; doosra caller ho hi nahi sakta.

## 3. "Glitches": 36 spikes me se 19 bina wajah the. Ab koi nahi

`pulse_at()` 18 cuts ke ilawa **5 extra instants** pe exposure punch fire karta
tha (20.86, 21.62, 22.40, 36.5, 41.0) aur do number hits pe. Naap:

- 36 frame-pairs 15 ΔE se zyada jump karte the, unka mean **30.3** vs baqi sab **2.3**
- **81 % jump chroma** tha, brightness nahi
- **19/36** wahin land karte the jahan koi cut ya design kiya hua pulse nahi tha

Ab sirf cut apna punch carry karta hai (bible §3.1 — cut-on-action, picture khud
ko cuts ke beech punch nahi karti), aur amplitude aadha. Ye ek line ka change hai
aur usse gate ka `flash_density` 0.145 se band ke andar aata hai.

## 4. Palette + exposure: per-shot auto-level, film ke anchor ke against

`craft/look_grade.py` do stage:

- `shot_match()` — har plate ka display-mean film ke `exposure_anchor` pe, aur
  saturation `sat_mean` pe. Clamped (`0.62–1.45` lift, `0.80–1.35` sat) taake ek
  jaan-boojh ke andhera shot ko auto-level tabaah na kare. v2 me yahi nahi tha:
  per-shot saturation **0.046 se 0.800** tak jaati thi (sd/mean **0.772**,
  benchmark **0.194**). Yeh "woh vibe colouring nahi hai" ka poora sabab hai.
- `finish()` — split tone (cool toe / warm shoulder), S-curve, black lift, film ke
  look file se. Type ke **baad** chalta hai, isliye lafz shot me "photograph" hote
  hain, paste nahi.

Measured on v2's own plates: saturation 0.283 → **0.470**, black pixels 0.249 →
**0.081**, detail 0.306 → **0.456**. Ek frame re-render ke bagair.

## 5. Double-finishing — jo chup-chaap saturation kha raha tha

`film_finish.finish()` ka poora print grade ab `light_wrap=True` pe skip hota hai,
kyunki `look_grade.finish()` pehle hi woh kaam kar chuka hota hai. Do baar karne
se per-shot saturation **0.44 → 0.33** gir rahi thi. Optics + emulsion + grain
rehte hain, print grade ek hi baar lagta hai.

---

## Kya abhi bhi nahi hai (aur isliye video nahi ban rahi)

Gate imaandaar hai: **graded plate se chehra, haath, set ya wajah-wali roshni nahi
aati.** Teen chhote primitives chahiye — frame ke andar ek practical light, ek
bokeh sandwich (aage-peeche defocus), aur 2–3 k motes. Woh P1 ko *filmable*
banate hain; palette usko *ek film* banata hai. Dono chahiye, aur dono sasti hain:
teen primitives + ek pilot render, naya engine nahi.

Order: **gate number → 3 primitives → pilot 192 frames → 45 s.** Uske pehle koi
45 s render nahi.
