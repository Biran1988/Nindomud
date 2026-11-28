"""Personal village loyalty uses the existing persisted reputation dictionary."""
import data_villages

# (reputation threshold, rank, mission XP/Ryo bonus, home NPC shop discount)
TIERS = ((500, "Village Hero", 20, 15), (250, "Honored", 15, 10),
         (100, "Trusted", 10, 5), (25, "Recognized", 5, 2),
         (0, "Neutral", 0, 0))

def tier(player):
    score = getattr(player, "village_reputation", {}).get(player.village, 0)
    if score < 0:
        return ("Distrusted", 0, 0)
    return next((label, reward, discount) for minimum, label, reward, discount in TIERS
                if score >= minimum)

def mission_multiplier(player):
    return (100 + tier(player)[1]) / 100

def shop_price(player, base):
    """Only ordinary NPC purchases in the player's own registered village."""
    discount = tier(player)[2]
    if not discount or base <= 0:
        return base
    import areas
    area = areas.find_area_for_vnum(player.room_vnum)
    info = data_villages.VILLAGES.get(player.village, {})
    names = {player.village, info.get("area_key"), info.get("village_name")}
    names = {name.casefold() for name in names if isinstance(name, str)}
    if not area or area.name.casefold() not in names:
        return base
    return max(1, (int(base) * (100 - discount) + 99) // 100)

def command(session, args):
    player = session.player
    label, bonus, discount = tier(player)
    score = getattr(player, "village_reputation", {}).get(player.village, 0)
    name = data_villages.VILLAGES.get(player.village, {}).get("village_name", player.village)
    session.send(f"&W{name} reputation:&x {score} ({label})\n"
                 f"Mission XP and Ryo bonus: +{bonus}%\n"
                 f"Home village NPC shop discount: {discount}%\n"
                 "Complete village missions to earn +5 reputation each. "
                 "Thresholds: 25 Recognized, 100 Trusted, 250 Honored, 500 Village Hero.")
