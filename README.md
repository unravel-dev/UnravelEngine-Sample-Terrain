# Highland Valley

![Highland Valley](thumbnail.jpg)

A glacial valley two kilometres long between granite ridges: a lake in its southern basin, a branching stream bed on
its floor, a forest belt up its sides and snow on the high ground, ringed by an eight-kilometre range out to the
horizon. Everything on the ground is the engine's terrain: heightfields shaped by modifiers, painted with nine layers,
colliding with the physics and lit by the sun and global illumination. Grass and plants grow on it by rules, sway in
the wind and make way for what passes through them. Tour it, fly over it, walk through its grass, roll stone balls
down its meadows, change the wind, bring on the evening, pass the day, or fly the benchmark loop. A sample project for
[Unravel Engine](https://github.com/unravel-dev/UnravelEngine).

## Play

Clone this repository, or get it from the Samples page of the Unravel editor's start page, and open its folder in
the editor. Open `data/Scenes/Valley.spfb` and press Play.

| Action | Keyboard and mouse | Gamepad | Touch |
|---|---|---|---|
| Tour the valley | 1 | - | Tour button |
| Fly | 2; hold the right mouse button to look, WASD to move, Q / E down and up, Shift to hurry, the wheel for speed | - | Fly button |
| Walk on the ground | 3; hold the right mouse button to look, WASD to walk, Shift to run | - | Walk button |
| Roll stone balls ahead of you | 4 | - | Roll Balls button |
| Calm, a breeze or a storm | 5 | - | Wind button |
| The evening sun, or the sun back | 6 | - | Evening button |
| Next viewpoint | N | - | Next View button |
| Pass the day, or stop it | T | - | Pass Day button |
| The sun back where it was | R | - | Sun Back button, at evening |
| Run the benchmark | B | - | Benchmark button |

## What it shows

1. **Two terrains.** The valley is a 2048 m terrain at one sample a metre, 8 x 8 tiles of 256 quads; the range around
   it is an 8192 m terrain at 16 m a sample. The range's Terrain Hole cuts it away under the valley, and its heights
   run on from the valley's edge, so the two meet without a seam. A modifier placed under a terrain in the hierarchy
   shapes that terrain, wherever the two overlap.
2. **Modifiers.** Each terrain is a Terrain Heightmap modifier reading a 16-bit PNG, then a Terrain Paint modifier
   per layer reading an 8-bit weight image. The images are generated (see How it was built), so the terrain bakes from
   them like any terrain painted by hand.
3. **Nine layers.** Meadow, Alpine Grass, Grassy Rock, Dirt, Gravel, Shore Sand, Scree, Cliff and Snow, 1024 x 1024
   texture sets in the terrain's layer arrays. Layers meet by height (each colour texture's alpha), and steep slopes
   take their textures from the side instead of stretching.
4. **Tiling that does not show.** Each layer turns its textures by its own Rotation, so no two layers' repeats line
   up. The wide ground and rock layers Break Up Tiling (a second read at offsets that change across the ground) and
   repeat over more metres far away (Far Size and Far Distance: Cliff grows from 16 m to 112 m a repeat by 400 m), so
   mountainsides seen from kilometres away show rock, not a grid. The material also varies the ground's colour with
   two world-space noises.
5. **The material reads the paint.** A Terrain Layer Weight node reads where Shore Sand is painted, and the material
   darkens it and makes it glossier in a band two metres above the lake: wet sand at the waterline.
6. **Collision and the ground underfoot.** Walk mode keeps the camera on the ground a physics raycast finds, and the
   HUD names the layer under your feet with `TerrainComponent.TryGetLayer`.
7. **Level of detail and foliage.** The terrain draws a quadtree of patches, finer near the camera and coarser far
   away, morphing between levels so nothing pops. The 5231 trees, 2931 shrubs and 889 rocks are painted instances of
   the valley terrain's own Foliage component, not an entity each: thirteen Foliage Types beside their models in
   `data/Vegetation/`, and their placements in `data/Foliage/`. One component holds them and the plants its rules grow
   (9), so each type is drawn once. Each plant dithers from one of its five LOD levels into the next, and fades out
   once it is too small on screen to see (the type's Cull Screen Size): trees past about 1.8 km, shrubs and stones
   well before. Select the Valley terrain to paint or erase plants with the Scene view's foliage tool.
8. **The lake.** Its surface is the world's height 0. The water is see-through: clear in the shallows, so it meets
   the shore without an edge, and darker the more of it the view crosses. It bends the bed seen through it and
   reflects the valley and the sky: traced by the GI's reflections where GI is on, from a reflection probe over the
   lake where it is off. Twenty wind waves from 5 m down to 7 cm move on it, their slopes worked out exactly
   at every distance, with gusts drifting over it in patches. On the bed the light its ripples focus plays in lines
   (caustics), fading out a few metres down.
9. **Grass and plants by rules.** The valley terrain's own Foliage component grows its grass, ferns, saplings,
   shrubs, stones and fallen wood from 204 placement rules: each names a plant type, the painted layer it grows on,
   the slopes and heights it takes and how it gathers in clusters, so the plants follow the paint. Far away the grass
   thins out, the clumps that remain growing wider to cover the ground, and the trees turn into impostors, pictures
   of the tree baked from several directions. The range's own rules cover the outer mountains with forest.
10. **Wind.** The Wind entity blows over the valley in gusts: the grass and ferns sway and flutter, the trees' boughs
    move, and the clouds drift the way it blows. The Wind button steps it through calm, a breeze and a storm.
11. **Plants that make way.** Bodies lay the grass and ferns over about their base as they pass, those beside them
    leaning away, and the plants stand up again over the project's Interaction Recovery (3 s). Roll Balls sends five
    stone balls off from the ground you look at, or from the ground a few metres ahead when the view meets none
    nearby; walking, an unseen body at your feet parts the grass (look down to see it). The trunks and rocks stand
    in the balls' way: Plants Collide on the Foliage components makes the plants near moving bodies solid.
12. **The mountains' shadows.** The terrains cast the sun's shadow at any distance: a 2048 x 2048 map of the sun's
    shadow over both terrains (Terrain Sun Shadows) reaches past the shadow cascades, so a peak kilometres away shades
    the valley floor. Evening lowers the sun until the peaks' shadows reach across the valley. The terrain draws each
    patch at the coarsest level whose shape lies within two pixels of the full detail on screen (Terrain Pixel Error).
13. **Light.** A sun you can move through the day, volumetric clouds and height fog for distance.
14. **Benchmark.** B flies one loop of the tour from its first viewpoint and reports the average frame rate, the 1%
    low, the slowest frame and the frame count, on the HUD and in the log (`Benchmark: ...`).

## Screenshots

| | |
|---|---|
| ![The valley](docs/screenshots/01-valley.jpg) | ![The lake](docs/screenshots/02-lake.jpg) |
| ![The meadow](docs/screenshots/03-meadow.jpg) | ![A forest glade](docs/screenshots/04-forest-glade.jpg) |
| ![In the forest](docs/screenshots/05-forest.jpg) | ![Evening, from the north](docs/screenshots/06-evening.jpg) |
| ![From above the south end](docs/screenshots/07-from-above-the-south-end.jpg) | ![Stone balls in the meadow](docs/screenshots/08-stone-balls.jpg) |

## Project layout

| Path | What it holds |
|---|---|
| `data/Scenes/Valley.spfb` | The valley, the range, the lake, the plants, the camera and the HUD. |
| `data/Terrain/Layers/` | The nine layers' colour (height in alpha) and normal textures. |
| `data/Terrain/Shape/` | The heightmaps and paint weights of both terrains, read by their modifiers. |
| `data/Terrain/Valley Ground.mat` | The terrain material: Terrain Layers, colour varied by world-space noise, wet sand at the lake, caustics under it. |
| `data/Materials/Lake Water.mat` | The lake: see-through water, its waves in a Custom node (`dev/build/water.py`). |
| `data/Vegetation/` | Fir and pine trees, shrubs and rocks. |
| `data/Scripts/ValleyCamera.cs` | Tour, flight and walking. The tour's viewpoints are a text field on the Main Camera. |
| `data/Scripts/ValleyBenchmark.cs` | The benchmark loop and its result. |
| `data/Scripts/ValleyBalls.cs` | The stone balls Roll Balls sends off. |
| `data/Scripts/WindCycle.cs` | The wind's steps. |
| `data/Scripts/SunCycle.cs` | The sun through the day, and the evening. |
| `data/Prefabs/` | The stone ball and the walker's unseen body. |
| `data/Scripts/ValleyHud.cs`, `data/UI/valley_hud.*` | The HUD. |
| `dev/terrain/` | The landscape generator (`gen_terrain.py`, `erode.cpp`) and the layer textures' maker (`make_layers.py`). |
| `dev/build/` | Builders that make the scene over the editor's MCP server, each rerunnable on its own. |

## How it was built

`dev/terrain/gen_terrain.py` makes the landforms with gradient noise: a glacial valley's U profile, ridged ranges on
its sides, a massif in the north-west, the lake's basin and a stream bed. `erode.cpp` (built on first use with g++ or
clang++) then lets five million water droplets run down it, picking up sediment where they speed up and laying it
where they slow, and lets slopes steeper than a scree's settle. The droplets' paths and what they laid decide the
layers: gravel where the main streams run, earth in the gullies, scree under the cliffs, snow on high ground that faces
north. The same script places the plants by height, slope and patches of forest, and makes the range's heights from
the valley's edge outward. `dev/build/terrain.py`, `scene.py`, `vegetation.py` and `wire.py` build the scene in a
running editor (`UNRAVEL_MCP_PORT` names its MCP port); `vegetation.py --entities` places the plants the valley had
before it had foliage as one Model entity each, for comparisons; `shots.py` takes the screenshots of the views (the
stone balls are a capture in play). `wire.py` checks
the tour's path as the camera flies it and says how near the ground each stretch comes.

## Platforms

| Profile | Notes |
|---|---|
| Desktop | Windows or Linux, as the editor runs on. |
| Android | Graph materials cooked at Low material quality: the terrain's steep slopes read their textures from above only. |
| Web | The browser player, at Low material quality, as Android. |

Deploy from the editor's Deploy window with a profile from `profiles/`. The deploy ships the terrains baked: the
modifiers and the images only they read stay behind.

## Credits

Textures and models are CC0 from Poly Haven; every one is listed in [CREDITS.md](CREDITS.md). The heights, the paint
weights and where the plants stand are generated for this sample.

Code and all other content are under the MIT license in [LICENSE](LICENSE).
