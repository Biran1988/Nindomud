"""Durability of uniquely forged weapons and armor.

Equipment is tracked by its unique object prototype (not an item-name suffix).
Only uniquely crafted weapons/armor receive wear. The prototype is already
one-per-unique-name and saved in world_state.json.
"""
import random

MATERIAL_DURABILITY = {
    "iron ingot": 2500,
    "steel ingot": 5000,
    "chakra steel ingot": 10000,
}
ARMOR_WEAR_CHANCE = 10  # one chance per landed melee attack, not per worn piece


def maximum(proto):
    materials = proto.get("craft_materials") or ()
    if proto.get("item_type") not in ("weapon", "armor") or not materials:
        return 0
    material = str(materials[0]).lower()
    import data_crafting
    base = MATERIAL_DURABILITY.get(material, 0) or data_crafting.FABRICS.get(material, {}).get("durability", 0)
    import craft_quality
    # Preserve original durability for pre-removal gear; new crafts have no pattern.
    legacy_factor = {"tempered": 150, "refined": 80}.get(proto.get("craft_pattern"), 100)
    if legacy_factor != 100:
        quality_factor = craft_quality.QUALITIES.get(proto.get("craft_quality"), (100, 100))[1]
        base = max(1, (base * quality_factor * legacy_factor + 5000) // 10000) if base > 0 else 0
    else:
        base = craft_quality.scale(base, proto.get("craft_quality"), durability=True)
    return base * (2 if proto.get("gem_inlay") == "diamond" else 1)


def state(proto):
    """(remaining, maximum), including older forged items without fields."""
    cap = maximum(proto)
    if not cap:
        return None
    top = int(proto.get("max_durability") or cap)
    remaining = int(proto.get("durability", top))
    # Preserve the percentage of wear on old Diamond-inlaid gear. An old
    # 500/2500 weapon becomes 1000/5000, not a fully repaired weapon.
    # Subsequent wear events persist the converted values exactly once.
    if proto.get("gem_inlay") == "diamond" and top < cap:
        remaining = round(remaining * cap / max(1, top))
        top = cap
    return max(0, min(remaining, top)), max(1, top)


def initialise(proto):
    maximum_uses = maximum(proto)
    if maximum_uses:
        proto["max_durability"] = maximum_uses
        proto["durability"] = maximum_uses


def _forged_item(item_name, expected_type):
    import olc
    import crafted_identity
    linked = (crafted_identity.resolve(item_name) if crafted_identity.marked(item_name)
              else crafted_identity.legacy_match(item_name))
    if linked and linked[1].get("item_type") == expected_type and maximum(linked[1]):
        return linked
    return None, None


def wear_weapon(session):
    """Wear the actually used wielded weapon once per landed attack."""
    return _wear(session, "wielded", "weapon")


def wear_armor(session):
    """A landed enemy melee hit has a 10% chance to wear one armor piece."""
    import olc
    worn = [(slot, name) for slot, name in session.player.equipment.items()
            if slot in olc.ARMOR_WEAR_LOCATIONS and name
            and _forged_item(name, "armor")[1] is not None]
    if not worn or random.randint(1, 100) > ARMOR_WEAR_CHANCE:
        return False
    slot, _ = random.choice(worn)
    return _wear(session, slot, "armor")


def _wear(session, slot, expected_type):
    import olc
    import storage
    import world_autosave
    item = session.player.equipment.get(slot)
    if not item:
        return False
    vnum, proto = _forged_item(item, expected_type)
    if proto is None:
        return False
    remaining, max_uses = state(proto)
    remaining = max(0, remaining - 1)
    proto["max_durability"] = max_uses
    proto["durability"] = remaining
    if remaining:
        if remaining <= max(10, max_uses // 20) and remaining % 10 == 0:
            session.send(f"&Y{item} is badly worn ({remaining:,} durability remaining).&x")
    else:
        # Preserve the unique prototype, identity, enchantment and stats.
        import commands
        import item_repair
        commands._apply_equipment_stat_bonuses(session.player, item, sign=-1)
        session.player.equipment.pop(slot, None)
        item_repair.return_to_inventory(session, item)
        session.send(f"&RYour {commands.rarity_colored_name(item)} reaches zero durability and is removed to your inventory. Repair it before wearing it again.&x")
    world_autosave.mark_dirty()
    if remaining == 0:
        storage.save_player(session.player)
    return True
