"""Live cell observation and tabbed readouts for the inspector and microscope."""

from dataclasses import dataclass
from math import degrees
from typing import TYPE_CHECKING

import pygame

from aether.environment.biomes import BIOME_NAMES
from aether.organisms.cell import ProtoCell
from aether.organisms.physiology import calculate_physiology

from .genetic_views import GENE_CATEGORIES, gene_label
from .organisms import cell_colour, draw_organism
from .theme import ACCENT, BACKGROUND, BORDER, PANEL, SECONDARY, TEXT

if TYPE_CHECKING:
    from .viewer import Viewer


TABS = ("Overview", "Physiology", "Genome", "Local environment")


@dataclass(frozen=True, slots=True)
class ObservationLayout:
    panel: pygame.Rect
    stage: pygame.Rect
    information: pygame.Rect
    tabs: tuple[pygame.Rect, ...]
    expand: pygame.Rect
    close: pygame.Rect


class CellInspector:
    def __init__(self) -> None:
        self.tab = 0
        self.scroll = 0

    def reset(self) -> None:
        self.tab = 0
        self.scroll = 0

    def layout(self, viewer: "Viewer", microscope: bool = False) -> ObservationLayout:
        px = viewer.ui_px
        if microscope:
            panel = pygame.Rect(0, 0, min(viewer.screen.get_width() - px(30), px(850)),
                                min(viewer.screen.get_height() - px(30), px(545)))
            panel.center = viewer.screen.get_rect().center
        else:
            panel = pygame.Rect(0, 0, min(viewer.map_area.width - px(18), px(326)),
                                min(viewer.map_area.height - px(18), px(535)))
            panel.topright = (viewer.map_area.right - px(9), viewer.map_area.top + px(9))

        content = panel.inflate(-px(24), 0)
        top = panel.top + px(63)
        if microscope:
            width = round(content.width * 0.53)
            stage = pygame.Rect(content.x, top, width, panel.bottom - top - px(13))
            detail = pygame.Rect(stage.right + px(12), top, content.right - stage.right - px(12), 0)
        else:
            height = min(px(227), round(panel.height * 0.44))
            stage = pygame.Rect(content.x, top, content.width, height)
            detail = pygame.Rect(content.x, stage.bottom + px(10), content.width, 0)
        tabs = tuple(pygame.Rect(detail.x + (i % 2) * (detail.width + px(4)) // 2,
                                 detail.y + (i // 2) * px(25), (detail.width - px(4)) // 2, px(22))
                     for i in range(4))
        top = tabs[-1].bottom + px(9)
        information = pygame.Rect(detail.x, top, detail.width, max(0, panel.bottom - top - px(12)))
        expand = pygame.Rect(stage.right - px(101), stage.bottom - px(28), px(93), px(21))
        close = pygame.Rect(panel.right - px(40), panel.top + px(11), px(27), px(24))
        return ObservationLayout(panel, stage, information, tabs, expand, close)

    def handle(self, event: pygame.event.Event, viewer: "Viewer", microscope: bool = False) -> bool:
        layout = self.layout(viewer, microscope)
        if event.type == pygame.MOUSEWHEEL:
            if microscope or layout.panel.collidepoint(pygame.mouse.get_pos()):
                self.scroll = max(0, self.scroll - event.y * viewer.ui_px(58))
                return True
        if event.type == pygame.MOUSEBUTTONDOWN and (microscope or layout.panel.collidepoint(event.pos)):
            if event.button == 1:
                if layout.close.collidepoint(event.pos):
                    viewer.dismiss_observation()
                elif layout.expand.collidepoint(event.pos):
                    viewer.toggle_microscope()
                else:
                    for index, rect in enumerate(layout.tabs):
                        if rect.collidepoint(event.pos):
                            self.tab, self.scroll = index, 0
            return True
        if event.type == pygame.KEYDOWN and event.key in (pygame.K_PAGEUP, pygame.K_PAGEDOWN):
            self.scroll = max(0, self.scroll + viewer.ui_px(82) * (1 if event.key == pygame.K_PAGEDOWN else -1))
            return True
        return microscope

    def draw(self, viewer: "Viewer", cell: ProtoCell, microscope: bool = False) -> None:
        layout = self.layout(viewer, microscope)
        px, screen = viewer.ui_px, viewer.screen
        previous_clip = screen.get_clip()
        screen.set_clip(layout.panel.clip(previous_clip))
        pygame.draw.rect(screen, PANEL, layout.panel, border_radius=px(9))
        pygame.draw.rect(screen, BORDER, layout.panel, 1, border_radius=px(9))
        left = layout.stage.left
        status = "Alive" if cell.is_alive else "Dead"
        viewer.text(f"CELL #{cell.cell_id}", left, layout.panel.y + px(10), font=viewer.heading_font)
        pygame.draw.circle(screen, ACCENT if cell.is_alive else (220, 147, 129),
                           (left + px(4), layout.panel.y + px(44)), max(1, px(3)))
        status_box = pygame.Rect(left + px(13), layout.panel.y + px(32), px(126), px(21))
        viewer.bounded_text(f"{status}  ·  Gen {cell.generation}", status_box, color=SECONDARY, center_y=True)
        if not microscope:
            follow = "Following" if viewer.follow else "Follow"
            trail = "Trail on" if viewer.show_trail else "Trail"
            rect = pygame.Rect(left + px(143), layout.panel.y + px(32), layout.stage.width - px(143), px(21))
            viewer.bounded_text(f"F  {follow}   ·   T  {trail}", rect, font=viewer.label_font, color=ACCENT, center_y=True)
        viewer.button(layout.close, "×", False)
        self._draw_stage(viewer, cell, layout, microscope)
        for index, rect in enumerate(layout.tabs):
            viewer.button(rect, TABS[index], self.tab == index)
        self._draw_information(viewer, cell, layout.information)
        screen.set_clip(previous_clip)

    def _draw_stage(self, viewer: "Viewer", cell: ProtoCell, layout: ObservationLayout, microscope: bool) -> None:
        px, screen, stage = viewer.ui_px, viewer.screen, layout.stage
        pygame.draw.rect(screen, (9, 18, 25), stage, border_radius=px(7))
        old_clip = screen.get_clip()
        screen.set_clip(stage.inflate(-2, -2).clip(old_clip))
        pitch = max(5, px(24))
        center = (stage.centerx, stage.centery - px(1))
        for x in range(stage.left + (center[0] - stage.left) % pitch, stage.right, pitch):
            pygame.draw.line(screen, (22, 38, 46), (x, stage.top), (x, stage.bottom))
        for y in range(stage.top + (center[1] - stage.top) % pitch, stage.bottom, pitch):
            pygame.draw.line(screen, (22, 38, 46), (stage.left, y), (stage.right, y))
        available = min(stage.width - px(14), stage.height - px(43))
        radius = max(1, min(px(154 if microscope else 89), round(available * 0.47)))
        draw_organism(screen, cell, center, radius, detail=True, phase=viewer.cell_phase)
        pigment = cell_colour(cell)
        pygame.draw.circle(screen, pigment, (stage.left + px(16), stage.top + px(17)), max(1, px(4)))
        viewer.text("VISUAL ANATOMY", stage.left + px(27), stage.top + px(7), font=viewer.label_font, color=SECONDARY)
        magnification = radius / viewer.cell_projection().radius(cell)
        viewer.text(f"{magnification:.1f}× map size", stage.left + px(9), stage.bottom - px(27), color=SECONDARY)
        viewer.button(layout.expand, "M  Return" if microscope else "M  Expand", True)
        screen.set_clip(old_clip)
        pygame.draw.rect(screen, BORDER, stage, 1, border_radius=px(7))

    def rows(self, viewer: "Viewer", cell: ProtoCell) -> list[tuple[str, str, float | None]]:
        if self.tab == 0:
            return [("Cell centre", f"{cell.x:.2f}, {cell.y:.2f} SU", None), ("Age", f"{cell.age:.2f} h", None),
                    ("Diameter", f"{cell.diameter:.2f} SU", None), ("Health", f"{cell.health:.2f}", None)]
        if self.tab == 1:
            p, activity = cell.phenotype, cell.activity
            state = calculate_physiology(cell)
            return [
                ("Health", f"{cell.health:.2f} / 100", cell.health / 100),
                ("Energy", f"{cell.energy:.2f} / {p.energy_capacity:.2f}", state.energy_saturation),
                ("Hydration", f"{cell.hydration:.2f} / {p.water_capacity:.2f}", state.hydration_saturation),
                ("Nutrients", f"{cell.nutrients:.2f} / {state.effective_nutrient_capacity:.2f}", state.nutrient_saturation),
                ("Speed", f"{activity.speed:.3f} SU/h", None),
                ("Heading", f"{degrees(cell.orientation) % 360:.1f}°", None),
                ("Conversion", f"{activity.conversion:.3f} N/h", None),
                ("Passive release", f"{activity.passive_release:.3f} W/h", None),
                ("Active release", f"{activity.active_release:.3f} W/h", None),
                ("Shared capacity", f"{p.nutrient_capacity:.2f}", None),
                ("Biomass", f"{cell.biomass:.3f}", None),
                ("Waste", f"{cell.waste:.3f}", None),
                ("Waste concentration", f"{state.waste_concentration:.3f}", None),
                ("Waste saturation", f"{state.waste_saturation:.1%}", state.waste_saturation),
                ("Toxicity pressure", f"{state.toxicity_pressure:.3f}", None),
            ] + [("Death", cause.title(), None) for cause in activity.death.split("+") if cause]
        if self.tab == 2:
            result = []
            for category, genes in GENE_CATEGORIES.items():
                result.append((category, "", None))
                result.extend((gene_label(gene), f"{getattr(cell.genome, gene):.3f}", getattr(cell.genome, gene))
                              for gene in genes)
            return result
        world, environment = viewer.world, viewer.environment
        index = viewer.space.grid_index(*cell.position, world.terrain.elevation.shape)
        y, x = index
        weather = environment.weather
        return [("Grid cell", f"{x}, {y}", None), ("Habitat", BIOME_NAMES[world.biomes[index]], None),
                ("Elevation", f"{world.terrain.elevation[index]:.3f}", None),
                ("Temperature", f"{weather.temperature[index]:.1f} °C", None),
                ("Rainfall", f"{weather.rainfall[index]:.2f} mm/day", None),
                ("Soil moisture", f"{environment.resources.moisture[index]:.2f}", None),
                ("Soil nutrients", f"{environment.resources.nutrients[index]:.2f} units", None),
                ("Expelled waste", f"{environment.waste[index]:.3f} W", None),
                ("Nutrient overflow", f"{environment.overflow[index]:.3f} N", None),
                ("Lake depth", f"{environment.lake_depth[index]:.3f}", None)]

    def _draw_information(self, viewer: "Viewer", cell: ProtoCell, area: pygame.Rect) -> None:
        rows = self.rows(viewer, cell)
        px, screen = viewer.ui_px, viewer.screen
        height = max(viewer.body_font.get_linesize(), px(21))
        overflow = max(0, len(rows) * height - area.height)
        self.scroll = min(overflow, self.scroll)
        old_clip = screen.get_clip()
        screen.set_clip(area.clip(old_clip))
        right = area.right - px(9)
        for index, (label, value, fraction) in enumerate(rows):
            y = area.y + height * index - self.scroll
            if y + height <= area.top or y >= area.bottom:
                continue
            if not value:
                viewer.text(label.upper(), area.x + px(2), y, font=viewer.label_font, color=ACCENT)
                continue
            if index % 2 == 0:
                pygame.draw.rect(screen, BACKGROUND, (area.x, y, area.width - px(6), height), border_radius=px(3))
            value_width = min(viewer.body_font.size(value)[0], round(area.width * .51))
            viewer.bounded_text(label, pygame.Rect(area.x + px(4), y, right - value_width - area.x - px(9), height),
                                color=SECONDARY)
            viewer.bounded_text(value, pygame.Rect(right - value_width, y, value_width, height))
            if fraction is not None:
                start = max(area.left + px(87 if self.tab == 1 else 164), area.left + px(9) + viewer.body_font.size(label)[0])
                end = right - value_width - px(8)
                if end > start:
                    pygame.draw.rect(screen, BORDER, (start, y + height // 2, end - start, px(3)))
                    pygame.draw.rect(screen, ACCENT, (start, y + height // 2, round((end - start) * fraction), px(3)))
        if overflow:
            thumb = max(px(12), round(area.height**2 / (len(rows) * height)))
            y = area.top + round((area.height - thumb) * self.scroll / overflow)
            pygame.draw.rect(screen, BORDER, (area.right - px(3), y, max(1, px(2)), thumb))
        screen.set_clip(old_clip)
