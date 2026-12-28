# FCE v5–v8 integrated development track

This branch combines four optional capabilities behind separate Python modules.
It is a development foundation, not a claim of production-ready photorealistic
animation or an end-to-end tested film pipeline.

## v5 — Environment studio
`fce.image_studio.environment.generate_environment` creates bounded transparent
environment dressing plates for forest, desert, temple, village and mountain
biomes. Existing v4 parallax layers remain available.

## v6 — Character rig
`fce.character.render_character_clip` streams one RGBA frame at a time into
FFmpeg to create a transparent, stylized 2D rig animation (walk, run, idle, wave).
It is deliberately not a photorealistic human generator or advanced 3D rig.

## v7 — Rule-based director
`fce.director.direct_storyboard` adds deterministic camera grammar and continuity
metadata to a copy of a storyboard. It is heuristic and requires director review;
it is not an AI model or semantic understanding engine.

## v8 — Visual effects
`fce.effects.build_effect_filters` provides an allowlisted, bounded set of rain,
snow, embers, grain, vignette and color-grade FFmpeg filters.

## Validation and limits
Tests cover environment plate generation, director non-mutation, effect allowlists
and character parameter guards. FFmpeg character encoding and composited full
timeline output still require on-device validation. Do not render until the phone
doctor and existing RAM/thermal/storage gates pass. Begin at 640x360, 24 fps,
short duration. No safety gate is bypassed.
