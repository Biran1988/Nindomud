"""Player-facing job reference derived from the live profession tables."""

def _tool_lines(tools):
    return "\n".join(f"  {t.title()}: job level {info['required_level']}" + (f", resources through level {info['max_resource_level']}" if 'max_resource_level' in info else '') for t,info in tools.items())


def guide(job):
    import fishing, mining, lumberjack, farming, cooking, gemcutter
    if job in ('fishing','mining','lumberjack'):
        mod, tools, terrain, verb = {'fishing':(fishing,fishing.RODS,'ocean, river, lake or swamp','FISH'), 'mining':(mining,mining.PICKAXES,'mountain','MINE'), 'lumberjack':(lumberjack,lumberjack.AXES,'forest','CHOP')}[job]
        body=f"Hold an eligible tool in a {terrain} biome; use {verb}. Both job level and tool resource range matter.\n\nTool requirements:\n"+_tool_lines(tools)+"\n\nResource | minimum job level | base XP\n"+'\n'.join(f"  {n.title()} | {lvl} | {xp}" for n,lvl,w,xp in mod.FIND_TABLE)
        if job=='fishing': body+='\nThe finest rod catches Koi and Leviathan only.'
        if job=='mining': body+='\nGem drops are disabled. SMELT converts matching ores to ingots at Mining 1/20/50; held tool or furnace, no fuel.'
        if job=='lumberjack': body+='\nThe finest axe only gathers Elder Oak, Ancient Heartwood and Yew.'
    elif job=='farming':
        body='Buy seeds, hold a hoe in plains, PLANT <crop>, then HARVEST when mature. Ten persistent plots; XP on harvest. No tool needed at harvest.\n\nTool requirements:\n'+_tool_lines(farming.HOES)+'\n\nCrop | minimum job level | growth minutes | base XP | seed price\n'+'\n'.join(f'  {k.title()} | {v[1]} | {v[2]//60} | {v[3]} | {v[4]} ryo' for k,v in farming.CROPS.items())
    elif job=='cooking':
        body='COOK <raw ingredient>. Hold a pot or use your own apartment kitchen. No fuel. Every listed recipe unlocks at Cooking 1; better pots reduce burning.\n\nTool requirements:\n'+_tool_lines(cooking.POTS)+'\n\nRaw ingredient -> cooked dish | base XP\n'+'\n'.join(f"  {raw.title()} -> {v['dish']} | {cooking.COOKING_XP[raw]}" for raw,v in cooking.INGREDIENTS.items())
    elif job=='gemcutter':
        body='GEMCUT <raw gem> with an eligible held chisel. New gem drops and weapon/armor inlays are disabled; existing gems remain usable, including Diamond tool inlays.\n\nTool requirements:\n'+_tool_lines(gemcutter.CHISELS)+'\n\nRaw gem -> cut gem | minimum level | base XP\n'+'\n'.join(f'  {raw.title()} -> {v[0]} | {v[1]} | {v[2]}' for raw,v in gemcutter.RECIPES.items())
    else: return ''
    return body+'\n\nTool durability: starter 250, Iron 400, Steel 650, Chakra Steel 1000 uses. Repair tools with original materials before zero. At zero, tools break and are permanently destroyed. Bukijutsu level 25+ can CRAFT TOOL <rod|axe|pickaxe|hoe|pot|chisel> [iron|steel|chakra].'
