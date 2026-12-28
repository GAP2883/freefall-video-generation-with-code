"""Composable, bounded FFmpeg finishing and visual-effect filters for FCE v8."""
from __future__ import annotations

ALLOWED={"rain","snow","embers","film_grain","vignette","warm_grade","cool_grade"}


def build_effect_filters(effects: list[str], width: int, height: int) -> str:
    """Return conservative FFmpeg filters for selected lightweight effects."""
    if not isinstance(effects,list) or any(x not in ALLOWED for x in effects):
        raise ValueError(f"effects must be selected from {sorted(ALLOWED)}")
    if not (320<=width<=1280 and 180<=height<=720):
        raise ValueError("Effect canvas exceeds phone-safe bounds.")
    filters=[]
    if "rain" in effects:
        filters += ["drawbox=x='mod(t*190+w*0.31,w)':y='mod(t*260+h*0.13,h)'"
                    ":w=1:h=9:color=0xB8D9E8@0.36:t=fill"]
    if "snow" in effects:
        for speed,x,y in ((22,.17,.25),(15,.53,.48),(28,.81,.66),(11,.34,.78)):
            filters += [f"drawbox=x='mod(t*{speed}+w*{x},w)':"
                        f"y='mod(t*{speed*2}+h*{y},h)':w=2:h=2:"
                        "color=white@0.55:t=fill"]
    if "embers" in effects:
        for speed,x,y in ((9,.21,.75),(13,.58,.83),(7,.77,.68)):
            filters += [f"drawbox=x='mod(t*{speed}+w*{x},w)':"
                        f"y='h*{y}-mod(t*{speed*2},h*.22)':w=3:h=3:"
                        "color=0xFF9A45@0.62:t=fill"]
    if "film_grain" in effects: filters += ["noise=alls=3:allf=t+u"]
    if "vignette" in effects: filters += ["vignette=PI/5"]
    if "warm_grade" in effects: filters += ["colorbalance=rs=.025:bs=-.018"]
    if "cool_grade" in effects: filters += ["colorbalance=bs=.025:rs=-.018"]
    return ",".join(filters)
