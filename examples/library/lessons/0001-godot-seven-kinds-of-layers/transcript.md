# Transcript: Godot's 7 kinds of layers: what each one really does

- Source: https://www.youtube.com/watch?v=0-V2s3Kt92Q
- Author: Kite Harbor
- Duration: 1:48
- Language: en (Whisper large-v3, detected with p=1.0)
- Speech recognised by a machine: names, numbers and code words may be misheard; the frames are the better source for code. A line marked (?) is likely not speech.

## Description under the video

Godot has seven kinds of layers. Layer is what I am, mask is what I look for; render, navigation and avoidance work the same way. Plus the one-line trick that keeps the moonlight out of a room in our opening film. Wispkeeper beta: Discord link in profile. #godotengine #gamedev

Kite Harbor Games: an independent mobile game studio.
Join the Wispkeeper test on Discord: https://discord.gg/rGzV62bWPu
https://kiteharborgames.com

## Speech

[0:00] Godot has seven kinds of layers. Here is what each one really does.
[0:05] I make my games in Godot alone, and these layers confused me too.
[0:10] Physics first. The layer is where an object is. The mask is what it looks for. The wall is on
[0:17] layer two. Without two in the player's mask, he walks right through it. Ticket, and he stops.
[0:23] A ray has no layer at all, only a mask. Mine skips the glass and hits only walls.
[0:30] Name them in project settings, and the grid says walls instead of layer 2.
[0:35] Rendering has 20 layers. They decide which cameras and which lights see a mesh.
[0:41] In my game's opening film, the Keeper's Room sits under the lighthouse,
[0:46] seen through an open door. The moonlight outside would light it too.
[0:51] So the room went on its own layer, and the moon lights every layer but that one.
[0:57] 5 Fs and Hex make 20 1s in binary. All 20 render layers.
[1:02] The XOR switches one off. Navigation layers say where an agent may walk,
[1:09] a boat on water, a hero on land. Avoidance layers say who steps aside for whom.
[1:16] And the funny part? My game has no collision shapes and no raycasts at all.
[1:21] A creature is in the lantern's light when it is close enough and inside the beam's angle.
[1:27] Physics takes a tenth of a millisecond of my frame.
[1:30] So, layer, what I am.
[1:33] Mask, what I look for.
[1:34] Render, who sees me.
[1:36] Navigation, where I go.
[1:38] Avoidance, whom I dodge.
[1:41] Follow for more Godot.
[1:43] Join the Wispkeeper beta.
[1:45] The Discord link is in our profile.
