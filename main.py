"""
Entry point. Run with:  python3 main.py
Then connect with:      telnet localhost 4000
"""

import asyncio

import storage
import content
from server import run_server
from config import ADMIN_NAME


def main():
    storage.ensure_dirs()
    # Restore globally saved room colors before anyone can enter the MUD.
    import ui_palette
    ui_palette.load()
    import village_world_migration
    village_world_migration.install_once()
    import local_exam_migration
    local_exam_migration.install_once()
    import village_npc_audit
    village_npc_audit.install_once()
    import village_shop_roads
    village_shop_roads.install_once()
    import country_forest_layout
    country_forest_layout.install_once()
    import regional_temples
    regional_temples.install_once()
    import mainland_road_names
    mainland_road_names.undo_local_names_once()
    import mainland_landmarks
    mainland_landmarks.install_once()
    import civilian_towns
    civilian_towns.install_once()
    import raichek_fabrics
    try:
        raichek_fabrics.install_once()
    except ValueError as error:
        print(f"[Raichek] Installation safely skipped: {error}")
    import kinto_tools
    try:
        kinto_tools.install_once()
    except ValueError as error:
        print(f"[Kinto] Installation safely skipped: {error}")
    import mainland_high_level
    mainland_high_level.install_once()
    import naruto_bridge
    naruto_bridge.install_once()
    import sound_five_forest
    sound_five_forest.install_once()
    import warring_states
    warring_states.install_once()
    import turtle_island
    turtle_island.install_once()
    import tengu_island
    tengu_island.install_once()
    import country_runtime
    country_runtime.remove_chunin_borders_once()
    import summon_hideouts
    summon_hideouts.install_once()
    import mainland_properties
    try:
        mainland_properties.install_once()
    except ValueError as error:
        print(f"[Mainland properties] Installation safely skipped: {error}")
    content.populate()
    # Merge the commissioned VNUM 45-669 forest into existing /data once.
    import forest_of_death_grid
    # The commissioned snapshot already includes the existing Leaf trial.
    # Do not run legacy one-time installers over those saved builder rooms.
    if not village_world_migration.installed():
        forest_of_death_grid.install_once()
        forest_of_death_grid.install_final_room_once()
    import country_runtime
    import roadside_encounters
    if not country_runtime.installed():
        # Merge the mainland highway and country gates into the existing /data
        # only once, just like the Forest of Death. Never replace existing
        # builder rooms or a previously occupied gate exit.
        import mainland_roads
        try:
            mainland_roads.ensure_live_mainland_area()
        except mainland_roads.RoadInstallationError as error:
            print(f"[Mainland roads] Area kept unchanged: {error}")
        try:
            mainland_roads.install_once()
        except mainland_roads.RoadInstallationError as error:
            # An existing room or exit is never replaced by the installer.
            print(f"[Mainland roads] Installation skipped: {error}")
        # A prior one-time marker does not guarantee all saved road rooms survived.
        # Repair the generated highway and just the missing exits at the existing
        # Leaf/Anki village entry rooms; never replace a regular village room.
        import mainland_recovery
        try:
            result = mainland_recovery.repair_missing_roads()
            if result["updated_rooms"]:
                print(f"[Mainland roads] Repaired {result['updated_rooms']} rooms "
                      f"({result['restored_rooms']} missing, "
                      f"{result['replaced_unfinished']} unfinished).")
            for warning in result["unavailable"]:
                print(f"[Mainland roads] Unavailable entry: {warning}")
        except mainland_recovery.RoadRecoveryError as error:
            print(f"[Mainland roads] Repair safely skipped: {error}")
        # Expand the same reserved mainland area with one-time camp/inn additions.
        # This does not touch the changes board or replace unrelated /data.
        import roadside_encounters
        try:
            roadside_encounters.install_once()
        except roadside_encounters.RoadsideInstallationError as error:
            print(f"[Roadside encounters] Installation skipped: {error}")
        try:
            repaired = roadside_encounters.repair_missing()
            if any(repaired.values()):
                print(f"[Roadside encounters] Restored: {repaired}")
        except roadside_encounters.RoadsideInstallationError as error:
            print(f"[Roadside encounters] Repair safely skipped: {error}")
    elif not village_world_migration.installed():
        # Expansion metadata is not proof that its shortened highway survived.
        import shortened_road_recovery
        try:
            restored = shortened_road_recovery.restore(country_runtime._load_meta())
            if restored:
                print(f"[Mainland roads] Restored {restored} shortened road/border records.")
                roadside_encounters.repair_missing()
        except (country_runtime.ExpansionError, roadside_encounters.RoadsideInstallationError) as error:
            print(f"[Mainland roads] Repair safely skipped: {error}")
    # Live Iron Ascension: 250 transfer-only floors in 30501-31500, with
    # one hidden entrance off the Grassland Border Trail (room 20674).
    import iron_ascension
    try:
        iron_ascension.install()
        iron_ascension.install_entrance()
    except iron_ascension.IronAscensionError as error:
        print(f"[Iron Ascension] Installation/entrance safely skipped: {error}")
    try:
        if country_runtime.install_or_restore():
            print("[Countries] Expansion installed; country areas are live.")
    except country_runtime.ExpansionError as error:
        print(f"[Countries] Installation safely skipped: {error}")
    mainland_road_names.install()
    import areas
    activated = areas.activate_all_existing_once()
    if activated:
        print(f"[Areas] Released {activated} existing prototype areas.")
    import village_postal
    village_postal.ensure_all()
    import chunin_exam
    import exam_encounters
    exam_encounters.install()
    chunin_exam.ensure_proctor()
    import commands
    commands.COMMANDS["inn"] = roadside_encounters.cmd_inn
    commands.COMMANDS["ascension"] = iron_ascension.command
    import seasonal_events
    seasonal_events.sync_visitors()
    from world import reconcile_apartment_ownership
    reconcile_apartment_ownership()
    # Restore existing player-bound lost items without modifying world files.
    import roadside_item_missions
    roadside_item_missions.restore_active_items()
    # Enforce saved gate-guard shifts immediately on boot (before the first
    # scheduled pulse). Existing door links and area data are respected.
    import npc_schedules
    npc_schedules.apply_all()
    # Money piles have their own automatic ledger; never replace world/area saves.
    import currency_piles
    currency_piles.restore_piles()
    # Player preferences are persistent: never reset saved config choices on boot.
    import help_system
    help_system.seed_default_help()
    if not storage.account_exists(ADMIN_NAME):
        print(f"No '{ADMIN_NAME}' account found yet. Connect and log in as "
              f"'{ADMIN_NAME}' to create the primary administrator password.")
    try:
        asyncio.run(run_server())
    except KeyboardInterrupt:
        print("\nServer shutting down.")


if __name__ == "__main__":
    import sys
    if sys.argv[1:] == ["--preflight"]:
        # Reboot validates the installed source in a fresh interpreter
        # before disconnecting any players.
        import session
        import combat
        import commands
        import help_system
        import jutsu_colors
        import mangekyo_discovery
        import mainland_roads
        import iron_ascension
        import country_runtime
    else:
        main()
