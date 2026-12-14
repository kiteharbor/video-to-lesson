+++
number = 1
title = "Godot's seven kinds of layers: what each one really does"
summary = "Layer is what an object is, mask is what it looks for: the same pair runs through Godot's physics, render, navigation and avoidance layers, and one line with an XOR keeps the moonlight out of one room"
tags = ["godot", "physics", "collision", "rendering", "lighting", "navigation", "avoidance", "bitmask"]
author = "Kite Harbor Games"
source_url = "https://www.youtube.com/watch?v=0-V2s3Kt92Q"
original_url = ""
source_kind = "url"
source_file = ""
published = "2026-12-14"
duration = "1:48"
language = "en"
added = "2026-12-14"

[[frames]]
at = 4.6
name = "seven-layer-kinds"

[[frames]]
at = 14.6
name = "layer-and-mask"

[[frames]]
at = 28.6
name = "ray-mask-only"

[[frames]]
at = 47.0
name = "moonlight-without-and-with"

[[frames]]
at = 56.6
name = "room-layer-code"

[[frames]]
at = 63.6
name = "xor-one-layer-off"

[[frames]]
at = 84.0
name = "lantern-cone-code"

[[frames]]
at = 100.0
name = "five-lines-summary"
+++
# Godot's seven kinds of layers: what each one really does

> Lesson from a video, written for an AI that will apply it to a game. What the video says and
> shows is kept apart from what the writer of this lesson adds (the "Notes" sections). The
> transcript (`transcript.md`) and the source (`source.json`) are beside this file.

## In short

Godot has seven kinds of layers, each a row of bits: 2D and 3D render, 2D and 3D physics, 2D and
3D navigation, and avoidance. This 1:48 short by Kite Harbor Games explains all of them with one
rule: the layer is what an object is, the mask is what it looks for. A body stops at a wall only
when its mask holds the wall's layer, and a ray has a mask and no layer. Render layers decide
which cameras and lights see a mesh: in the opening film of the author's game, one line,
`0xFFFFF ^ IntroSet.ROOM_LAYER`, keeps the moonlight out of a room seen through a door. The video
ends on a twist: the game itself has no collision shapes and no raycasts, and by a label on
screen spends 0.1 ms of a frame on physics.

![Project Settings, Layer Names: the seven kinds, with the count of the one under the cursor](frames/seven-layer-kinds.jpg)

## What the video teaches

1. **Seven kinds** (0:00). Project Settings > Layer Names lists 2D Render, 3D Render, 2D Physics,
   2D Navigation, 3D Physics, 3D Navigation and Avoidance. As the cursor passes, a badge gives
   the count: 20 for 2D Render, 32 for 2D Physics, 3D Physics, 3D Navigation and Avoidance.

2. **Physics: layer and mask** (0:10). "The layer is where an object is. The mask is what it
   looks for." A capsule, Player, has Layer 1 and Mask 1 in its Collision section. The orange
   wall is on layer 2. Without 2 in the player's mask he walks right through it; with 2 ticked,
   he stops (0:17).

   ![The Player's Layer and Mask grids: layer, what I am; mask, what I look for](frames/layer-and-mask.jpg)

3. **A ray has only a mask** (0:23). RayCast3D shows a Collision Mask and no layer. Its mask
   holds only layer 2, so the ray passes through a pane of glass and hits only the wall.

   ![RayCast3D with only layer 2 in its Collision Mask, passing the glass and stopping at the wall](frames/ray-mask-only.jpg)

4. **Name the layers** (0:30). In Project Settings > Layer Names > 3D Physics, layer 1 becomes
   "player", layer 2 "walls", layer 3 "glass". The inspector's grid then says "walls" on hover
   instead of "Layer 2", with "Bit 1, value 2" under it.

5. **Render layers** (0:35). "Rendering has 20 layers. They decide which cameras and which
   lights see a mesh." The inspector shows the same 20-cell grid three times: Layers in a
   mesh's VisualInstance3D section, Cull Mask on a Camera3D, Cull Mask on a light (Sun).

6. **The room under the lighthouse** (0:41). In the opening film of the author's game, the
   keeper's room sits under the lighthouse and is seen through an open door. The moonlight
   outside would light the room too: in the "without" half of a side by side, the room's back
   wall is washed out; in the "with" half it keeps the warm light of its own lamp.

   ![Without and with: the room lit by the moon, and the room kept off the moon's layers](frames/moonlight-without-and-with.jpg)

   So the room went on its own layer, and the moon lights every layer but that one (0:51). Two
   cards show the code:

   ![The two lines: the room's meshes on ROOM_LAYER, the moon's cull mask without it](frames/room-layer-code.jpg)

   `screens/intro/intro_set.gd`:

   ```gdscript
   (node as VisualInstance3D).layers
       = ROOM_LAYER
   ```

   `screens/intro/intro_sky.gd`:

   ```gdscript
   moon.light_cull_mask =
       0xFFFFF ^ IntroSet.ROOM_LAYER
   ```

   The cards show single statements and nothing around them: where `node` comes from and where
   `ROOM_LAYER` is declared (a constant of `IntroSet`, by the second card) are not shown.

7. **0xFFFFF ^ 2** (0:57). "0xFFFFF is twenty ones in binary: all twenty render layers" (the
   on-screen captions; the transcript mishears it). "The XOR switches one off" (1:02): a row of twenty bit cards under `0xFFFFF ^ 2` turns its
   second card to 0. So `ROOM_LAYER` is the value 2, which is layer 2.

   ![0xFFFFF ^ 2: twenty bits, the second one off](frames/xor-one-layer-off.jpg)

8. **Navigation layers** (1:05) "say where an agent may walk, a boat on water, a hero on land".
   The demo has a blue Water region on navigation layer 2, a green Land region on layer 1, and
   an Agent whose Navigation Layers hold layer 2.

9. **Avoidance layers** (1:12) "say who steps aside for whom". The Agent's Avoidance Layers and
   Avoidance Mask grids each hold layer 2.

10. **A game without physics** (1:16). "My game has no collision shapes and no raycasts at all."
    A creature is in the lantern's light when it is close enough and inside the beam's angle
    (1:21):

    ![The lantern's test in code, over the game: distance, then the angle to the boat's heading](frames/lantern-cone-code.jpg)

    `core/bow_light.gd`:

    ```gdscript
    var distance := from.length()
    var far := reach(keeper)
    if distance > far + slack:
        return false
    var off := absf(keeper.boat.heading
        .angle_to(from)) - half(keeper)
    if off <= 0.0:
        return true
    ```

    The card draws `<=` as one sign, `≤` (a font ligature). It shows the middle of a function:
    its signature, and what it returns when `off` is above 0, are not on screen. "Physics takes
    a tenth of a millisecond of my frame" (1:27), with a "physics 0.1 ms" label over the game.

11. **The summary** (1:30): layer, what I am; mask, what I look for; render, who sees me;
    navigation, where I go; avoidance, whom I dodge.

    ![Five lines: layer, mask, render, navigation, avoidance](frames/five-lines-summary.jpg)

## Numbers and claims

- Layer counts (0:00, shown as badges in Project Settings; 0:35, said for render): 20 render
  layers, 32 for physics, navigation and avoidance. The writer checked them on Godot 4.7.2
  (ProjectSettings `layer_names`): 2D render 20, 3D render 20, 2D physics 32, 3D physics 32,
  2D navigation 32, 3D navigation 32, avoidance 32.
- `0xFFFFF` is twenty ones in binary (0:57, shown): true, it is 1,048,575, or 2^20 minus 1.
- The game uses no collision shapes and no raycasts (1:16): said, not shown.
- Physics takes 0.1 ms of the frame (1:27): said, with a "physics 0.1 ms" label on the game's
  screen. No profiler, device or frame budget is shown.

## When to use it, and when not

From the video: physics layers and masks decide what stops what; a ray's mask lets it look past
some objects (glass) for others (walls); render layers keep one light or camera off part of a
scene; navigation layers keep different kinds of agents on different ground; avoidance layers
say who gives way to whom. And when a game's question is simple geometry (near enough, inside a
cone), a distance and an angle can replace collision shapes and rays altogether.

The writer's notes:

- The lantern's test fits a top-down game where nothing blocks the light. Once walls must cast
  a shadow on the test, or there are hundreds of objects to check each frame, a physics query
  (with a mask) or a spatial grid comes back.
- Layers cost next to nothing to keep: each is a bit test. What they cost is attention, since a
  number in code says nothing about what it means; name the layers and keep their values as
  named constants, as the video's `ROOM_LAYER` does.

## Notes for applying it

The writer's notes, for Godot 4. Where each kind of layer lives:

- **Names**: Project Settings > Layer Names (the list in the first frame), stored as
  `layer_names/3d_physics/layer_2` and so on. Names show in the inspector's grids; code still
  uses numbers or bit values.
- **Physics**: `CollisionObject2D/3D.collision_layer` (what I am) and `collision_mask` (what I look
  for). `set_collision_layer_value(2, true)` and `set_collision_mask_value(2, true)` take the
  layer's number, so no bit arithmetic is needed. Godot detects a contact when either body's mask
  holds the other's layer; a body that moves itself (`CharacterBody3D.move_and_slide()`) is
  stopped by what its own mask holds, which is the video's wall demo.
- **Rays and queries**: `RayCast2D/3D.collision_mask` (and `ShapeCast2D/3D`). In code,
  `PhysicsRayQueryParameters3D.create(from, to, mask)`. A ray has no layer because nothing
  looks for it.
- **Render, 3D**: `VisualInstance3D.layers` is what a mesh is, `Camera3D.cull_mask` what a camera
  draws, `Light3D.light_cull_mask` what a light lights: one pair, three nodes. `Decal` and
  `ReflectionProbe` have a `cull_mask` too. `set_layer_mask_value()` and `set_cull_mask_value()`
  take a layer number. A layer is set per node, not inherited by children, so the video's line
  most likely runs over every mesh of the room (a guess: the loop is not shown).
- **Render, 2D**: `CanvasItem.visibility_layer` with `Viewport.canvas_cull_mask`; for 2D lights,
  `CanvasItem.light_mask` with `Light2D.range_item_cull_mask`.
- **Navigation**: `NavigationRegion2D/3D.navigation_layers` is what a piece of ground is,
  `NavigationAgent2D/3D.navigation_layers` where an agent may find a path
  (`set_navigation_layer_value()`).
- **Avoidance**: `NavigationAgent2D/3D.avoidance_layers` (what I am) and `avoidance_mask` (whom I
  avoid), with `avoidance_enabled` on; `NavigationObstacle2D/3D.avoidance_layers` for obstacles;
  `avoidance_priority` says who gives way more.
- **Bits**: layer N is bit N minus 1, the value `1 << (N - 1)`; the inspector's hover says both
  ("Bit 1, value 2" is layer 2). `ROOM_LAYER` is that value, 2.
- **XOR flips, it does not clear**: `0xFFFFF ^ ROOM_LAYER` turns layer 2 off because `0xFFFFF`
  had it on. To take one layer out of whatever a mask holds, `mask & ~ROOM_LAYER`.
- **Line breaks**: GDScript carries a statement onto the next line only inside brackets or after
  a backslash, so the breaks after `.layers` and after `=` on the cards are the narrow video's
  wrapping; in a file each statement is one line. The break inside `absf(...)` is valid as shown.

A first small experiment, ten minutes in an empty 3D scene:

1. Name 3D physics layers 1 to 3 "player", "walls", "glass". A `CharacterBody3D` on layer 1 with
   mask 1, a wall (`StaticBody3D`) on layer 2, a pane of glass on layer 3.
2. Walk into the wall: the body passes. Tick "walls" in its mask: it stops.
3. Add a `RayCast3D` with only "walls" in its mask, pointing through the glass at the wall, and
   print `get_collider()`: the wall, not the glass.
4. Two boxes (`MeshInstance3D`); put one on render layer 2. Add a second, coloured
   `DirectionalLight3D` with `light_cull_mask = 0xFFFFF & ~2`: it lights only the other box.

On a real game, the Debugger's Monitors tab gives the physics process time before and after a
change, to compare with the video's 0.1 ms.

## Open questions

- What `from`, `reach`, `half` and `slack` are. By their use, `from` is the creature's offset
  from the keeper, `reach` the beam's length and `half` half the beam's angle; that is a guess.
- What the lantern's test returns near the edge of the beam (`off` above 0).
- How the room's nodes are found for the `layers` line.
- What the 0.1 ms label measures, and on which device.

## Timeline

- (0:00) seven kinds of layers in Project Settings > Layer Names
- (0:10) physics: layer and mask, the wall on layer 2
- (0:23) a ray has only a mask
- (0:30) naming the layers
- (0:35) render layers: cameras and lights
- (0:41) the room under the lighthouse, without and with
- (0:51) the code: the room's layer, the moon's cull mask
- (0:57) 0xFFFFF and the XOR
- (1:05) navigation layers
- (1:12) avoidance layers
- (1:16) a game with no collision shapes: the lantern's test
- (1:27) physics, 0.1 ms
- (1:30) the five-line summary
- (1:41) follow, and the beta
