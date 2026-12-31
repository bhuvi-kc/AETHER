"""Interactive Pygame geography viewer."""

from collections import deque
from dataclasses import replace
from random import randrange
from time import perf_counter

import numpy as np
import pygame

from aether.environment.biomes import BIOME_NAMES
from aether.environment.config import WorldConfig
from aether.environment.simulation import Environment
from aether.organisms.cell import ProtoCell

from .cell_colours import COLOUR_MODES, RAMP, build_colour_scale
from .cell_inspector import CellInspector
from .cell_layer import CellLayer
from .cell_projection import CellProjection
from .dashboard import PopulationDashboard
from .palette import (BIOME_COLORS, DYNAMIC_MODES, ENVIRONMENT_RAMPS, ELEVATION_COLORS, LAKE_MODES,
                      FLOW_COLORS, LAKE_COLOR, LAKE_COLORS, MOISTURE_COLORS,
                      OCEAN_COLOR, RIVER_COLOR, SLOPE_COLORS, TERRAIN_RIVER_COLOR, ViewMode, map_pixels, wind_scale)
from .rivers import draw_projected_rivers, draw_rivers, river_segments
from .theme import ACCENT, BACKGROUND, BORDER, PANEL, SECONDARY, TEXT
from .ui_text import fit_line
from .world_editor import WorldEditor
from .organisms import cell_colour


WINDOW_SIZE = (1080, 700)
LAYERS = {
    "Geography": tuple(ViewMode)[:8],
    "Climate": (ViewMode.TEMPERATURE, ViewMode.RAINFALL, ViewMode.WIND, ViewMode.SUNLIGHT,
                ViewMode.HUMIDITY, ViewMode.EVAPORATION),
    "Habitat": (ViewMode.BIOME, ViewMode.FERTILITY, ViewMode.NUTRIENTS, ViewMode.PRODUCTIVITY,
                ViewMode.MOISTURE, ViewMode.WASTE),
}


class Viewer:
    def __init__(self, screen: pygame.Surface, config: WorldConfig, max_zoom: float = 16) -> None:
        self.screen = screen
        self.config = config
        self.show_cells = True
        self.animate_cells = True
        self.show_trail = False
        self.trail = deque(maxlen=48)
        self.max_zoom = max_zoom
        self.dashboard_open = False
        self.dashboard = PopulationDashboard()
        self.microscope_open = False
        self.inspector = CellInspector()
        self.population_revision = 0
        self.cell_layer = CellLayer()
        self.colour_mode = 0
        self._colour_key = None
        self._colour_scale = None
        self._scrim = None
        self.selected_cell = None
        self._selection_key = None
        self.mode = ViewMode.TERRAIN
        self.group = "Geography"
        self.last_modes = {group: modes[0] for group, modes in LAYERS.items()}
        self.world_editor = None
        self.frame_rate = 0.0
        self.tick_ms = 0.0
        self.refresh_delay = 0.0
        self.fullscreen = False
        self.windowed_size = screen.get_size()
        self.layout_size = None
        self.font_sizes = None
        self._ui_fonts = {}
        self.update_layout()
        self.drag_button = None
        self.reset_view()
        self.generate()

    def update_layout(self) -> None:
        width, height = self.screen.get_size()
        if self.layout_size == (width, height):
            return
        self.layout_size = width, height
        self.ui_scale = min(1.25, width / 760, height / 700)
        px = self.ui_px
        margin, top = px(20), px(72)
        panel_width = px(320)
        content_height = max(1, height - top - margin)
        self.panel_area = pygame.Rect(width - margin - panel_width, top, panel_width, content_height)
        self.map_area = pygame.Rect(margin, top, max(1, self.panel_area.left - 2 * margin), content_height)

        self.panel_x = self.panel_area.x + px(18)
        inner_width = panel_width - 2 * px(18)
        button_width = (inner_width - px(7)) // 2
        self.layer_buttons = {
            group: {mode: pygame.Rect(self.panel_x + (index % 2) * (button_width + px(7)),
                                      top + px(68 + (index // 2) * 26), button_width, px(23))
                    for index, mode in enumerate(modes)}
            for group, modes in LAYERS.items()
        }
        self.tab_buttons = {tab: pygame.Rect(self.panel_x + px(x), top + px(35), px(w), px(25))
                            for tab, x, w in (("Geography", 0, 100), ("Climate", 105, 87), ("Habitat", 197, 87))}
        self.sim_buttons = {action: pygame.Rect(self.panel_x + px(x), top + px(480), px(w), px(25))
                            for action, x, w in (("play", 0, 83), ("step", 89, 65), ("slower", 166, 36),
                                                 ("faster", 248, 36))}
        self.regenerate_button = pygame.Rect(self.panel_x, self.panel_area.bottom - px(38), button_width, px(27))
        self.world_button = self.regenerate_button.move(button_width + px(7), 0)
        font_sizes = tuple(max(1, px(size)) for size in (30, 15, 17))
        if font_sizes != self.font_sizes:
            self.title_font = self.ui_font(font_sizes[0], True)
            self.label_font = self.ui_font(font_sizes[1], True)
            self.body_font = self.ui_font(font_sizes[2], False)
            self.heading_font = self.ui_font(max(1, px(22)), True)
            self.font_sizes = font_sizes

    def ui_font(self, size: int, bold: bool) -> pygame.font.Font:
        key = size, bold
        if key not in self._ui_fonts:
            self._ui_fonts[key] = pygame.font.SysFont("segoeui,dejavusans,arial", size, bold=bold)
        return self._ui_fonts[key]

    @property
    def cells(self) -> list[ProtoCell]:
        return self.environment.population

    @cells.setter
    def cells(self, cells: list[ProtoCell]) -> None:
        self.environment.population = cells
        self.follow = False
        self.trail.clear()
        self.selected_cell = None
        self.microscope_open = False
        self.inspector.reset()
        self.notify_population_changed()

    def notify_population_changed(self) -> None:
        """Publish a mutation batch before the next render, including while paused."""
        self.population_revision += 1

    @property
    def population_key(self) -> tuple[int, int, int, int]:
        return self.population_revision, id(self.environment), self.environment.tick, len(self.cells)

    @property
    def cell_phase(self) -> float:
        return self.environment.tick + self.environment._credit if self.animate_cells else 0.0

    def cell_projection(self, rect: pygame.Rect | None = None) -> CellProjection:
        return CellProjection(self.map_rect() if rect is None else rect, self.space, self.zoom)

    def toggle_microscope(self) -> None:
        if self.selected_cell is not None and self.world_editor is None:
            self.microscope_open = not self.microscope_open
            self.dashboard_open = False
            self.drag_button = None

    def dismiss_observation(self) -> None:
        if self.microscope_open:
            self.microscope_open = False
        else:
            self.selected_cell = None
            self.selected = None
            self.follow = False
            self.trail.clear()

    def validate_selection(self) -> None:
        if self.selected_cell is None:
            return
        key = self.population_key, id(self.selected_cell), self.show_cells
        if key == self._selection_key:
            return
        self._selection_key = key
        if not self.show_cells or not any(cell is self.selected_cell for cell in self.cells):
            self.selected_cell = None
            self.selected = None
            self.microscope_open = False
            self.follow = False
            self.trail.clear()
            self.inspector.reset()

    def ui_px(self, value: int) -> int:
        return round(value * self.ui_scale)

    @property
    def mode_buttons(self) -> dict:
        return self.layer_buttons[self.group]

    def toggle_fullscreen(self) -> None:
        if self.fullscreen:
            self.screen = pygame.display.set_mode(self.windowed_size, pygame.RESIZABLE)
        else:
            self.windowed_size = self.screen.get_size()
            self.screen = pygame.display.set_mode((0, 0), pygame.FULLSCREEN)
        self.fullscreen = not self.fullscreen
        self.drag_button = None
        self.update_layout()

    def reset_view(self) -> None:
        self.follow = False
        self.zoom = 1.0
        self.pan = pygame.Vector2()

    def generate(self) -> None:
        self.attach_environment(Environment.founded(self.config))

    def attach_environment(self, environment: Environment) -> None:
        """Install a newly generated or restored simulation and invalidate display caches."""
        self.environment = environment
        self.config = environment.config
        self.world = environment.world
        self.space = self.world.space
        self.cells = environment.population
        self.clamp_pan()
        terrain, water = self.world.terrain, self.world.hydrology
        self.mean_elevation = terrain.elevation.mean()
        self.peak_slope = terrain.slope.max()
        self.ocean_share = water.ocean.mean()
        self.water_summary_revision = -1
        self.update_water_summary()
        self.peak_flow = water.accumulation.max(where=~water.ocean, initial=0)
        self.flow_unit = "cells" if self.config.climate.runoff_mode == "uniform" else "equiv."
        self.selected = None
        self.selected_cell = None
        self.dashboard_open = False
        self.tick_ms = 0.0
        self.set_mode(self.mode)

    def regenerate(self) -> None:
        seed = (self.config.seed + randrange(1, 2**32)) % 2**32
        self.config = replace(self.config, seed=seed)
        self.generate()

    def set_mode(self, mode: ViewMode) -> None:
        if mode not in LAYERS[self.group]:
            self.group = next(group for group, modes in LAYERS.items() if mode in modes)
        self.mode = mode
        self.last_modes[self.group] = mode
        self.refresh_map()

    def refresh_map(self) -> None:
        mode = self.mode
        pixels = map_pixels(self.world, self.config.sea_level, mode, self.environment)
        # Pygame surfarrays are indexed [x, y, channel].
        self.map_image = pygame.surfarray.make_surface(pixels.swapaxes(0, 1)).convert()
        self.base_map_image = self.map_image
        self.channels = None
        if mode in (ViewMode.TERRAIN, ViewMode.WATER):
            detail = 3
            size = self.config.width * detail, self.config.height * detail
            self.map_image = pygame.transform.smoothscale(self.map_image, size)
            self.channel_colour = TERRAIN_RIVER_COLOR if mode is ViewMode.TERRAIN else RIVER_COLOR
            water = self.environment.surface_water()
            self.channels = river_segments(water, water.channel_threshold)
            draw_rivers(self.map_image, water, water.channel_threshold, detail, self.channel_colour, segments=self.channels)
        self.scaled_map = self.map_image
        self.scale_key = None
        self.map_tick = self.environment.tick
        self.map_lake_revision = self.environment.lake_revision
        self.refresh_delay = 0.16

    def select_group(self, group: str) -> None:
        self.group = group
        self.set_mode(self.last_modes[group])

    def update_water_summary(self) -> None:
        revision = self.environment.lake_revision
        if revision == self.water_summary_revision:
            return
        water = self.environment.surface_water()
        wet = water.lake_id > 0
        self.lake_share = wet.mean()
        self.lake_count = int(np.unique(water.lake_id[wet]).size)
        self.river_count = np.count_nonzero(water.river)
        self.peak_depth = water.lake_depth.max()
        self.water_summary_revision = revision

    def advance(self, seconds: float) -> None:
        if self.world_editor is not None:
            return
        start = perf_counter()
        steps = self.environment.advance(seconds)
        if steps:
            self.tick_ms = (perf_counter() - start) * 1000 / steps
            self.track_selection()
        self.refresh_delay -= seconds
        field_changed = self.mode in DYNAMIC_MODES and self.map_tick != self.environment.tick
        lake_map_changed = self.mode in LAKE_MODES and self.map_lake_revision != self.environment.lake_revision
        self.update_water_summary()
        if self.refresh_delay <= 0 and (field_changed or lake_map_changed):
            self.refresh_map()

    def simulation_action(self, action: str) -> None:
        if action == "play":
            self.environment.paused = not self.environment.paused
        elif action == "step":
            self.environment.paused = True
            start = perf_counter()
            self.environment.step()
            self.track_selection()
            self.tick_ms = (perf_counter() - start) * 1000
            self.update_water_summary()
            lake_map_changed = self.mode in LAKE_MODES and self.map_lake_revision != self.environment.lake_revision
            if self.mode in DYNAMIC_MODES or lake_map_changed:
                self.refresh_map()
        elif action == "slower":
            self.environment.speed = max(0.25, self.environment.speed / 2)
        elif action == "faster":
            self.environment.speed = min(8, self.environment.speed * 2)

    def open_editor(self) -> None:
        self.drag_button = None
        self.dashboard_open = False
        self.microscope_open = False
        self.world_editor = WorldEditor(self.config)
        pygame.key.start_text_input()

    def close_editor(self) -> None:
        pygame.key.stop_text_input()
        self.world_editor = None

    def map_scale(self) -> float:
        return self.zoom * min(self.map_area.width / self.space.width,
                               self.map_area.height / self.space.height)

    def map_rect(self) -> pygame.Rect:
        width, height = self.space.width, self.space.height
        scale = self.map_scale()
        rect = pygame.Rect(0, 0, max(1, round(width * scale)), max(1, round(height * scale)))
        # Store the camera offset in physical units so it survives viewport changes.
        center = pygame.Vector2(self.map_area.center) + self.pan * scale
        rect.center = (round(center.x), round(center.y))
        return rect

    def select(self, position: tuple[int, int]) -> None:
        
        rect = self.map_rect()
        self.selected = None
        if self.map_area.collidepoint(position) and rect.collidepoint(position):
            x = (position[0] - rect.left) * self.config.width // rect.width
            y = (position[1] - rect.top) * self.config.height // rect.height
            self.selected = x, y

    
    def select_cell(self, position: tuple[int, int]) -> None:
        cell = None
        if self.show_cells and self.map_area.collidepoint(position):
            cell = self.cell_projection().pick(self.cells, position)
        if cell is not self.selected_cell:
            self.inspector.reset()
            self.trail.clear()
        self.selected_cell = cell
        if cell is None:
            self.follow = False
        if cell is not None:
            y, x = self.space.grid_index(*cell.position, self.world.terrain.elevation.shape)
            self.selected = (x, y)
        else:
            self.select(position)

    def track_selection(self) -> None:
        cell = self.selected_cell
        if cell is None:
            return
        y, x = self.space.grid_index(*cell.position, self.world.terrain.elevation.shape)
        self.selected = (x, y)
        if self.show_trail and (not self.trail or self.trail[-1] != cell.position):
            self.trail.append(cell.position)
        if self.follow:
            # Centre in the unobscured portion of the map, clamped to the world.
            offset = self.inspector.layout(self).panel.width / (2 * self.map_scale())
            self.pan.update(self.space.width / 2 - cell.x - offset, self.space.height / 2 - cell.y)
            self.clamp_pan()

    def zoom_at(self, position: tuple[int, int], steps: int) -> None:
        previous_scale = self.map_scale()
        self.zoom = max(1.0, min(self.max_zoom, self.zoom * 1.2**steps))
        cursor_offset = pygame.Vector2(position) - self.map_area.center
        self.pan += cursor_offset * (1 / self.map_scale() - 1 / previous_scale)
        self.clamp_pan()

    def clamp_pan(self) -> None:
        scale = self.map_scale()
        for axis, extent, viewport in (("x", self.space.width, self.map_area.width),
                                       ("y", self.space.height, self.map_area.height)):
            maximum = max(0.0, (extent - viewport / scale) / 2)
            setattr(self.pan, axis, max(-maximum, min(maximum, getattr(self.pan, axis))))

    def handle_event(self, event: pygame.event.Event) -> bool:
        if event.type == pygame.QUIT:
            return False
        if event.type in (pygame.WINDOWSIZECHANGED, pygame.WINDOWRESIZED, pygame.VIDEORESIZE):
            # Pygame 2 resizes the display surface automatically in windowed mode.
            self.update_layout()
        elif event.type == pygame.KEYDOWN and event.key == pygame.K_F11:
            self.toggle_fullscreen()
        elif event.type == pygame.WINDOWFOCUSLOST:
            self.drag_button = None
        elif self.world_editor is not None:
            self.world_editor.handle(event, self)
        elif self.dashboard_open:
            if event.type == pygame.KEYDOWN and event.key in (pygame.K_ESCAPE, pygame.K_d):
                self.dashboard_open = False
            else:
                self.dashboard.handle(event, self)
        elif self.microscope_open:
            if event.type == pygame.KEYDOWN and event.key in (pygame.K_ESCAPE, pygame.K_m):
                self.microscope_open = False
            else:
                self.inspector.handle(event, self, microscope=True)
        elif self.selected_cell is not None and self.inspector.handle(event, self):
            pass
        elif event.type == pygame.KEYDOWN:
            if event.key == pygame.K_ESCAPE:
                if self.selected_cell is not None:
                    self.dismiss_observation()
                    self.selected = None
                elif self.selected is not None:
                    self.selected = None
                else:
                    return False
            if pygame.K_1 <= event.key <= pygame.K_8:
                self.group = "Geography"
                self.set_mode(LAYERS[self.group][event.key - pygame.K_1])
            elif event.key == pygame.K_r:
                self.regenerate()
            elif event.key == pygame.K_c:
                self.show_cells = not self.show_cells
                self.validate_selection()
            elif event.key == pygame.K_d:
                self.drag_button = None
                self.dashboard_open = True
            elif event.key == pygame.K_m:
                self.toggle_microscope()
            elif event.key == pygame.K_f and self.selected_cell is not None:
                self.follow = not self.follow
                self.track_selection()
            elif event.key == pygame.K_t and self.selected_cell is not None:
                self.show_trail = not self.show_trail
                self.trail.clear()
                self.track_selection()
            elif event.key == pygame.K_a:
                self.animate_cells = not self.animate_cells
            elif event.key == pygame.K_v:
                self.colour_mode = (self.colour_mode + 1) % len(COLOUR_MODES)
            elif event.key == pygame.K_HOME:
                self.reset_view()
            elif event.key == pygame.K_g:
                self.open_editor()
            elif event.key == pygame.K_TAB:
                groups = tuple(LAYERS)
                self.select_group(groups[(groups.index(self.group) + 1) % len(groups)])
            elif event.key == pygame.K_SPACE:
                self.simulation_action("play")
            elif event.key == pygame.K_PERIOD:
                self.simulation_action("step")
            elif event.key in (pygame.K_MINUS, pygame.K_EQUALS):
                self.simulation_action("slower" if event.key == pygame.K_MINUS else "faster")
        elif event.type == pygame.MOUSEWHEEL:
            position = pygame.mouse.get_pos()
            if self.map_area.collidepoint(position):
                self.zoom_at(position, event.y)
        elif event.type == pygame.MOUSEBUTTONDOWN:
            if self.map_area.collidepoint(event.pos):
                if event.button == 1:
                    self.select_cell(event.pos)
                elif event.button in (2, 3):
                    self.follow = False
                    self.drag_button = event.button
            elif event.button == 1:
                if self.regenerate_button.collidepoint(event.pos):
                    self.regenerate()
                if self.world_button.collidepoint(event.pos):
                    self.open_editor()
                for group, button in self.tab_buttons.items():
                    if button.collidepoint(event.pos):
                        self.select_group(group)
                        break
                for action, button in self.sim_buttons.items():
                    if button.collidepoint(event.pos):
                        self.simulation_action(action)
                        break
                for mode, button in self.mode_buttons.items():
                    if button.collidepoint(event.pos):
                        self.set_mode(mode)
                        break
        elif event.type == pygame.MOUSEBUTTONUP and event.button == self.drag_button:
            self.drag_button = None
        elif event.type == pygame.MOUSEMOTION and self.drag_button is not None:
            self.pan += pygame.Vector2(event.rel) / self.map_scale()
            self.clamp_pan()
        return True

    def text(self, value: str, x: int, y: int, *, font=None, color=TEXT) -> None:
        font = font or self.body_font
        self.screen.blit(font.render(value, True, color), (x, y))

    def label(self, value: str, y: int) -> None:
        self.panel_text(value, y, font=self.label_font, color=ACCENT)

    def panel_text(self, value: str, y: int, *, font=None, color=TEXT) -> None:
        self.panel_slot_text(value, self.panel_x, self.panel_area.top + self.ui_px(y), font=font, color=color)

    def panel_slot_text(self, value: str, x: int, y: int, *, width: int | None = None, font=None, color=TEXT) -> None:
        available = self.panel_area.right - self.ui_px(18) - x
        region = pygame.Rect(x, y, available if width is None else min(width, available),
                             min(self.ui_px(18), self.panel_area.bottom - y))
        self.bounded_text(value, region, font=font, color=color)

    def bounded_text(self, value: str, region: pygame.Rect, *, font=None, color=TEXT, center_y=False) -> None:
        font = font or self.body_font
        bold = font is self.label_font
        size = self.font_sizes[1 if bold else 2]
        value, fitted = fit_line(value, font, lambda smaller: self.ui_font(smaller, bold),
                                 size, region.width, region.height)
        if value:
            y = region.centery - fitted.size(value)[1] // 2 if center_y else region.top
            self.text(value, region.left, y, font=fitted, color=color)

    def button(self, rect: pygame.Rect, value: str, active: bool) -> None:
        pygame.draw.rect(self.screen, (48, 73, 65) if active else BACKGROUND, rect, border_radius=4)
        pygame.draw.rect(self.screen, ACCENT if active else BORDER, rect, 1, border_radius=4)
        self.bounded_text(value, rect.inflate(-self.ui_px(12), -self.ui_px(2)),
                          color=TEXT if active else SECONDARY, center_y=True)

    def draw_cells(self, rect: pygame.Rect) -> None:
        projection = self.cell_projection(rect)
        key = (*self.population_key, self.colour_mode, self.dashboard.gene)
        if self._colour_key != key:
            self._colour_key = key
            self._colour_scale = build_colour_scale(self.cells, COLOUR_MODES[self.colour_mode], self.dashboard.gene)
        scene = key, tuple(rect), tuple(self.map_area), self.space, projection.minimum
        colour_for = self._colour_scale.colour if self._colour_scale else cell_colour
        self.cell_layer.prepare(scene, self.cells, projection, self.map_area, colour_for)
        if self.selected_cell and self.show_trail and len(self.trail) > 1:
            points = [(rect.x + x * projection.sx, rect.y + y * projection.sy) for x, y in self.trail]
            pygame.draw.lines(self.screen, BACKGROUND, False, points, 3)
            pygame.draw.aalines(self.screen, ACCENT, False, points)
        self.cell_layer.draw(self.screen, self.cell_phase, self.selected_cell, projection, self.map_area)

    def draw_map(self) -> None:
        pygame.draw.rect(self.screen, (10, 19, 26), self.map_area)
        rect = self.map_rect()
        self.screen.set_clip(self.map_area)
        visible = rect.clip(self.map_area)
        if visible:
            screen_rivers = self.channels is not None and self.zoom >= 6
            self.blit_map(rect, visible, screen_rivers)
            if screen_rivers:
                spacing = rect.width / self.config.width, rect.height / self.config.height
                draw_projected_rivers(self.screen, self.channels, rect.topleft, spacing, self.channel_colour, visible)

            if self.show_cells:
                self.draw_cells(rect)
        
        if self.mode is ViewMode.WIND:
            self.draw_wind(rect)
        if self.selected is not None and self.selected_cell is None:
            x, y = self.selected
            marker = (round(rect.x + (x + 0.5) * rect.width / self.config.width),
                      round(rect.y + (y + 0.5) * rect.height / self.config.height))
            pygame.draw.circle(self.screen, BACKGROUND, marker, 7, 3)
            pygame.draw.circle(self.screen, TEXT, marker, 6, 1)
        self.screen.set_clip(None)
        pygame.draw.rect(self.screen, BORDER, self.map_area, 1)

    def blit_map(self, rect: pygame.Rect, visible: pygame.Rect, screen_rivers: bool = False) -> None:
        # Scale only the visible texture cells, with one source cell of filtering margin.
        image = self.base_map_image if screen_rivers else self.map_image
        width, height = image.get_size()
        crop = image.get_rect()
        if visible != rect:
            crop.left = max(0, (visible.left - rect.left) * width // rect.width - 1)
            crop.top = max(0, (visible.top - rect.top) * height // rect.height - 1)
            right = min(width, ((visible.right - rect.left) * width + rect.width - 1) // rect.width + 1)
            bottom = min(height, ((visible.bottom - rect.top) * height + rect.height - 1) // rect.height + 1)
            crop.width, crop.height = right - crop.left, bottom - crop.top

        left = round(crop.left * rect.width / width)
        top = round(crop.top * rect.height / height)
        target_size = (max(1, round(crop.right * rect.width / width) - left),
                       max(1, round(crop.bottom * rect.height / height) - top))
        key = screen_rivers, crop, target_size
        if self.scale_key != key:
            scaler = pygame.transform.scale if self.mode is ViewMode.BIOME else pygame.transform.smoothscale
            self.scaled_map = scaler(image.subsurface(crop), target_size)
            self.scale_key = key
        self.screen.blit(self.scaled_map, (rect.left + left, rect.top + top))

    def draw_wind(self, rect: pygame.Rect) -> None:
        climate = self.world.climate
        width, height = self.config.width, self.config.height
        limit = wind_scale(self.environment)
        x_step, y_step = max(1, width // 13), max(1, height // 11)
        for y in range(y_step // 2, height, y_step):
            for x in range(x_step // 2, width, x_step):
                center = pygame.Vector2(rect.x + (x + 0.5) * rect.width / width,
                                        rect.y + (y + 0.5) * rect.height / height)
                if not self.map_area.collidepoint(center):
                    continue
                vector = pygame.Vector2(climate.wind_east[y, x], climate.wind_south[y, x])
                if vector.length_squared() <= 0.01:
                    continue
                heading = vector.normalize()
                length = self.ui_px(4) + self.ui_px(6) * min(1, vector.length() / limit)
                tail = center - heading * length
                tip = center + heading * length
                wing = heading.rotate(90) * self.ui_px(3)
                base = tip - heading * self.ui_px(5)
                pygame.draw.line(self.screen, TEXT, tail, tip, max(1, self.ui_px(1)))
                pygame.draw.polygon(self.screen, TEXT, (tip, base + wing, base - wing))

    def draw_legend(self) -> None:
        y = self.panel_area.top + self.ui_px(184)
        if self.mode in (ViewMode.TERRAIN, ViewMode.WATER):
            river_color = TERRAIN_RIVER_COLOR if self.mode is ViewMode.TERRAIN else RIVER_COLOR
            swatches = (("Ocean", OCEAN_COLOR), ("Lake", LAKE_COLOR), ("River", river_color))
            for i, (label, color) in enumerate(swatches):
                x = self.panel_x + self.ui_px(i * 94)
                pygame.draw.rect(self.screen, color, (x, y + self.ui_px(5), self.ui_px(12), self.ui_px(12)),
                                 border_radius=2)
                self.panel_slot_text(label, x + self.ui_px(18), y, width=self.ui_px(74), color=SECONDARY)
            return
        if self.mode is ViewMode.WATERSHED:
            self.panel_text("Colors identify shared drainage outlets", 184, color=SECONDARY)
            return
        if self.mode is ViewMode.BIOME:
            names = ("Ocean", "Freshwater", "Wetland", "Desert", "Semi-arid", "Grassland",
                     "Temperate", "Tropical", "Boreal", "Tundra", "Alpine", "Ice / snow")
            for index, (color, name) in enumerate(zip(BIOME_COLORS, names)):
                x = self.panel_x + self.ui_px((index % 3) * 94)
                top = y + self.ui_px((index // 3) * 23)
                pygame.draw.rect(self.screen, color, (x, top + self.ui_px(4), self.ui_px(10), self.ui_px(10)),
                                 border_radius=2)
                self.panel_slot_text(name, x + self.ui_px(14), top, width=self.ui_px(78), color=SECONDARY)
            return

        if self.mode in ENVIRONMENT_RAMPS:
            stops, colors = ENVIRONMENT_RAMPS[self.mode]
            label = {
                ViewMode.TEMPERATURE: f"{stops[0]}  →  {stops[-1]} °C",
                ViewMode.RAINFALL: f"0  →  {stops[-1]}+ mm/day · estimated",
                ViewMode.WIND: f"0  →  {wind_scale(self.environment):.1f} m/s · arrows show direction",
                ViewMode.SUNLIGHT: "Relative sunlight  0  →  1",
                ViewMode.HUMIDITY: "Estimated humidity  0  →  1",
                ViewMode.EVAPORATION: f"0  →  {stops[-1]}+ mm/day · potential",
                ViewMode.FERTILITY: "Soil fertility  0  →  1",
                ViewMode.NUTRIENTS: f"0  →  {self.config.resources.carrying_capacity:g} units/SU²",
                ViewMode.PRODUCTIVITY: "Relative productivity  0  →  1",
                ViewMode.WASTE: "Expelled waste  0  →  3+ units/SU²",
            }[self.mode]
        else:
            colors, label = {
                ViewMode.ELEVATION: (ELEVATION_COLORS, "Elevation  0  →  1"),
                ViewMode.SLOPE: (SLOPE_COLORS, f"Slope  0  →  {self.peak_slope:.4f} per SU"),
                ViewMode.FLOW: (FLOW_COLORS, f"Runoff  0  →  {self.peak_flow:,.0f} {self.flow_unit} · log"),
                ViewMode.MOISTURE: (MOISTURE_COLORS, "Estimated soil moisture  0  →  1"),
                ViewMode.LAKE_DEPTH: (LAKE_COLORS, f"Normalized depth  0  →  {self.peak_depth:.3f}"),
            }[self.mode]
        for index, color in enumerate(colors):
            pygame.draw.rect(self.screen, color, (self.panel_x + self.ui_px(index * 71), y,
                                                  self.ui_px(71), max(1, self.ui_px(4))))
        self.panel_text(label, 193, color=SECONDARY)

    def draw_inspector(self) -> None:
        self.label("LOCATION", 310)
        if self.selected is None:
            self.panel_text("Click the map to inspect a cell", 333, color=SECONDARY)
            return

        x, y = self.selected
        cell = y, x
        terrain, water = self.world.terrain, self.world.hydrology
        weather, resources = self.environment.weather, self.environment.resources
        habitat = BIOME_NAMES[self.world.biomes[cell]]
        if self.group == "Climate":
            wind = np.hypot(self.world.climate.wind_east[cell], self.world.climate.wind_south[cell])
            self.panel_text(f"x {x}   y {y}   ·   {habitat}", 333)
            self.panel_text(f"Temperature {weather.temperature[cell]:.1f} °C", 352)
            self.panel_text(f"Rain {weather.rainfall[cell]:.2f}   Evap. {weather.evaporation[cell]:.2f} mm/day", 371)
            self.panel_text(f"Humidity {weather.humidity[cell]:.0%}   Light {weather.sunlight[cell]:.0%}", 390)
            self.panel_text(f"Wind {wind:.1f} m/s toward {self.config.climate.wind_direction:.0f}°", 409)
            return
        if self.group == "Habitat":
            soil = self.world.soil
            self.panel_text(f"x {x}   y {y}   ·   {habitat}", 333)
            self.panel_text(f"Soil moisture {resources.moisture[cell]:.2f}   Retention {soil.retention[cell]:.2f}", 352)
            self.panel_text(f"Fertility {soil.fertility[cell]:.2f}   Productivity {resources.productivity[cell]:.2f}", 371)
            self.panel_text(f"Nutrients {resources.nutrients[cell]:.1f} / {soil.capacity[cell]:.1f} units", 390)
            if self.mode == ViewMode.WASTE:
                self.panel_text(f"Waste {self.environment.waste[cell]:.3g}   Overflow {self.environment.overflow[cell]:.3g} units", 409)
            else:
                self.panel_text("Habitat potential from climate normals", 409, color=SECONDARY)
            return
        lake_id = self.environment.lake_id[cell]
        if water.ocean[cell]:
            surface = "Ocean"
        elif lake_id:
            surface = f"Lake {lake_id}"
        else:
            surface = "River" if water.channel[cell] else "Land"
        receiver = water.downstream[cell]
        destination = "Outlet"
        if receiver >= 0:
            down_y, down_x = divmod(receiver, self.config.width)
            destination = f"Flows to {down_x}, {down_y}"

        self.panel_text(f"x {x}   y {y}   ·   {surface}", 335)
        self.panel_text(f"Elevation {terrain.elevation[cell]:.3f}   Drainage {water.conditioned_elevation[cell]:.3f}", 354)
        moisture = "—" if water.ocean[cell] else f"{resources.moisture[cell]:.2f}"
        self.panel_text(f"Slope {terrain.slope[cell]:.4f}   Moisture {moisture}", 373)
        self.panel_text(f"Runoff {water.accumulation[cell]:,.0f}   Watershed {water.watershed[cell]}", 392)
        depth = f"   ·   Depth {self.environment.lake_depth[cell]:.3f}" if lake_id else ""
        self.panel_text(f"{destination}{depth}", 411, color=SECONDARY)


    def dim_map(self) -> None:
        if self._scrim is None or self._scrim.get_size() != self.screen.get_size():
            self._scrim = pygame.Surface(self.screen.get_size(), pygame.SRCALPHA)
            self._scrim.fill((5, 12, 18, 174))
        self.screen.blit(self._scrim, (0, 0))

    def draw(self) -> None:
        self.validate_selection()
        self.track_selection()
        px = self.ui_px
        self.screen.fill(BACKGROUND)
        self.text("AETHER", px(20), px(13), font=self.title_font)
        self.text("Genesis  /  Environment", px(161), px(25), color=SECONDARY)
        zoom = f"{self.zoom:.2f}×"
        self.text(zoom, self.map_area.right - self.body_font.size(zoom)[0], px(25), color=SECONDARY)
        self.draw_map()
        legend = ("Cells hidden" if not self.show_cells else self._colour_scale.legend
                  if self._colour_scale else "Inherited pigmentation")
        if self.show_cells and self._colour_scale:
            for index in range(8):
                pygame.draw.rect(self.screen, RAMP[round(index * 255 / 7)], (px(20 + index * 5), px(56), px(5), px(4)))
        self.text(legend, px(68 if self.show_cells and self._colour_scale else 20), px(47),
                  font=self.label_font, color=SECONDARY)
        pygame.draw.rect(self.screen, PANEL, self.panel_area, border_radius=6)
        self.label("MAP LAYERS", 13)
        for group, button in self.tab_buttons.items():
            self.button(button, group, self.group == group)
        for index, (mode, rect) in enumerate(self.mode_buttons.items(), start=1):
            label = f"{index}  {mode.value}" if self.group == "Geography" else mode.value
            self.button(rect, label, mode is self.mode)
        self.draw_legend()

        seed = str(self.config.seed)
        dimensions = f"{self.config.width} × {self.config.height}"
        if self.body_font.size(f"Seed {seed}   ·   {dimensions}")[0] > self.panel_area.width - px(35):
            seed = seed[:8] + "…" + seed[-5:]
        if self.mode is ViewMode.BIOME:
            self.panel_text(f"Seed {seed}   ·   {dimensions}", 281, color=SECONDARY)
        else:
            self.label("WORLD", 216)
            land_share = 1 - self.ocean_share - self.lake_share
            self.panel_text(f"Seed {seed}   ·   {dimensions}", 237)
            self.panel_text(f"Land {land_share:.1%}   Ocean {self.ocean_share:.1%}   Lake {self.lake_share:.1%}", 255)
            self.panel_text(f"Lakes {self.lake_count:,}   River cells {self.river_count:,}", 273)
            self.panel_text(f"Sea level {self.config.sea_level:.3g}   Mean elev. {self.mean_elevation:.3f}", 291)
        self.draw_inspector()

        self.draw_simulation()
        self.button(self.regenerate_button, "R  New seed", False)
        self.button(self.world_button, "G  Configure", True)
        if self.world_editor is not None:
            self.world_editor.draw(self)
        elif self.dashboard_open:
            self.dim_map()
            self.dashboard.draw(self.screen, self.cells, self.ui_scale, self.population_key, self.selected_cell)
        elif self.selected_cell is not None:
            if self.microscope_open:
                self.dim_map()
            self.inspector.draw(self, self.selected_cell, self.microscope_open)
        pygame.display.flip()

    def draw_simulation(self) -> None:
        sim = self.environment
        self.label("SIMULATION", 439)
        hour, minute = divmod(int(round(sim.hour * 60)), 60)
        self.panel_text(f"Day {int(sim.days) + 1}   {hour:02d}:{minute:02d}   ·   {sim.season}", 458)
        self.button(self.sim_buttons["play"], "Play" if sim.paused else "Pause", not sim.paused)
        self.button(self.sim_buttons["step"], "Step", False)
        self.button(self.sim_buttons["slower"], "−", False)
        self.panel_slot_text(f"{sim.speed:g}×", self.panel_x + self.ui_px(210),
                             self.panel_area.top + self.ui_px(482), width=self.ui_px(36))
        self.button(self.sim_buttons["faster"], "+", False)
        self.panel_text(f"{self.frame_rate:.0f} FPS   ·   {self.tick_ms:.1f} ms/tick   ·   Tick {sim.tick:,}", 508, color=SECONDARY)
        self.panel_text("Wheel zoom · Right drag pan · F11 full", 529, color=SECONDARY)
        self.panel_text("C Cells · D Stats · V Colour · A Motion", 548, font=self.label_font, color=SECONDARY)


def run(config: WorldConfig, max_zoom: float = 16) -> None:
    pygame.display.init()
    pygame.font.init()
    try:
        screen = pygame.display.set_mode(WINDOW_SIZE, pygame.RESIZABLE)
        pygame.display.set_caption("AETHER — Environment")
        viewer = Viewer(screen, config, max_zoom=max_zoom)
        clock = pygame.time.Clock()
        last_frame = None
        while True:
            elapsed = clock.tick(60) / 1000
            events = pygame.event.get()
            for event in events:
                if not viewer.handle_event(event):
                    return
            viewer.frame_rate = clock.get_fps()
            viewer.advance(elapsed)
            frame = viewer.population_key
            if events or not viewer.environment.paused or frame != last_frame:
                viewer.draw()
                last_frame = frame
    finally:
        pygame.quit()
