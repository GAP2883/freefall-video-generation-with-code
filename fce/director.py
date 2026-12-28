"""Deterministic storyboard director helpers for FCE v7."""
from __future__ import annotations
from copy import deepcopy


def direct_storyboard(plan: dict) -> dict:
    """Return a director-enriched copy with shot grammar and continuity metadata.

    This is a rule-based assistant, not an LLM or semantic script understanding.
    """
    result=deepcopy(plan)
    scenes=result.get("scenes",[])
    previous_location=None
    for si,scene in enumerate(scenes):
        heading=(str(scene.get("heading",""))+" "+str(scene.get("location",""))).lower()
        shots=scene.get("shots",[])
        for ji,shot in enumerate(shots):
            text=" ".join(str(shot.get(k,"")) for k in ("visual_description","action","shot_type")).lower()
            if ji==0:
                shot.setdefault("shot_type","ESTABLISHING")
                shot["director_camera"]="slow_dolly_in"
            elif any(k in text for k in ("face","expression","emotion","dialogue")):
                shot["shot_type"]="CLOSE_UP"; shot["director_camera"]="gentle_push_in"
            elif any(k in text for k in ("walk","run","journey","travel")):
                shot["shot_type"]="WIDE"; shot["director_camera"]="tracking"
            else:
                shot["director_camera"]="slow_lateral_drift"
            shot["continuity"]={"scene_index":si,"shot_index":ji,
                                "location_continues":previous_location==scene.get("location")}
            shot.setdefault("render_mode","PARALLAX")
        previous_location=scene.get("location")
    result.setdefault("creative_direction",{})["director_mode"]="rule_based_v1"
    result.setdefault("production_notes",[]).append(
        "Director metadata is heuristic; review shot choices and continuity before production."
    )
    return result
