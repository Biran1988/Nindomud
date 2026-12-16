"""Repair of individual durable items before destructive wear."""
import equipment_durability
import tool_durability

def broken(item, proto):
    if not proto:
        return False
    if proto.get("item_type") == "tool":
        return tool_durability.uses_left(item)[0] == 0
    state = equipment_durability.state(proto)
    return state is not None and state[0] == 0

def return_to_inventory(session, item):
    """A forced unequip must never destroy an item, even at the slot limit."""
    import inventory
    ok, _ = inventory.add_item(session.player.inventory, item)
    if not ok:
        session.player.inventory.append(item)
        session.send("Your inventory is full; the damaged item is safely retained in an overflow slot.")

def tool_recipe(item):
    import data_crafting
    base = tool_durability.base_name(item).casefold()
    for (kind,tier), name in data_crafting.TOOL_NAMES.items():
        if name.casefold() == base:
            recipe = data_crafting.TOOL_RECIPES[tier]
            return [recipe["wood"], recipe["ingot"]]
    if base == "a kindling fishing rod":
        return ["A Bundle of Kindling"]
    if base in {"a copper hoe","a copper cooking pot","a copper chisel","a copper axe","a copper pickaxe"}:
        return ["A Copper Ingot"]
    # Existing legacy tool prototypes may have their own explicitly declared recipe.
    return []

def ingredients(item, proto):
    import data_crafting
    if proto.get("item_type") == "tool":
        return tool_recipe(item) or list(proto.get("repair_materials", ()))
    result = []
    for name in dict.fromkeys(proto.get("craft_materials", ())):
        if name in data_crafting.FABRICS:
            result.append(data_crafting.FABRICS[name]["name"])
        elif name in data_crafting.EQUIPMENT_METAL_TIERS.values():
            result.append({"iron ingot":"An Iron Ingot","steel ingot":"A Steel Ingot",
                           "chakra steel ingot":"A Chakra Steel Ingot"}[name])
        else:
            return []
    return result

def command(session, args):
    if args and args[0].casefold() == "bridge":
        import bridge_events
        bridge_events.command(session, ["give", *(args[1:] or ["wood"])])
        return
    import commands
    import jobs
    import inventory
    import storage
    import world_autosave
    player = session.player
    if not args:
        session.send("Usage: repair <carried item>. Remove worn gear before repairing it.")
        return
    if session.is_busy() or getattr(session,"combat_target",None) or getattr(session,"pvp_target",None):
        session.send("You cannot repair while busy or fighting.")
        return
    item = commands.find_indexed_item(" ".join(args).casefold(), player.inventory)
    if item is None:
        session.send("Carry the item you want to repair.")
        return
    proto = commands._find_object_prototype_by_name(item)
    if not proto:
        session.send("This item has no known repair recipe.")
        return
    if proto.get("destroyed_by_wear"):
        session.send("That item was destroyed and cannot be repaired.")
        return
    is_tool = proto.get("item_type") == "tool"
    def current():
        return tool_durability.uses_left(item) if is_tool else equipment_durability.state(proto)
    state = current()
    if state is None:
        session.send("This item does not use repairable durability.")
        return
    if state[0] >= state[1]:
        session.send("That item is already at full durability.")
        return
    recipe = ingredients(item, proto)
    if not recipe:
        session.send("This item has no known repair recipe.")
        return
    def available():
        remaining = list(player.inventory)
        found = []
        for name in recipe:
            match = next((x for x in remaining if x.casefold() == name.casefold()), None)
            if match is None:
                return None
            remaining.remove(match)
            found.append(match)
        return found
    if available() is None:
        session.send("Repair requires " + " and ".join(recipe) + ".")
        return
    if not jobs.try_deduct_action_stamina(player):
        session.send("You don't have enough stamina.")
        return
    def resolve():
        if (item not in player.inventory or commands._find_object_prototype_by_name(item) is not proto
                or getattr(session,"combat_target",None) or getattr(session,"pvp_target",None)):
            session.send("Repair cancelled.")
            return
        material_items = available()
        condition = current()
        if not material_items or condition is None or proto.get("destroyed_by_wear") or condition[0] >= condition[1]:
            session.send("Repair cancelled; the item or materials have changed.")
            return
        for material in material_items:
            inventory.remove_carried(player, material)
        if is_tool:
            pos = player.inventory.index(item)
            player.inventory[pos] = tool_durability.with_uses(item, condition[1], condition[1])
        else:
            proto["durability"] = condition[1]
            proto["max_durability"] = condition[1]
            world_autosave.mark_dirty()
        storage.save_player(player)
        session.send(f"You repair {commands.rarity_colored_name(item)} to full durability ({condition[1]:,}).")
    session.send("You begin repairing " + commands.rarity_colored_name(item) + "...")
    session.start_timed_action("repair", 6.0, resolve)
