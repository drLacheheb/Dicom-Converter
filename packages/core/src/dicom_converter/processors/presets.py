from dataclasses import dataclass


@dataclass(frozen=True)
class WindowPreset:
    name: str
    center: float
    width: float


CT_WINDOW_PRESETS: dict[str, WindowPreset] = {
    "brain": WindowPreset(name="brain", center=40.0, width=80.0),
    "subdural": WindowPreset(name="subdural", center=75.0, width=215.0),
    "bone": WindowPreset(name="bone", center=300.0, width=1500.0),
    "lung": WindowPreset(name="lung", center=-600.0, width=1500.0),
    "soft-tissue": WindowPreset(name="soft-tissue", center=50.0, width=350.0),
    "abdomen": WindowPreset(name="abdomen", center=40.0, width=400.0),
    "liver": WindowPreset(name="liver", center=60.0, width=150.0),
}


def get_window_preset(name: str) -> WindowPreset:
    key = name.strip().lower()
    preset = CT_WINDOW_PRESETS.get(key)
    if preset is None:
        valid = ", ".join(sorted(CT_WINDOW_PRESETS))
        raise ValueError(f"Unknown window preset '{name}'. Available presets: {valid}")
    return preset
