# Visualization

The `visualization` package provides AETHER's interactive Pygame environment viewer. It turns the numerical fields produced by `aether.environment` into map layers, legends, an inspection panel, and controls for exploring and advancing a world. Rendering is kept separate from the environment-generation and simulation code.

## Launching the viewer

From the repository root, after installing the project and its dependencies:

```powershell
python -m aether.visualization
```

Start from a bundled preset or a TOML configuration:

```powershell
python -m aether.visualization --preset tropical
python -m aether.visualization --config configs/default.toml
python -m aether.visualization --preset mountainous --seed 123
```

The command-line interface is implemented in `__main__.py`. `--config` and `--preset` are mutually exclusive; `--seed` optionally overrides the selected configuration's seed. With neither option, the viewer uses `WorldConfig()` defaults.

## Viewer layout and layers

`Viewer` in `viewer.py` owns the Pygame window, generated `World`, `Environment`, camera state, current layer, and interaction loop. The map occupies the main area; the side panel contains layer selection, a legend, world statistics, a location inspector, simulation controls, and world-generation controls.

| Group | Available views |
| --- | --- |
| **Geography** | Terrain, Elevation, Slope, Water, Flow, Watersheds, Soil moisture, Lake depth |
| **Climate** | Temperature, Rainfall, Wind, Sunlight, Humidity, Evaporation |
| **Habitat** | Biomes, Soil fertility, Nutrients, Productivity, Soil moisture, Waste |

`palette.py` defines `ViewMode`, color ramps, and `map_pixels`, which converts world fields into an RGB NumPy array. Some layers use current `Environment` values when available (for example, dynamic moisture, nutrients, weather, and productivity); static climate and geography layers come from the generated `World`.

## Interaction controls

| Input | Action |
| --- | --- |
| `1`–`8` | Select one of the eight Geography views. |
| `Tab` | Cycle Geography, Climate, and Habitat groups. |
| Click a layer button | Select that map layer. |
| Left-click the map | Select a grid location and show its details in the side panel. |
| Mouse wheel over the map | Zoom around the pointer. |
| Right- or middle-button drag | Pan the map. |
| `Home` | Reset zoom and pan. |
| `R` / **New seed** | Generate a new world using a new seed. |
| `G` / **Configure** | Open the world editor. |
| `Space` / **Play** or **Pause** | Toggle simulation playback. |
| `.` / **Step** | Advance one fixed simulation tick and remain paused. |
| `-` / `+` | Decrease or increase simulation speed. |
| `C` | Toggle the proto-cell overlay. |
| `F11` | Toggle fullscreen. |
| `Esc` | Close the editor or quit the viewer. |

The location inspector changes with the active group. Geography reports surface type, elevation, conditioned drainage elevation, slope, moisture, accumulated runoff, watershed, downstream destination, and lake depth where relevant. Climate reports current temperature, rainfall, evaporation, humidity, sunlight, and wind. Habitat reports biome, moisture, retention, fertility, productivity, and nutrient stock/capacity.

## World editor

`world_editor.py` implements the in-app configuration overlay. It offers the six bundled presets and editable fields for seed, width, height, and sea level. Applying the editor validates the entered values, updates the configuration, regenerates the world, and resets the map camera. The in-app editor limits width and height to 2–1024 cells; the underlying `WorldConfig` has a minimum of 2 but does not impose that same editor-specific upper bound.

## Rendering helpers

| Module | Responsibility |
| --- | --- |
| `viewer.py` | Pygame application, layout, input handling, map drawing, location inspector, and simulation controls. |
| `palette.py` | `ViewMode`, color ramps, field-to-pixel conversion, and wind scale. |
| `rivers.py` | Draws connected river segments and lake outlets over the terrain and water map textures. |
| `world_editor.py` | Preset selection and editing of basic world-generation settings. |
| `theme.py` | Shared RGB colors for viewer panels and controls. |
| `__main__.py` | Parses launch arguments and starts the viewer. |

The river renderer uses the hydrology downstream graph and flow accumulation to draw connected channel strokes. Wind view adds directional indicators over the map. The viewer refreshes dynamic layers periodically as the simulation advances, rather than rebuilding every map texture on every frame.

## Cell overlay scope

The viewer calls `Environment.founded` and displays living cells at their current positions. Press `C` for visibility. Select a cell and press `F` to follow, or `T` for a bounded trail. Both actions affect only the display. The Physiology tab shows measured rates from the latest biological substep. See the [biology guide](../../../docs/GENESIS_BIOLOGY_LEARNING_GUIDE.md).

## Architecture boundary

The viewer consumes `World`, `Environment`, and organism population data. It should not own environmental rules or mutate the underlying model to produce visual effects. Numerical generation and simulation belong in `aether.environment`; cell state and population initialization belong in `aether.organisms`; this package is responsible for presenting those results and forwarding user actions to the appropriate model APIs.
