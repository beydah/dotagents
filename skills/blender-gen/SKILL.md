---
name: blender-gen
description: Generates procedural 3D scenes, product turntables and game-ready GLB/FBX/PNG renders in two modes: -code writes deterministic headless Blender Python (bpy) scripts with PBR materials, studio lighting, safe framing and poly-budget checks; -generative writes structured 3D concept and text-to-3D prompt packs. Use for "blender-gen", "3d model", "blender scene", "product turntable", "render in blender", "export glb", "3d asset". Not for 2D diagrams (diagram-gen), 2D still posters or OG cards (image-gen) or video editing/reels (video-gen). A project LOCAL.md overrides this file.
---

# blender-gen

Deterministic 3D scene generation and asset packaging in `-code` (headless `bpy` scripts) and `-generative` (text-to-3D / concept prompt packs) modes.

## Modes

- `-code` (default): builds clean headless `bpy` Python scripts (`blender --background --python ...`), validates scene specs, triangle budgets, camera framing and export manifests before rendering.
- `-generative`: writes structured multi-view concept and text-to-3D prompt packs when organic sculpting or external 3D generators are preferred before retopology.

## Intake: 5 questions

Ask these 5 questions once before generating the scene (each carries a recommended default so the user can accept all defaults in one reply):

1. Mode and deliverable: `-code` headless Blender script + PNG/GLB output, or `-generative` 3D prompt pack? (default: `-code`, PNG hero + GLB asset)
2. Subject and real-world scale in meters (e.g. desktop hardware 0.25m, furniture 1.0m, environment 10m)? (default: hero product at 0.30m height on studio cyclorama)
3. Target aesthetic and material finish (studio matte, anodized metal, translucent glass, stylized low-poly)? (default: clean industrial matte + brushed metal PBR)
4. Render engine, resolution and frame count (Cycles vs EEVEE, still vs turntable)? (default: Cycles CPU/GPU 1920x1080 hero still, 64 samples denoised)
5. Poly and export budget (web GLB <= 50k tris / 5 MB, or high-res hero render <= 500k tris)? (default: web-ready GLB <= 50k tris, 2K textures)

## Workflow

1. Run `scripts/blender_probe.py --json` to confirm local Blender availability and version (or record headless-spec-only mode if Blender is absent).
2. Write the intake answers using `templates/intake-answers.toon` and the scene plan using `templates/scene-spec.toon` into `outputs/`.
3. Validate the scene spec with `scripts/scene_spec_check.py --spec <path> --json` and framing with `scripts/camera_frame_check.py --spec <path> --json`.
4. Check geometry and texture limits with `scripts/mesh_budget_check.py --spec <path> --json` before rendering or exporting.
5. After export, verify all declared artifacts exist and stay under size limits with `scripts/export_manifest_check.py --manifest <path> --json`.

## File map

- `references/scene-architecture.toon` — clean scene reset, metric units, collections, origin conventions
- `references/materials-and-lighting.toon` — PBR Principled BSDF rules, three-point/HDRI studio rigs, color management
- `references/camera-and-render.toon` — lens presets, sensor framing math, Cycles/EEVEE settings, turntable keyframes
- `references/geometry-and-export.toon` — modifier stack hygiene, bevel/subdiv budgets, GLB/FBX/USD export checklist
- `references/generative-prompts.toon` — multi-view turnaround and text-to-3D prompt structure for `-generative` mode
- `templates/scene-spec.toon` — structured scene specification
- `templates/intake-answers.toon` — recorded 5-question intake defaults and overrides
- `templates/render-checklist.toon` — pre-render visual and technical gate checklist
- `templates/material-card.toon` — reusable PBR material parameter table
- `templates/export-manifest.toon` — expected output files, formats and byte limits
- `scripts/blender_probe.py` — detect local Blender binary and version without side effects
- `scripts/scene_spec_check.py` — validate scene spec schema, metric scale, lighting and engine rules
- `scripts/mesh_budget_check.py` — enforce triangle, vertex, object and texture budgets by target profile
- `scripts/camera_frame_check.py` — verify camera focal length, subject fill ratio and clipping planes
- `scripts/export_manifest_check.py` — verify exported renders and meshes against declared manifest limits

## Guardrails

- Always reset the default Blender cube/light/camera explicitly inside generated `bpy` scripts; never rely on user startup `.blend` state.
- Use metric units (`1 BU = 1 m`), apply transforms (`scale = 1, 1, 1`) before bevels or GLB export, and keep normals outward.
- Keep lighting physically plausible (AgX or Filmic view transform) and forbid clipped white backgrounds or floating shadowless assets unless requested.
