from __future__ import annotations

MIN_READING = 0.02
MAX_READING = 0.60


def volumetric_to_swi(reading: float, wilting_point: float, field_capacity: float) -> float:
    if not wilting_point < field_capacity:
        raise ValueError(f"wilting point ({wilting_point}) must be below field capacity ({field_capacity})")
    if not MIN_READING <= reading <= MAX_READING:
        raise ValueError(
            f"enter the probe reading as a fraction of volume between {MIN_READING} and {MAX_READING} "
            f"(for 25 %, type 0.25); got {reading}"
        )
    return (reading - wilting_point) / (field_capacity - wilting_point)
