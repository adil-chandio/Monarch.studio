# GOD V2 (`V12.0`) — Autonomous Ultra Monarch Chaos Studio Playbook

## 1. The 6 Pillars of `GOD V2` (`tools/monarch-v6-imax-sdk/`)

1. **True `16-Bit` Float HDR (`RGBA16F`) + `GTAO` Horizon Contact Shadows + `SSS` (`core/god_v2_postfx_sdk.js`):**
   - `createGodV2CinemaComposer(renderer, W, H)` automatically enables `THREE.HalfFloatType` (`EXT_color_buffer_float`) Dual-FBO HDR render targets with 8-tap Golden-Spiral Screen-Space Horizon Ambient Occlusion (`computeGtao`), cat's-eye peripheral Vogel bokeh, Panavision `2.45x` Anamorphic Bloom, Kodak 2383 split-tone ACES Filmic, and diegetic peripheral raindrop refraction (`uRainAmount`).
   - `makeGodV2Material({ ..., subsurface, subsurfaceColor, sheen, sheenColor })` adds physical dermal/petal/cloth back-wrapped Subsurface Scattering (`SSS`) and grazing cotton/velvet Fresnel sheen.
2. **6 GPU Dual-FBO Seam Transitions (`uTransMode = 1..6`):**
   - `1`: Directional Whip-Shear + Halation (`Vector Law`)
   - `2`: Z-Depth Radial Tunnel Punch (`Z Scale-Sign Law`)
   - `3`: Crystalline / Memory Luma Melt
   - `4`: Vertical Gravity Crush
   - `5`: **Time-Shatter Voronoi Prism Refraction Wipe** (for multi-decade / psychological fracture cuts)
   - `6`: **Tear-Film / Rain-Droplet Bokeh Dissolve** (for intimate emotional / rainy dusk cuts)
3. **3D Curl-Noise Volumetrics & `240 Hz` Voronoi Shatter (`core/god_v2_vfx_fracture_sdk.js`):**
   - `createCurlNoiseVolumetricField({ mode: 'mist' | 'rain' | 'petals' | 'incense' })` produces continuous zero-pop 3D curl-noise atmospheric fields.
   - Pre-fractured 3D Voronoi convex assemblies baked at `240 Hz` in `cannon-es` shatter seamlessly at exact impact frames and freeze-orbit via `warpBulletTimeFrame` + `sampleSubframeRigidBody`.
4. **Zero-Box Spatial Hairline Callouts + Chromatic/Sacred Arabic Kinetic Typography (`god_v2_vfx_fracture_sdk.js`):**
   - `loadGodV2LuxuryAndArabicFonts()` loads verified local WOFF2 binaries for `Montserrat`, `Playfair Display Italic`, `Bebas Neue`, `IBM Plex Mono`, **`Amiri` (`700`)**, and **`Noto Naskh Arabic` (`700`)**.
   - `drawGodV2SpatialCallout(...)` projects 3D world coordinates into `1.35px` glowing tapered hairline micro-callouts with **zero boxes/pills**.
   - `drawGodV2KineticTypography(...)` adds `CHROMATIC` RGB directional shear entry, `CRUSH` gravity slam, `STRIKE` razor slash, Auto Face-Dodge (`yNorm = 0.79`), and **`sacredArabic`** RTL luminous gold calligraphy shaping for Quranic/Urdu verses (`إِنَّا لِلَّٰهِ وَإِنَّا إِلَيْهِ رَاجِعُونَ`).
5. **3D Binaural Haas Object Audio + Velvet-Noise Room Convolution + Spectral-Flux Word Aligner (`python/audio_spatial_v12.py`):**
   - `binaural_place_3d_clip(...)` computes Woodworth spherical-head ITD microsecond delays + contralateral head-shadow ILD filtering + inverse-distance air rolloff.
   - `convolve_acoustic_space(...)` convolves stems with zero-hiss Velvet-Noise Room Impulse Responses (`courtyard_dusk`, `wedding_hall_muffled`, `lonely_room_clock`, `fajr_graveyard_mist`).
   - `align_words_spectral_flux_v12(...)` aligns cross-script Roman-Urdu / English display words to spoken Urdu/Hindi/English syllables using `300–3400 Hz` vowel valleys + `2.0–7.5 kHz` plosive spectral flux.
6. **Autonomous GPU Silhouette & Luma Gate (`inspectFrameSilhouetteGate`):**
   - Verifies non-black exposure, active highlight area, and `9:16` framing centroid directly from WebGL pixels during preflight.
