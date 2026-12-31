# How Genesis visualization works

This walkthrough assumes you can read Python functions and lists. Start the viewer with the command in the [README](../README.md), click a cell, and keep the inspector open as you follow the code. File names below are relative to `src/aether/visualization/` unless a different path is shown.

## 1. Architecture and module responsibilities

The simulation owns the facts about a world. For example, a `ProtoCell` owns its physical position, diameter, health, and genome. The viewer decides where those values appear as pixels. A decorative animation can move a highlight without moving the cell or changing a save file.

| Module | Responsibility |
| --- | --- |
| `__main__.py` | Parses the preset, seed, configuration path and visual zoom limit, then calls `viewer.run`. |
| `viewer.py` | Owns the Pygame window, camera, input routing, overlay priority, and population revision. `draw` composes one frame. |
| `cell_projection.py` | Converts physical organism geometry to the screen. `CellProjection.pick` uses the same centre and radius as drawing. |
| `cell_layer.py` | Prepares an ordered list of visible cells for the current camera and population state. Groups compatible blits so multiple sprites can be sent to Pygame at once. |
| `organisms.py` | Translates inherited colour into RGB, generates ordinary sprites, draws internal detail, and manages a pixel-byte-bounded sprite cache. |
| `large_cells.py` | Evaluates oversized cells in small tiles of the visible viewport. |
| `cell_inspector.py` | Lays out the individual inspector and microscope. Both consume the selected `ProtoCell` and use the shared organism renderer. |
| `dashboard.py` | Shows population summaries, owns dashboard interaction, and draws genetic distributions. |
| `genetic_views.py` | Maps existing genes into categories and computes histogram and circular statistics. |
| `cell_colours.py` | Handles diagnostic map colours. A physiological scale uses current living cells, and a gene scale uses the domain 0 to 1. |
| `ui_text.py` | Measures and fits a line of text to a pixel rectangle. |
| `palette.py` and `rivers.py` | Convert environmental fields to display colours and draw existing river links. These modules visualize engine results. |

Display-only regression tests live in `tests/test_genesis_visualization.py` and `tests/test_genesis_audit.py`. The repeatable native benchmark is `scripts/benchmark_organisms.py`. The README lists controls, the milestone guide records decisions and results, and the progress document records audit verification.

## 2. The application rendering pipeline

```mermaid
flowchart LR
    A[Pygame input and elapsed time] --> B[Viewer.handle_event]
    A --> C[Viewer.advance]
    B --> D[Viewer.draw]
    C --> D
    D --> E[Terrain and projected organisms]
    E --> F[Sidebar controls]
    F --> G[Active overlay]
    G --> H[Display flip]
```

`run` polls events, passes real elapsed seconds to `advance`, and decides whether to redraw. A paused viewer redraws on an event or an observed population change. `draw_map` first paints the map backdrop. It clips map drawing to `map_area`, draws the terrain texture, then organism sprites and selection markers. `draw` removes that clip for the surrounding interface and draws the active overlay last. `pygame.display.flip()` presents the finished frame to the window.

## 3. World-to-screen coordinates

The world has physical units and the `pygame.Rect` has pixel units. Their dimensions can vary independently. `CellProjection.__init__` computes `sx = rect.width / space.width` and `sy = rect.height / space.height`. `center` then uses:

```text
screen_x = round(rect.left + cell.x × sx)
screen_y = round(rect.top  + cell.y × sy)
```

Suppose a 512 × 256 SU world occupies a 768 × 384 pixel rectangle starting at `(20, 50)`. Each axis scales by 1.5. A cell at `(100, 40)` appears at `(170, 110)`. The display radius is the greater of the projected physical radius and a zoom-dependent visual minimum. That minimum keeps tiny cells clickable. It does not enter the simulation’s geometry or alter `ProtoCell.diameter`.

## 4. Screen-to-world coordinates and the environmental grid

Reverse the transform to recover a world point: `world_x = (screen_x − rect.left) / sx`, and similarly for `y`. The previous example gives `(170 − 20) / 1.5 = 100` SU. `Viewer.select` does a related conversion directly into the raster’s row and column for a terrain click.

An organism click is different. `Viewer.select_cell` first picks the object, then calls `Space.grid_index` on the **cell’s position**. A click on the rim can lie over a neighbouring raster cell. The sidebar and the Local environment tab still read the grid cell containing the organism centre. `CellInspector.rows` uses that same mapping.

## 5. Nearest-organism selection and squared distance

`CellProjection.pick` ignores dead cells and tests a horizontal bound before the full circular test. For a candidate centre `(cx, cy)` it computes:

```python
dx, dy = mouse_x - cx, mouse_y - cy
distance_squared = dx * dx + dy * dy
hit = distance_squared <= (radius + 2) ** 2
```

With `(dx, dy) = (3, 4)`, `distance_squared = 9 + 16 = 25`. If the hit radius is 5, 25 equals `5²` and the click qualifies. Taking square roots would produce the same ordering, because square root is increasing for nonnegative numbers. Comparing the squares saves a calculation. The `(distance_squared, cell_id)` tuple gives a deterministic tie breaker when centres overlap. `Viewer.select_cell` also checks organism visibility before searching.

## 6. Cursor-anchored zoom

`Viewer.zoom_at` scales zoom by `1.2 ** steps` and clamps it to the configured range. Consider a cursor offset `m` in pixels from the viewport centre. Inverting the camera transform gives the world offset under it as `m / scale − pan`. To preserve that world point when scale changes from `old` to `new`, set:

```text
new_pan = old_pan + m × (1/new_scale − 1/old_scale)
```

For a cursor 60 pixels right of centre and a scale change from 2 to 3 px/SU, the pan changes by `60 × (1/3 − 1/2) = −10 SU`. The same point stays under the mouse. `clamp_pan` can override that anchor at map edges to keep the viewport within its available terrain.

## 7. Viewport clipping and culling

Clipping decides **which pixels a draw may write**. `screen.set_clip(viewer.map_area)` blocks drawing into the sidebar. Culling decides **whether to issue a draw at all**. `CellLayer._visible` checks a conservative rectangular bound around each projected body, including its halo. Cells outside that bound never need a colour lookup or sprite.

For the terrain, `Viewer.blit_map` intersects the screen rectangle with the viewport, converts that intersection into a crop of the source texture, and scales the crop. A 16× map does not require a 16× whole-world buffer. At high zoom `rivers.draw_projected_rivers` draws visible D8 links directly between projected vertices with rounded caps. Lake and coast textures still depend on the source grid. Visual interpolation creates intermediate pixels, and does not add environmental samples.

## 8. RGB, HSV and transparency

An RGB triplet stores red, green, and blue intensity. HSV describes colour in terms of hue around a wheel, saturation, and brightness. At full saturation and brightness, hue 0 is red, 1/3 is green, and 2/3 is blue. Hue 1 wraps to hue 0. `cell_colour` and `_pigment` use `colorsys.hsv_to_rgb`, then convert the normalized channels to 0–255. The existing health dimming scales brightness while retaining the inherited hue.

Alpha is the opacity of a foreground pixel. With normalized opacity `a`, basic blending is `output = a × foreground + (1 − a) × background`. A foreground red channel of 220 over background red of 20 gives 70 at opacity 0.25. The glow uses low alpha so the terrain or observation grid remains visible beneath it. Translucent cytoplasm and more opaque membrane highlights give the image depth.

## 9. Sprite construction, antialiasing and supersampling

A sprite is a reusable image for an object. `sprite_for` selects a tiny glyph or calls `_anatomy` to paint the halo, cytoplasm shading, and membrane on an RGBA surface. The high-detail anatomy leaves room for internal features drawn using live values. Then `sprite_blit` offsets the surface by half its side so its centre lands on the projected point.

Aliasing appears when a curve crosses a coarse pixel grid and produces stair steps. Supersampling paints at a higher resolution and downsamples to the desired display size. For example, at 2× a display pixel combines contributions from nearby pixels in the high-resolution image. Edges receive partial alpha instead of switching abruptly between opaque and transparent. `pygame.transform.smoothscale` performs the reduction. `_anatomy` lowers its sample factor when a temporary surface approaches the 768-pixel side limit.

### Oversized bodies

Extreme physical extents can legitimately put the membrane thousands of pixels from the centre. Allocating a complete circle would make memory grow as the square of the radius, including parts invisible behind the viewport. Above radius 256, `draw_organism` calls `large_cells.draw_large_cell`. That path visits only the visible intersection, in tiles no larger than 128 × 128 pixels. It evaluates the distance from each tile pixel to the actual centre, uses that distance for the body and membrane coverage, and retains the true radius for selection. The tiled path uses a simplified core and does not cache a giant texture. It keeps memory bounded, although many full-viewport organisms still require substantial pixel work.

## 10. Deterministic details and animation

`_core_geometry` uses cell ID, orientation, and pigment hue to place the decorative core. `_internal_details` creates angular variation with a fixed increment and a sine term driven by phase. The same values produce the same picture. The visual code never samples or advances a simulation RNG. Nutrients and waste can change the number of visible decorative particles. These are visual encodings of existing values.

`Viewer.cell_phase` reads the simulation tick plus fractional scheduler credit. At higher frame rates the viewer samples that timeline more often. It does not advance the phase once for every rendered frame. While paused, both values remain fixed. Single-step advances one tick, and `A` chooses a fixed visual phase. Understanding which clock drives a sequenced effect matters whenever playback speed and frame rate can differ.

## 11. Caches, complexity and invalidation

An LRU cache discards the **least recently used** entry when full. `sprite_for` stores sprites under `(radius, RGB, high detail)` and moves hits to the end of an `OrderedDict`. It evicts the oldest entry when the pixel-byte budget or entry count would be exceeded. Pixel storage is measured as surface pitch times height, which accounts for row stride. The exact inherited colour is part of the key. The renderer avoids colour quantization as a performance shortcut.

Even when texture lookups all hit, computing projection, clipping and blit tuples for 10,000 organisms every frame still costs time. `CellLayer.prepare` reuses those results for one stable camera and population key. It sends compatible operations through `Surface.blits` while preserving draw order with animated or oversized cells. Texture retention is charged separately for prepared draw operations. A camera change or a published population change rebuilds that list. This shifts work to the first frame after a change, so warm-frame timings and rebuild timings answer different questions.

`Viewer.population_key` observes replacement revision, environment identity, simulation tick, and current population count. Assigning `viewer.cells = replacement` advances the revision and drops the old selection. Regeneration uses that same path. An integration loading a snapshot can likewise replace the population through the setter. Code that mutates an existing list or `ProtoCell` fields must call `viewer.notify_population_changed()` **once after its batch and before drawing**. This is especially important while paused or for a same-length replacement. The contract avoids scanning every cell to detect changes. The live inspector itself reads the selected object directly.

## 12. Population statistics, mean and standard deviation

`calculate_population_stats` samples current cells. Counts and age and generation summaries use all retained cells. The physiology means use living cells only. For example, a retained dead cell with energy 100 contributes to the retained population count, while two living cells with energies 20 and 40 give a living mean of `(20 + 40) / 2 = 30`.

For measurements `x₁, …, xₙ`, the mean is their sum divided by `n`. Population standard deviation is `sqrt(sum((xᵢ − mean)²) / n)`. For 20 and 40 the two deviations are −10 and +10, giving a standard deviation of 10. Empty samples do not have a mean or deviation and render an em dash. `PopulationDashboard.update_data` retains summaries and histograms until the key changes. `build_colour_scale` uses living minima and maxima for diagnostic attributes and uses the midpoint colour for uniform values.

## 13. Histograms and circular hue

`gene_distribution` uses `numpy.histogram` to count values in 20 equal bins from 0 to 1. With 4 bins instead, the intervals would start at 0, 0.25, 0.50, and 0.75. A value 0.63 lands in the third column. NumPy includes the endpoint 1 in the final bin. `PopulationDashboard._draw_distribution` scales bar height by the largest bin count. The plotted marker comes from the corresponding field in the ancestral `G0` genome. `hue_bin_colours` changes the paint used for hue bars, leaving the bin counts and the marker position unchanged.

Hue is circular. An ordinary average puts 0.99 and 0.01 at 0.50, even though both are close to red. Convert each hue `h` to a unit vector at angle `2πh` and average the vectors. `gene_distribution` uses the direction of the result for the circular mean and its length `R` for circular spread: `sqrt(−2 ln R) / (2π)`. For 0.99 and 0.01 the vectors point just to either side of zero, so the mean direction is near 0. Opposite vectors can cancel, making the mean and circular deviation unavailable. Histogram minima and maxima are the original numeric positions on the 0–1 axis.

## 14. Input propagation and overlays

```mermaid
flowchart TD
    A[Viewer.handle_event] --> B{Global window event?}
    B -->|Yes| C[Handle close resize or fullscreen]
    B -->|No| D{Modal editor dashboard or microscope?}
    D -->|Yes| E[Modal consumes input]
    D -->|No| F{Pointer in ordinary inspector?}
    F -->|Yes| G[Inspector handles or consumes pointer]
    F -->|No| H[Map or sidebar action]
```

Propagation means passing an event to the next handler when it was not consumed. Modal handling stops a dashboard click from changing terrain behind it. The ordinary inspector only intercepts the pointer inside its rectangle, so the user can still select another cell elsewhere. Escape dismisses the active overlay or selection before terminating the application. Resize and close remain available in modals.

## 15. Inspector, microscope and text fitting

`CellInspector.layout` returns rectangles for the header, observation stage, tabs and scrollable data area. Drawing and hit-testing share these rectangles. The microscope arranges the same stage and statistics side by side. `CellInspector._draw_stage` calls `draw_organism` with the **selected live object**, uses the rendering clock for decorative motion, and labels the ratio of its preview radius to the map glyph radius. Tab changes update content in the scrolled region, while the preview remains in its own fixed region.

`Viewer.panel_slot_text` and `Viewer.button` give text a rectangle in pixels. `fit_line` calls `font.size` before placement, trying smaller sizes if a font's measured width or height exceeds the slot. The viewer caches resized fonts for the current window. A fallback font can have quite different widths at the same point size, especially for a long numeric summary. A shorter string with an ellipsis is reserved for labels that still exceed the slot. Measuring both dimensions protects neighboring rows as well as the sidebar's edge.

## 16. Benchmarking and automated verification

The benchmark seeds the same synthetic positions and genomes at each population size. It draws at the same window size and zoom values and uses `perf_counter()`. The median is the middle of the sorted timings. The p95 here is the nearest-rank estimate on a small sample, so it reflects slow frames and is more variable than the median. The script separately reports a first-frame preparation time, warm draw times, Python allocation peaks, sprite pixel bytes, and cache counts. `tracemalloc` covers traced Python allocations and does not measure SDL surface memory. A microbenchmark describes one stage of rendering, so a full-frame test is kept separate.

The original viewer tests still inspect sidebar text bounds on multiple resolutions. The audit's fallback-font tests exercise the same geometry with deliberately larger font metrics. Extreme-world tests intercept Pygame surface and buffer requests before allocation and verify that selection follows the full projected radius. Other tests exercise real save/load replacement, paused health changes, hue wraparound, and cache invalidation. Native screenshots check visual relationships such as clipped buttons, pigment contrast, and histogram readability that unit tests cannot judge on their own.
