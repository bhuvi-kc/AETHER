
"""Read-only population dashboard for the AETHER viewer."""

from statistics import fmean
from colorsys import hsv_to_rgb
from functools import lru_cache
from typing import TYPE_CHECKING

import pygame

from aether.organisms.cell import ProtoCell
from aether.organisms.physiology import calculate_physiology
from aether.organisms.survival import CAUSES

from .cell_colours import COLOUR_MODES
from .genetic_views import GENE_CATEGORIES, gene_distribution, gene_label
from .theme import ACCENT, BACKGROUND, BORDER, PANEL, SECONDARY, TEXT

if TYPE_CHECKING:
    from .viewer import Viewer


def calculate_population_stats(cells: list[ProtoCell]) -> dict[str, int | float | None]:
    """Calculate dashboard statistics from the actual population."""

    total = len(cells)
    living = [cell for cell in cells if cell.is_alive]

    stats = {
        "total": total,
        "living": len(living),
        "dead": total - len(living),
        "average_age": fmean(cell.age for cell in cells) if cells else None,
        "highest_generation": max(
            (cell.generation for cell in cells), default=None
        ),
        "average_generation": (
            fmean(cell.generation for cell in cells) if cells else None
        ),
    }

    # Physiology averages use living cells only.
    for field in ("energy", "hydration", "health", "nutrients", "biomass", "waste"):
        stats[field] = (
            fmean(getattr(cell, field) for cell in living)
            if living else None
        )

    snapshots = [calculate_physiology(cell) for cell in living]
    for name in ("energy_saturation", "hydration_saturation", "waste_saturation"):
        stats[name] = fmean(getattr(state, name) for state in snapshots) if living else None
    stats["speed"] = fmean(cell.activity.speed for cell in living) if living else None
    for cause in CAUSES:
        stats[cause] = sum(cause in cell.activity.death.split("+") for cell in cells)
    return stats


def _fonts(sizes: tuple[int, ...]) -> tuple[pygame.font.Font, ...]:
    return tuple(pygame.font.SysFont("segoeui", size, bold=i in (0, 1, 3)) for i, size in enumerate(sizes))


def display_value(value: int | float | None) -> str:
    if value is None:
        return "—"
    return f"{value:.3f}" if isinstance(value, float) else str(value)


@lru_cache(maxsize=8)
def hue_bin_colours(count: int) -> tuple[tuple[int, int, int], ...]:
    """Display each bin at its midpoint on the circular hue scale."""
    return tuple(tuple(round(channel * 255) for channel in hsv_to_rgb((i + 0.5) / count, 0.67, 0.88))
                 for i in range(count))


class PopulationDashboard:
    def __init__(self) -> None:
        self.genetics = False
        self.category_index = 7
        self.gene_index = 0
        self.revision = None
        self.stats = None
        self.distributions = {}
        self.font_sizes = None
        self.fonts = ()

    @property
    def category(self) -> str:
        return tuple(GENE_CATEGORIES)[self.category_index]

    @property
    def gene(self) -> str:
        return GENE_CATEGORIES[self.category][self.gene_index]

    def update_data(self, cells: list[ProtoCell], revision: tuple[int, ...]) -> None:
        if revision != self.revision:
            self.revision = revision
            self.stats = None
            self.distributions.clear()
        if self.genetics:
            if self.gene not in self.distributions:
                self.distributions[self.gene] = gene_distribution(cells, self.gene)
        elif self.stats is None:
            self.stats = calculate_population_stats(cells)

    def _layout(self, screen: pygame.Surface, scale: float) -> tuple[pygame.Rect, float, dict[str, pygame.Rect]]:
        scale = min(scale, (screen.get_width() - 12) / 690, (screen.get_height() - 12) / 480)
        panel = pygame.Rect(0, 0, round(690 * scale), round(480 * scale))
        panel.center = screen.get_rect().center
        buttons = {key: pygame.Rect(panel.x + round(x * scale), panel.y + round(y * scale),
                                    round(w * scale), round(25 * scale))
                   for key, x, y, w in (("overview", 24, 68, 112), ("genetics", 142, 68, 102),
                                         ("previous", 24, 110, 28), ("next", 242, 110, 28),
                                         ("inspect", 522, 431, 144), ("colour", 299, 431, 184), ("close", 639, 21, 27))}
        for index in range(len(GENE_CATEGORIES[self.category])):
            buttons[f"gene{index}"] = pygame.Rect(panel.x + round(24 * scale), panel.y + round((157 + index * 31) * scale),
                                                    round(239 * scale), round(25 * scale))
        return panel, scale, buttons

    def handle(self, event: pygame.event.Event, viewer: "Viewer") -> None:
        if event.type != pygame.MOUSEBUTTONDOWN or event.button != 1:
            return
        _, _, buttons = self._layout(viewer.screen, viewer.ui_scale)
        for action, rect in buttons.items():
            if not rect.collidepoint(event.pos):
                continue
            if action == "close" or (action == "inspect" and viewer.selected_cell is not None):
                viewer.dashboard_open = False
            elif action in ("overview", "genetics"):
                self.genetics = action == "genetics"
            elif self.genetics and action in ("previous", "next"):
                step = 1 if action == "next" else -1
                self.category_index = (self.category_index + step) % len(GENE_CATEGORIES)
                self.gene_index = 0
            elif self.genetics and action.startswith("gene"):
                self.gene_index = int(action[4:])
            elif self.genetics and action == "colour":
                viewer.colour_mode = COLOUR_MODES.index("Gene")
                viewer.dashboard_open = False
            break

    def draw(self, screen: pygame.Surface, cells: list[ProtoCell], scale: float, revision: tuple[int, ...],
             selected: ProtoCell | None = None) -> None:
        self.update_data(cells, revision)
        panel, scale, buttons = self._layout(screen, scale)
        sizes = tuple(max(1, round(n * scale)) for n in (27, 16, 16, 16))
        if self.font_sizes != sizes:
            self.font_sizes = sizes
            self.fonts = _fonts(sizes)
        title, heading, label, value = self.fonts

        def text(font, string, x, y, colour=TEXT):
            screen.blit(font.render(string, True, colour), (panel.x + round(x * scale), panel.y + round(y * scale)))

        def button(key, string, active=False):
            rect = buttons[key]
            pygame.draw.rect(screen, (44, 65, 60) if active else PANEL, rect, border_radius=4)
            pygame.draw.rect(screen, ACCENT if active else BORDER, rect, 1, border_radius=4)
            image = label.render(string, True, TEXT if active else SECONDARY)
            screen.blit(image, (rect.x + round(8 * scale), rect.centery - image.get_height() // 2))

        pygame.draw.rect(screen, BACKGROUND, panel, border_radius=12)
        pygame.draw.rect(screen, BORDER, panel, width=1, border_radius=12)
        text(title, "Population dashboard", 24, 17)
        button("close", "×")
        button("overview", "Overview", not self.genetics)
        button("genetics", "Genetics", self.genetics)
        if self.genetics:
            button("previous", "‹")
            button("next", "›")
            text(heading, self.category, 63, 112, ACCENT)
            for index, gene in enumerate(GENE_CATEGORIES[self.category]):
                button(f"gene{index}", gene_label(gene), index == self.gene_index)
            self._draw_distribution(screen, panel, scale, text, heading, label)
            button("colour", "Colour map by trait")
        else:
            population = (("Total population", "total"), ("Living population", "living"), ("Retained dead", "dead"),
                          ("Average age (h)", "average_age"), ("Highest generation", "highest_generation"),
                          ("Average generation", "average_generation"),
                          ("Deaths · starvation", "starvation"), ("Deaths · dehydration", "dehydration"),
                          ("Deaths · toxicity", "toxicity"), ("Deaths · thermal", "thermal"))
            physiology = tuple((field.capitalize(), field) for field in ("energy", "hydration", "health",
                                                                        "nutrients", "biomass", "waste"))
            physiology += (("Energy saturation", "energy_saturation"), ("Water saturation", "hydration_saturation"),
                           ("Waste saturation", "waste_saturation"), ("Speed (SU/h)", "speed"))
            for x, name, fields in ((24, "RETAINED POPULATION", population), (355, "LIVING PHYSIOLOGY AVERAGES", physiology)):
                text(heading, name, x, 120, ACCENT)
                for index, (name, field) in enumerate(fields):
                    y = 150 + 24 * index
                    text(label, name, x, y, SECONDARY)
                    number = self.stats[field]
                    display = f"{number:.2f}" if isinstance(number, float) else display_value(number)
                    if field.endswith("_saturation") and number is not None:
                        display = f"{number:.1%}"
                    text(value, display, x + 210, y)
            text(label, "Age includes retained dead. A death can have several causes.", 24, 398, SECONDARY)
        text(label, "D or Esc to close", 24, 434, SECONDARY)
        if selected is not None:
            button("inspect", f"Inspect #{selected.cell_id}", True)

    def _draw_distribution(self, screen, panel, scale, text, heading, label) -> None:
        data = self.distributions[self.gene]
        text(heading, gene_label(self.gene), 299, 112, ACCENT)
        plot = pygame.Rect(panel.x + round(300 * scale), panel.y + round(154 * scale),
                           round(357 * scale), round(148 * scale))
        pygame.draw.rect(screen, PANEL, plot, border_radius=4)
        maximum = max(1, max(data.counts))
        hue = self.gene == "pigment_hue"
        colours = hue_bin_colours(len(data.counts)) if hue else ((104, 170, 152),) * len(data.counts)
        for index, count in enumerate(data.counts):
            left = plot.x + index * plot.width // len(data.counts)
            right = plot.x + (index + 1) * plot.width // len(data.counts)
            height = round((plot.height - 3) * count / maximum)
            if count:
                pygame.draw.rect(screen, colours[index], (left, plot.bottom - height, max(1, right - left - 1), height))
            if hue:
                pygame.draw.rect(screen, colours[index], (left, plot.bottom + round(4 * scale),
                                                           right - left, max(1, round(4 * scale))))
        marker = plot.left + round(data.reference * (plot.width - 1))
        endpoints = (marker, plot.top), (marker, plot.bottom - 1)
        if hue:
            pygame.draw.line(screen, BACKGROUND, *endpoints, max(3, round(4 * scale)))
        pygame.draw.line(screen, TEXT if hue else (225, 182, 126), *endpoints, max(1, round(2 * scale)))
        axis_y = 313 if hue else 305
        text(label, "0", 300, axis_y, SECONDARY)
        text(label, f"Peak bin {max(data.counts)} cells  ·  G0 {data.reference:.3f}", 364, axis_y, SECONDARY)
        text(label, "1", 649, axis_y, SECONDARY)
        text(label, f"Mean {display_value(data.mean)}     SD {display_value(data.deviation)}     n = {data.size}", 299, 335)
        text(label, f"Min {display_value(data.minimum)}     Max {display_value(data.maximum)}", 299, 358)
        if hue:
            text(label, "Hue wraps at 1. Mean and SD are circular.", 299, 382, SECONDARY)


def draw_population_dashboard(screen: pygame.Surface, cells: list[ProtoCell], scale: float = 1.0) -> None:
    """Standalone entry point. The viewer retains a dashboard for repeated frames."""
    PopulationDashboard().draw(screen, cells, scale, (id(cells),))
