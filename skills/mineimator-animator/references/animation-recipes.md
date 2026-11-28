# Animation recipes

## A simple shot

1. Inspect first and identify the object, camera, light, and timeline/keyframe list paths.
2. Create all related items with one `build_scene_plan` call.
3. Use frame 0 for the opening pose, an intermediate frame for the arc apex, and the final frame for the landing pose.
4. Configure the camera to frame the action with a small ease-in pan; use a light keyframe only if the existing project already uses that shape.

## Plan shape

```json
{
  "operations": [
    {"op": "upsert", "path": "$.objects", "id": "hero", "value": {"name": "Hero", "skin": "skins/hero.png"}},
    {"op": "append", "path": "$.objects", "value": {"id": "block-1", "name": "Stone block", "position": [0, 0, 0]}},
    {"op": "patch", "path": "$.objects", "id": "hero", "value": {"keyframes": [{"frame": 0, "position": [0, 0, 1]}, {"frame": 30, "position": [3, 0, 2], "transition": "ease_in_out"}]}}
  ]
}
```

The field names above are illustrative. Replace paths and fields with those found in the target project's overview.
