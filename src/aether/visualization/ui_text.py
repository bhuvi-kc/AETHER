"""Fit one line of UI copy to a measured pixel box."""

from collections.abc import Callable

import pygame


def fit_line(value: str, font: pygame.font.Font, smaller: Callable[[int], pygame.font.Font],
             size: int, width: int, height: int) -> tuple[str, pygame.font.Font]:
    """Prefer the full label at a readable size, then fit an ellipsis if necessary."""
    fallback = None
    floor = max(1, round(size * 0.74))
    for candidate_size in range(size, 0, -1):
        candidate = font if candidate_size == size else smaller(candidate_size)
        measured_width, measured_height = candidate.size(value)
        if measured_height > height:
            continue
        fallback = candidate
        if measured_width <= width:
            return value, candidate
        if candidate_size <= floor:
            break
    if fallback is None or fallback.size("…")[0] > width:
        return "", font

    # Labels are short. Measure the shortened text with the same font used to draw it.
    for end in range(len(value) - 1, -1, -1):
        shortened = value[:end].rstrip() + "…"
        if fallback.size(shortened)[0] <= width:
            return shortened, fallback
    return "", fallback
