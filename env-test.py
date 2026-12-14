"""
Populate FloorPlan204 (iTHOR living room) with as many diverse objects as possible,
preferring to place them on tables / sofas / shelves / platforms.

Requires: pip install ai2thor   (tested against the 5.x API)
"""

import random
from collections import Counter, defaultdict

from ai2thor.controller import Controller

SEED = 42
random.seed(SEED)

SCENE = "FloorPlan204"

# --------------------------------------------------------------------------- #
# Configuration
# --------------------------------------------------------------------------- #

# Object types we'd LIKE more of. InitialRandomSpawn can only duplicate types that
# exist in the scene's object pool, so missing types are silently skipped.
WISHLIST_TYPES = {
    "Apple": 3, "Bowl": 3, "Box": 3, "Book": 5, "BaseballBat": 1,
    "BasketBall": 1, "Bread": 2, "ButterKnife": 2, "Candle": 3,
    "CD": 3, "CellPhone": 3, "Cloth": 2, "CreditCard": 3, "Cup": 4,
    "DishSponge": 1, "Egg": 2, "Fork": 2, "HandTowel": 1, "Kettle": 1,
    "KeyChain": 3, "Knife": 2, "Laptop": 2, "Lettuce": 1, "Mug": 4,
    "Newspaper": 3, "Pan": 1, "Pen": 4, "Pencil": 4, "PepperShaker": 2,
    "Pillow": 5, "Plate": 4, "Pot": 1, "Potato": 2, "RemoteControl": 4,
    "SaltShaker": 2, "SoapBottle": 1, "Spatula": 1, "Spoon": 3,
    "SprayBottle": 1, "Statue": 3, "TableTopDecor": 3, "TeddyBear": 1,
    "TennisRacket": 1, "TissueBox": 3, "Tomato": 2, "Towel": 1,
    "Vase": 4, "Watch": 3, "WateringCan": 1, "WineBottle": 2,
    "Mirror": 0,  # example of "not wanted"; count 0 is skipped
}

# Surfaces we want objects on, in rough order of preference.
PREFERRED_RECEPTACLES = [
    "CoffeeTable", "DiningTable", "SideTable", "Sofa", "ArmChair", "Ottoman",
    "TVStand", "Desk", "Dresser", "Shelf", "Stool", "Chair", "Bench",
    "CounterTop", "Cabinet",
]

# Which object types prefer which surfaces (soft preference, falls back to any).
AFFINITY = {
    "Pillow": ["Sofa", "ArmChair", "Ottoman"],
    "TeddyBear": ["Sofa", "ArmChair"],
    "Cloth": ["Sofa", "ArmChair", "Ottoman"],
    "Towel": ["Sofa", "ArmChair", "Ottoman"],
    "RemoteControl": ["CoffeeTable", "SideTable", "TVStand", "Sofa"],
    "Newspaper": ["CoffeeTable", "SideTable", "Sofa"],
    "Book": ["CoffeeTable", "SideTable", "Shelf", "Desk"],
    "Laptop": ["CoffeeTable", "DiningTable", "Desk", "Sofa"],
    "CellPhone": ["CoffeeTable", "SideTable", "Sofa", "Desk"],
    "Plate": ["DiningTable", "CoffeeTable"],
    "Bowl": ["DiningTable", "CoffeeTable", "SideTable"],
    "Cup": ["DiningTable", "CoffeeTable", "SideTable"],
    "Mug": ["DiningTable", "CoffeeTable", "SideTable", "Desk"],
    "Fork": ["DiningTable"], "Knife": ["DiningTable"],
    "Spoon": ["DiningTable"], "ButterKnife": ["DiningTable"],
    "Apple": ["DiningTable", "CoffeeTable"], "Tomato": ["DiningTable"],
    "Potato": ["DiningTable"], "Bread": ["DiningTable"], "Egg": ["DiningTable"],
    "Lettuce": ["DiningTable"],
    "Vase": ["SideTable", "TVStand", "Shelf", "Dresser", "CoffeeTable"],
    "Statue": ["Shelf", "TVStand", "SideTable", "Dresser"],
    "TableTopDecor": ["Shelf", "TVStand", "SideTable"],
    "Candle": ["SideTable", "CoffeeTable", "Shelf"],
    "CD": ["TVStand", "Shelf", "CoffeeTable"],
    "KeyChain": ["SideTable", "CoffeeTable", "TVStand"],
    "CreditCard": ["SideTable", "CoffeeTable", "Desk"],
    "Watch": ["SideTable", "Dresser", "CoffeeTable"],
    "Pen": ["Desk", "SideTable", "CoffeeTable"],
    "Pencil": ["Desk", "SideTable", "CoffeeTable"],
    "TissueBox": ["SideTable", "CoffeeTable", "TVStand"],
}

MIN_SPACING = 0.14          # metres between placed objects on the same surface
PLACE_ATTEMPTS_PER_OBJ = 12 # how many candidate points to try per object
MAX_DUPLICATES_PER_TYPE = 5 # safety cap


# --------------------------------------------------------------------------- #
# Helpers
# --------------------------------------------------------------------------- #

def objects(controller):
    return controller.last_event.metadata["objects"]


def ok(controller):
    return controller.last_event.metadata["lastActionSuccess"]


def type_counts(controller, pickupable_only=False):
    objs = objects(controller)
    if pickupable_only:
        objs = [o for o in objs if o["pickupable"]]
    return Counter(o["objectType"] for o in objs)


def duplicate_objects(controller):
    """Phase 1: create duplicates of pickupable types via InitialRandomSpawn."""
    existing = type_counts(controller, pickupable_only=True)
    print(f"[init] pickupable types already in scene: {dict(existing)}")

    # Duplicates of existing pickupable types
    dup_request = {}
    for t, n in existing.items():
        dup_request[t] = min(MAX_DUPLICATES_PER_TYPE, max(2, n))

    # Merge wishlist (target total count - what already exists)
    for t, target in WISHLIST_TYPES.items():
        if target <= 0:
            continue
        need = max(0, target - existing.get(t, 0))
        dup_request[t] = max(dup_request.get(t, 0), min(need, MAX_DUPLICATES_PER_TYPE))

    dup_request = {t: c for t, c in dup_request.items() if c > 0}
    payload = [{"objectType": t, "count": c} for t, c in dup_request.items()]

    controller.step(
        action="InitialRandomSpawn",
        randomSeed=SEED,
        forceVisible=False,
        numPlacementAttempts=30,
        placeStationary=True,
        numDuplicatesOfType=payload,
        excludedReceptacles=["Floor"],  # keep things off the floor where possible
    )
    if not ok(controller):
        print("[warn] InitialRandomSpawn failed:",
              controller.last_event.metadata["errorMessage"])
        # Retry with a smaller, safer request (only existing types)
        payload = [{"objectType": t, "count": 2} for t in existing]
        controller.step(
            action="InitialRandomSpawn", randomSeed=SEED, forceVisible=False,
            numPlacementAttempts=30, placeStationary=True,
            numDuplicatesOfType=payload, excludedReceptacles=["Floor"],
        )
    print(f"[init] total objects after duplication: {len(objects(controller))}")


def build_surface_cache(controller):
    """Query candidate placement points above every preferred receptacle."""
    cache = {}
    for o in objects(controller):
        if o["objectType"] in PREFERRED_RECEPTACLES and o["receptacle"]:
            controller.step(
                action="GetSpawnCoordinatesAboveReceptacle",
                objectId=o["objectId"],
                anywhere=True,
            )
            if ok(controller) and controller.last_event.metadata["actionReturn"]:
                pts = list(controller.last_event.metadata["actionReturn"])
                random.shuffle(pts)
                cache[o["objectId"]] = {"type": o["objectType"], "points": pts}
    print("[surfaces] usable receptacles:",
          {v["type"] + f"({len(v['points'])}pts)" for v in cache.values()})
    return cache


def _dist(a, b):
    return ((a["x"] - b["x"]) ** 2 + (a["z"] - b["z"]) ** 2) ** 0.5


def candidate_receptacles(obj_type, cache):
    """Order receptacles: affinity first, then remaining preferred surfaces."""
    ids_by_type = defaultdict(list)
    for rid, v in cache.items():
        ids_by_type[v["type"]].append(rid)
    for lst in ids_by_type.values():
        random.shuffle(lst)

    ordered = []
    for t in AFFINITY.get(obj_type, []):
        ordered += ids_by_type.get(t, [])
    for t in PREFERRED_RECEPTACLES:
        for rid in ids_by_type.get(t, []):
            if rid not in ordered:
                ordered.append(rid)
    return ordered


def place_on_surfaces(controller, cache):
    """Phase 2: move every pickupable object onto a table / sofa / shelf."""
    used_points = defaultdict(list)  # receptacleId -> [points taken]
    placed, failed = [], []

    pickupables = [o for o in objects(controller) if o["pickupable"]]
    random.shuffle(pickupables)

    for obj in pickupables:
        success = False
        tried = 0
        for rid in candidate_receptacles(obj["objectType"], cache):
            for pt in cache[rid]["points"]:
                if tried >= PLACE_ATTEMPTS_PER_OBJ:
                    break
                if any(_dist(pt, u) < MIN_SPACING for u in used_points[rid]):
                    continue
                tried += 1
                controller.step(
                    action="PlaceObjectAtPoint",
                    objectId=obj["objectId"],
                    position={"x": pt["x"], "y": pt["y"], "z": pt["z"]},
                )
                if ok(controller):
                    used_points[rid].append(pt)
                    placed.append((obj["objectId"], cache[rid]["type"]))
                    success = True
                    break
            if success or tried >= PLACE_ATTEMPTS_PER_OBJ:
                break
        if not success:
            failed.append(obj["objectId"])

    print(f"[place] placed on surfaces: {len(placed)} | not placed: {len(failed)}")
    return placed, failed


def fallback_random_spawn(controller, failed_ids):
    """Phase 3: anything that couldn't be put on a preferred surface gets a random
    valid spot (not necessarily a table) so nothing is left floating/overlapping."""
    if not failed_ids:
        return
    controller.step(
        action="InitialRandomSpawn",
        randomSeed=SEED + 1,
        forceVisible=False,
        numPlacementAttempts=40,
        placeStationary=True,
    )
    print("[fallback] random re-spawn executed, success =", ok(controller))


def settle_physics(controller, steps=5):
    for _ in range(steps):
        controller.step(action="Pass")


def report(controller):
    objs = objects(controller)
    pick = [o for o in objs if o["pickupable"]]
    print("\n================ SCENE SUMMARY ================")
    print(f"Total objects        : {len(objs)}")
    print(f"Pickupable objects   : {len(pick)}")
    print(f"Distinct types       : {len(set(o['objectType'] for o in objs))}")
    print("Pickupable by type   :", dict(Counter(o['objectType'] for o in pick)))

    on_surface = Counter()
    for o in pick:
        for parent in (o.get("parentReceptacles") or []):
            on_surface[parent.split("|")[0]] += 1
    print("Objects per surface  :", dict(on_surface))
    print("Other interactables  :",
          {k: sum(1 for o in objs if o[k]) for k in
           ("openable", "toggleable", "breakable", "sliceable", "cookable",
            "dirtyable", "canFillWithLiquid", "moveable")})


def interactive_movement(controller):
    """Accept movement commands in the terminal until the user quits."""
    actions = {
        "w": "MoveAhead",
        "s": "MoveBack",
        "a": "MoveLeft",
        "d": "MoveRight",
        "j": "RotateLeft",
        "l": "RotateRight",
    }
    print("\n[controls] W/A/S/D move, J/L turn, Q quit")

    while True:
        command = input("Move: ").strip().lower()
        if command in ("q", "quit"):
            break
        action = actions.get(command)
        if action is None:
            print("[controls] Use W/A/S/D to move, J/L to turn, or Q to quit.")
            continue

        controller.step(action=action)
        if ok(controller):
            print(f"[move] {action}")
        else:
            print(f"[move] {action} failed:",
                  controller.last_event.metadata["errorMessage"])


# --------------------------------------------------------------------------- #
# Main
# --------------------------------------------------------------------------- #

def main():
    controller = Controller(
        scene=SCENE,
        gridSize=0.25,
        width=800,
        height=600,
        fieldOfView=90,
        snapToGrid=True,
        renderDepthImage=False,
        renderInstanceSegmentation=False,
    )

    print(f"Loaded {SCENE} with {len(objects(controller))} objects")

    duplicate_objects(controller)               # Phase 1
    cache = build_surface_cache(controller)     # find tables/sofas/shelves etc.
    _, failed = place_on_surfaces(controller, cache)  # Phase 2
    fallback_random_spawn(controller, failed)   # Phase 3
    settle_physics(controller)
    report(controller)
    interactive_movement(controller)

    return controller


if __name__ == "__main__":
    c = main()
    # c.stop()   # uncomment when finished