# 09 — V13.0 Invincible God-Mode: World-Space Biomechanics, Analytical Two-Bone IK, Multi-Bone Skinned Garments, Camera Physics & Psychological Cinema Grammar

This reference upgrades the **Director & Creative Producer OS** and **Monarch V6 IMAX SDK** from `V12.0` to **`V13.0 Invincible God-Mode`**, eliminating anatomical local-axis guesswork, skin-tight mannequin recolors, robotic sine-wave motion, unmotivated camera moves, and emotionally flat staging.

---

## 1. The World-Space Biomechanics & Analytical Two-Bone IK Law (Zero Backward Joints)

### Why Raw Bone-Local Euler Offsets (`setBoneDelta`) Are Banned for Limbs
In glTF 2.0 / Mixamo humanoid skeletons (`homeowner.glb`, `athlete.glb`, `researcher.glb`):
- `Hips` and `Spine` rest with their child vector pointing **up (`+Y`)**, where `+rx` pitches the torso **forward (`+Z_world`)**.
- `LeftUpLeg` and `RightUpLeg` rest turned `180°` with their child vector pointing **down (`-Y`)**, where **`+rx` swings the thigh forward (`+Z_world`)** and **`-rx` swings the thigh backward (`-Z_world`)**.
- `LeftLeg` and `RightLeg` flex the shin anatomically backward via **`-rx`**, whereas `+rx` hyperextends the knee like an ostrich.
- `LeftArm` and `RightArm` rest along `∓Z_armature`, rotated `±90°` relative to the spine.

Applying guessed Euler angles to limbs inevitably causes catastrophic anatomical inversions (such as a seated character whose face and chest point forward while their thighs and knees fold backward behind the pelvis).

### Mandatory World-Space Analytical Two-Bone IK (`solveActorLimbIKWorld`)
Every limb pose (`leftLeg`, `rightLeg`, `leftArm`, `rightArm`) MUST be solved in **World Space** via exact **Law-of-Cosines Analytical Two-Bone IK** (`biomechanics_ik_garment_sdk.js`):
1. Measure current world-scaled upper and lower segment lengths $L_1 = \|P_2 - P_1\|$, $L_2 = \|P_3 - P_2\|$ directly from rest joint world positions (automatically supporting any character height scale).
2. Clamp target reach $d = \operatorname{clamp}(\|T - P_1\|, |L_1 - L_2| + \varepsilon, 0.998(L_1 + L_2))$ so joints never pop at full extension.
3. Solve exact mid-joint position in the pole plane spanned by $\hat{a} = (T_{\text{eff}} - P_1)/d$ and orthogonalized pole hint $\hat{b}$:
   $$x = \frac{L_1^2 - L_2^2 + d^2}{2d}, \qquad h = \sqrt{\max(0, L_1^2 - x^2)}, \qquad J_{\text{mid}} = P_1 + x\hat{a} + h\hat{b}$$
4. Convert world swing quaternions $\Delta Q_{\text{world}} = \operatorname{setFromUnitVectors}(\hat{d}_{\text{cur}}, \hat{d}_{\text{des}})$ into each bone's parent-local space via $Q_{\text{local}} = Q_{\text{parent,world}}^{-1} (\Delta Q_{\text{world}} Q_{\text{bone,world}})$.
5. Align `LeftFoot` / `RightFoot` sole vectors in world space so feet rest flat on the floor (`groundY`) or seat rung.

### Gate 3.5 — Automated World-Space Biomechanical Audit (`auditActorBiomechanicsWorld`)
Before rendering full frames, every shot with human actors MUST pass `auditActorBiomechanicsWorld`:
- **Seated Invariant**: Given character forward unit vector $\hat{f}$, both knees MUST satisfy $(J_{\text{knee}} - J_{\text{hip}}) \cdot \hat{f} \ge +0.16\,\text{m}$ (strictly in front of the hips — never behind!), and ankles MUST satisfy $J_{\text{ankle}}.y < J_{\text{knee}}.y - 0.14\,\text{m}$ and $J_{\text{ankle}}.y \ge y_{\text{ground}} - 0.03\,\text{m}$.
- **Standing Invariant**: Both ankles MUST satisfy $|J_{\text{ankle}}.y - (y_{\text{ground}} + h_{\text{ankle}})| \le 0.06\,\text{m}$ and horizontal Center-of-Mass (pelvis) must project inside the support radius of the feet.
- **Anatomical Knee Flexion Invariant**: Interior hip–knee–ankle angle $\theta_{\text{knee}} \in [35^\circ, 179.5^\circ]$ with bend direction aligned with `+f` (`dot(knee - chordMid, f) >= -0.02`).

---

## 2. Multi-Bone Skinned Garments & Cultural Dignity Law

### Why Texture-Only Recoloring on Base Civilian Meshes Fails
Base civilian meshes (`homeowner.glb`) model a scoop-neck short-sleeve shirt (`Mesh_1.001`) + mid-thigh shorts (`Mesh_0.001`, $y \in [0.46, 0.64]$) + bare calves. Simply recoloring those pixels black or white produces compression gym-tops or underwear silhouettes. Conversely, parenting rigid primitive cylinders/boxes to single bones creates robotic cartoon seams at joints.

### Nearest-Manifold Biharmonic Skin-Weight Transfer (`attachSkinnedCulturalGarments`)
All cultural and period garments (South Asian **Kameez** tunic with Mandarin Bandhgala collar & full loose sleeves, loose pleated **Shalwar** trousers, tailored **Sadri** waistcoat, draped **Pashmina Chadar / Bridal Dupatta**, **Sherwani**, **Lehenga**, and **Khussa / Peshawari Chappal** footwear) MUST be constructed as continuous **`THREE.SkinnedMesh`** manifolds in bind space and bound to `bodyMesh.skeleton` via K-nearest (`K = 6`) inverse-distance squared weight interpolation from `bodyMesh`'s native `skinIndex` and `skinWeight` attributes (partitioned across the sagittal midline $z = 0$ on legs so left/right trouser cuffs never cross-skin).

---

## 3. The 12 Principles of Procedural Human Performance (`applyProceduralHumanLife`)

Static poses or single-frequency `Math.sin(t * 2)` bobbing read as dead animatronics. Every living character MUST layer:
1. **Breathing Ribcage & Clavicle Cycle**: Asymmetric inhalation/exhalation (`0.22–0.28 Hz` calm, `0.38 Hz` distressed) expanding `Spine1`/`Spine2` and subtly lifting `LeftShoulder`/`RightShoulder`.
2. **Overlapping Action & Phase Lag ($\Delta\phi$)**: Motion initiates at `Hips` ($\phi_0$), propagates through `Spine` ($\phi_0 - 0.35$), `Neck` ($\phi_0 - 0.70$), and `Head` ($\phi_0 - 1.05$) so the head trails the torso organically.
3. **Cervical-Cranial Gaze Tracking (`solveHeadGazeWorld`)**: Eyes/head orient toward a concrete 3D world psychological target (`chai` cup, child's shoulder, mirror crack, camera lens) split `35%` across `Neck` and `65%` across `Head`.
4. **Moving Holds & Stateful Prop Continuity**: Even in stillness, characters maintain micro weight-shifts. Props evolve psychologically across time: e.g., **hot rising steam wisps** over fresh `chai` in Act I (`S01–S02`) vs **dead-still cold `chai` with zero steam** in Act III (`S10`, `S13`).

---

## 4. Master Cinema Grammar, Cubic-Bezier Shot Curves & Filmic Color Script

Synthesizing **Yasujirō Ozu** (low-horizon "pillow shots" of empty chairs and objects left behind), **Wong Kar-Wai & Christopher Doyle** (architectural door/window barriers, mirrors revealing emotional blind spots, color as psychological barometer), **Roger Deakins & Hou Hsiao-Hsien** (one warm tungsten practical source against cool twilight/monsoon window fill), and **Denis Villeneuve** (vast atmospheric negative space isolating a small human silhouette):

1. **Purpose-Built Cubic-Bezier Camera Curves (`CinematicCurves`)**:
   - `inShot` `[0.65, 0, 0.1, 1]`: intra-shot push-in or lateral drift peaking near `40%` with a long velvet settle.
   - `intoCut` `[0.80, 0, 0.1, 1]`: tension-building acceleration into a hard impact cut (e.g. pre-shatter vacuum).
   - `outOfCut` `[0.05, 0.85, 0.3, 1]`: kinetic arrival out of an impact cut that settles cleanly.
2. **Physical Camera Operator Rig (`evaluatePhysicalCameraRig`)**:
   - Multi-octave irrational-ratio operator breathing (`breathe` scaled by subject distance; `0.0` on Ozu pillow shots for haunting stillness).
   - Exponentially damped rigid-body trauma impulse (`shake`) triggered exclusively by real physical impacts (`f=510` Voronoi shatter, `f=687` basalt stone drop).
3. **3-Act Psychological Color & Lighting Arc**:
   - **Act I (Caged Nostalgia & Societal Conformity)**: Warm burnt-saffron sunset & golden `shaadi` practicals (`2500K–3200K`) against cool indigo dusk shadows.
   - **Act II–III (The Shattered Illusion & 3 AM Solitude)**: Desaturated monsoon slate-blue (`6500K`) pressing in around a single fragile warm practical lamp; lifted smoky shadow floor (`min_luma >= 32`).
   - **Act IV (Absence, Janazah Catharsis & Eternal Loop)**: Quiet morning pewter-blue veranda (`S13` pillow shot of the empty chair & folded shawl) dissolving into rose-gold Fajr dawn light (`S14` white cotton `kafan`, crimson roses, 24K Gold vocalized Arabic calligraphy) and closing seamlessly (`Loop MAE < 1.0`) back onto the dusk `charpai`.
