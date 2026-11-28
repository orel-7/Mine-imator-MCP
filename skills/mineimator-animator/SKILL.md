---
name: mineimator-animator
description: Safely inspect and create Mine-imator animations through Mine-imator AI Bridge MCP tools.
---

# Mine-imator Animator

Always call `get_project_overview` before proposing or making an edit. Treat its reported container paths and existing object shapes as the source of truth; Mine-imator and Community Build versions can use different JSON structures.

Before any write, call `validate_project`; repair reported missing timeline parent IDs before saving. Tested Mine-imator projects use `-1` as the safe value for unset `view_main_camera` and `view_second_camera`; do not create arbitrary negative camera IDs.

Use `build_scene_plan` for a whole scene in one transaction. It accepts ordered `append`, `upsert`, `patch`, and `remove` operations. Each operation targets a list path such as `$.objects`, identifies items with `id` by default, and has an object `value`. Only set `create_container: true` when the project structure has been inspected and a new container is truly appropriate. If an operation is invalid, the entire plan is rejected without a write.

For characters, skins/resources, blocks, cameras, lights, and keyframes, copy the field conventions shown in the overview's `structure_samples`; do not invent a version-specific schema. Prefer stable IDs, add a clear `name`, and make keyframe frame numbers explicit.

Do not assume an axis mapping: copy the target project's existing position-field conventions. In tested Mine-imator 2 projects, `POS_Y` was used for vertical walk bobbing and `POS_Z` for lateral sway. At `fps`, seconds convert to frames as `round(seconds * fps)`: at 30 FPS, 2.5 seconds is frame 75. Use ease-in/ease-out for natural starts and stops, linear for constant travel, and gentle curves for motion arcs/cycles.

For sound or skin files already inside the approved project folder, call `import_project_asset` first. It safely copies the real file into `mineimator_ai_assets/` and returns the project-relative path. Then inspect the project's actual audio/resource record shape before attaching that path in a scene plan. Do not claim that an audio filename alone means Mine-imator has loaded the file.

After success, tell the user that a timestamped backup was created beside the project in `.mineimator_ai_backups/`. Use `undo_last_change` if they ask to revert. Mine-imator does not live-sync external project-file edits: remind the user to reload or reopen the `.miproject`.

Read [animation recipes](references/animation-recipes.md) before a first complex scene plan.
