#!/usr/bin/env python3
# wow-completionism.py - version 1.0.0+20261229
"""
WoW Account Completionism Reporter (Windows & Linux)
See print_handoff_preamble() below for full setup, bookmarklet, and usage instructions.
"""

import contextlib
import io
import json
import re
import sys
from collections import defaultdict
from datetime import date, datetime
from pathlib import Path

# Prevent UnicodeEncodeError on Windows consoles (cp1252) with accented character names
if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

DEFAULT_FILENAME = "wow-completionism.object.json"
# Also matches timestamped exports and browser copies such as "... (1).json"
EXPORT_PATTERN = re.compile(r"wow-completionism\.object(?:-(\d{8}-\d{6}))?(?: ?\(\d+\))?\.json", re.IGNORECASE)
PREFS_FILENAME = "wow-completionism.conversation-summary-cache.txt"
# Game data the achievement lists were built from. Update when they are rebuilt.
DATA_PATCH = "12.1.7"
DATA_BUILD = "71586"
STALE_DAYS = 90  # older syncs are marked with *


def print_handoff_preamble(data_path=None, cmd_str=None, out_name=None):
    print("=" * 78)
    print("WOW ACCOUNT COMPLETIONISM HANDOFF REPORT")
    print("=" * 78)
    if cmd_str:
        print(f"Command:     {cmd_str}")
    if data_path:
        print(f"Input file:  {data_path.name}")
    if out_name:
        print(f"Output file: {out_name}")
    if cmd_str or out_name:
        print(f"Run date:    {date.today().isoformat()}")
        print(f"Game data:   achievement lists from WoW patch {DATA_PATCH} (build {DATA_BUILD})")
        print("-" * 78)
    print("""PREREQUISITES:
  - Python 3.8 or newer.
    * Windows 10/11: Download from https://www.python.org/downloads/
      (IMPORTANT: Check the box "Add python.exe to PATH" during setup.)
    * Linux (Bazzite/Fedora/Ubuntu): Usually preinstalled (`python3 --version`).

STEP 1 - SYNC YOUR CHARACTERS ON COMPLETIONISM.COM:
  1. Open your web browser (Firefox, Chrome, Brave, Edge, etc.).
  2. Go to https://completionism.com and log in with your Battle.net account.
  3. Sync every character you care about. Any character you have played since
     its last sync will show out-of-date progress until you sync it again.

STEP 2 - ONE-TIME BOOKMARKLET SETUP (SAVES YOUR DATA IN ONE CLICK):
  1. Press Ctrl + Shift + B to show your browser's bookmarks bar.
  (Already have an older "Export Completionism JSON" bookmark? Replace its URL.)
  2. Right-click the bookmarks bar -> "Add page..." (or "Add bookmark...").
  3. Name: Export Completionism JSON
  4. URL:  Paste this exact single line:
javascript:(function(){function get(k){return localStorage.getItem(k)||localStorage.getItem(k.charAt(0).toUpperCase()+k.slice(1));}var c=get("characters"),a=null;if(!c){alert("No characters data found. Make sure you are on completionism.com, logged in, and have synced/refreshed your characters.");return;}try{a=JSON.parse(get("account"));}catch(e){}var b=new Blob([JSON.stringify({characters:JSON.parse(c),account:a})],{type:"application/json"}),l=document.createElement("a");l.href=URL.createObjectURL(b);var d=new Date(),p=function(n){return ("0"+n).slice(-2);};l.download="wow-completionism.object-"+d.getFullYear()+p(d.getMonth()+1)+p(d.getDate())+"-"+p(d.getHours())+p(d.getMinutes())+p(d.getSeconds())+".json";document.body.appendChild(l);l.click();setTimeout(function(){URL.revokeObjectURL(l.href);l.remove();},1000);})();
  5. Click Save.

STEP 3 - EXPORT AND RUN:
  1. While viewing https://completionism.com (logged in), click your
     "Export Completionism JSON" bookmark.
     Clicking it more than once in the same session is fine. Your browser may
     ask to allow multiple downloads; just choose Allow.
  2. Move the downloaded file into the SAME folder as this script. No renaming
     needed. It is named with the date and time of the export, like:
       wow-completionism.object-20261229-173000.json
     The script reads the newest export it finds, so older ones can be deleted.
  3. Open a terminal / Command Prompt in that folder and run:
     * Windows: py wow-completionism.py
     * Linux:   python3 wow-completionism.py
  Optional flags:
     --rep        Reputations only (wow-completionism.output-only-reputation.txt)
     --ach        Achievements only (wow-completionism.output-only-achievement.txt)
     --quiet, -q  Write the report file, but only print the command and file name
     --help, -h   Show these instructions (does not write a file)
     (You can also pass a data file path: `py wow-completionism.py path/to/file.json`)

STEP 4 - USE THE REPORT:
  Open the .txt file in any text editor and use it as a checklist, or attach it
  to an AI assistant for farming routes, character suggestions, and planning.
  Type a message with it, for example:
     "Please help me with this report and follow its notes for AI assistants."
  Some assistants treat instructions inside a file as background only, unless
  you ask them to follow them.

  To keep your choices between sessions, save them in a plain text file named
  wow-completionism.conversation-summary-cache.txt in the same folder.
------------------------------------------------------------------------------
ABOUT THIS REPORT:
  Character sync dates, plus whichever sections were requested: reputation
  standings and meta achievements (Loremaster, expansion, Glory, Pathfinder,
  holiday).
  Source file: __SOURCE_FILE__

HOW TO READ IT:
  - [WB] = shared across your Warband      [PVP-ONLY] = earned only in PvP
  - [PVP/PVE-QUESTS] = PvP faction that also has PvE dailies
  - [INSANE] = needed for Insane in the Membrane
  - [Deprecated] = can no longer be progressed
  - (A) = Alliance, (H) = Horde. Where a requirement says "or" or (A/H),
    either faction's version counts.
  - Reputations list every character with a standing, furthest along first.
    Characters with identical standing share a line. Under MAXED, only the
    characters who have maxed it are listed.
  - Numbers in parentheses are game IDs for the faction or achievement.
  - Achievements show only done or not done, with no partial progress.

NOTES FOR AI ASSISTANTS:
  Character assignments:
  - Saved preferences, if any, are at the end of this report. Follow them, and
    briefly tell the user which characters you consider assigned to what.
  - For an objective with no assigned character (for example Insane in the
    Membrane, Aldor or Scryers, Frenzyheart or Oracles, Wintersaber Trainers,
    Tranquillien, Shadowlands Covenants), suggest the best one from the data.
  - If the user asks for a summary of assignments, write it so they can paste it
    into wow-completionism.conversation-summary-cache.txt. You cannot assume you
    will remember it in a later conversation.

  If the user gave no specific request:
  - Summarize reputation and achievement status, then ask what to focus on
    (for example this week's Timewalking, tabards, Insane in the Membrane,
    Loremaster, or expansion metas).

  Accuracy:
  - If you can search the web or open links, check the current Retail patch
    before answering (official Blizzard sources preferred) and state its number.
    Also check event dates, buffs, and requirements before relying on them,
    including any written in the saved preferences.
  - If you cannot, or the lookup fails, do not guess the current patch. Say that
    your game knowledge may be out of date and that web access would help.
==============================================================================
""".replace("__SOURCE_FILE__", data_path.name if data_path else f"{DEFAULT_FILENAME} (not loaded; --help mode)"))


# ==============================================================================
# FACTIONS: id -> (Expansion, Name, Side, Tags)
# Tags: "WB" (Warband-wide), "PVP-ONLY", "PVP/PVE-QUESTS", "INSANE", "Deprecated"
# ==============================================================================
FACTIONS = {
    # === CLASSIC ===
    72:   ("Classic", "Stormwind", "ALLIANCE", []),
    47:   ("Classic", "Ironforge", "ALLIANCE", []),
    69:   ("Classic", "Darnassus", "ALLIANCE", []),
    54:   ("Classic", "Gnomeregan", "ALLIANCE", []),
    76:   ("Classic", "Orgrimmar", "HORDE", []),
    530:  ("Classic", "Darkspear Trolls", "HORDE", []),
    81:   ("Classic", "Thunder Bluff", "HORDE", []),
    68:   ("Classic", "Undercity", "HORDE", []),
    529:  ("Classic", "Argent Dawn", "NEUTRAL", []),
    910:  ("Classic", "Brood of Nozdormu", "NEUTRAL", []),
    609:  ("Classic", "Cenarion Circle", "NEUTRAL", []),
    749:  ("Classic", "Hydraxian Waterlords", "NEUTRAL", []),
    59:   ("Classic", "Thorium Brotherhood", "NEUTRAL", []),
    576:  ("Classic", "Timbermaw Hold", "NEUTRAL", []),
    92:   ("Classic", "Gelkis Clan Centaur", "NEUTRAL", []),
    93:   ("Classic", "Magram Clan Centaur", "NEUTRAL", []),
    589:  ("Classic", "Wintersaber Trainers", "ALLIANCE", []),
    270:  ("Classic", "Zandalar Tribe", "NEUTRAL", ["Deprecated"]),
    70:   ("Classic", "Syndicate", "NEUTRAL", ["Deprecated"]),
    87:   ("Classic", "Bloodsail Buccaneers", "NEUTRAL", ["INSANE"]),
    21:   ("Classic", "Booty Bay", "NEUTRAL", ["INSANE"]),
    577:  ("Classic", "Everlook", "NEUTRAL", ["INSANE"]),
    369:  ("Classic", "Gadgetzan", "NEUTRAL", ["INSANE"]),
    470:  ("Classic", "Ratchet", "NEUTRAL", ["INSANE"]),
    349:  ("Classic", "Ravenholdt", "NEUTRAL", ["INSANE"]),
    909:  ("Classic", "Darkmoon Faire", "NEUTRAL", ["INSANE"]),
    890:  ("Classic", "Silverwing Sentinels", "ALLIANCE", ["PVP-ONLY"]),
    509:  ("Classic", "The League of Arathor", "ALLIANCE", ["PVP-ONLY"]),
    730:  ("Classic", "Stormpike Guard", "ALLIANCE", ["PVP/PVE-QUESTS"]),
    889:  ("Classic", "Warsong Outriders", "HORDE", ["PVP-ONLY"]),
    510:  ("Classic", "The Defilers", "HORDE", ["PVP-ONLY"]),
    729:  ("Classic", "Frostwolf Clan", "HORDE", ["PVP/PVE-QUESTS"]),

    # === THE BURNING CRUSADE ===
    930:  ("TBC", "Exodar", "ALLIANCE", []),
    911:  ("TBC", "Silvermoon City", "HORDE", []),
    946:  ("TBC", "Honor Hold", "ALLIANCE", []),
    947:  ("TBC", "Thrallmar", "HORDE", []),
    922:  ("TBC", "Tranquillien", "HORDE", []),
    978:  ("TBC", "Kurenai", "ALLIANCE", []),
    941:  ("TBC", "The Mag'har", "HORDE", []),
    942:  ("TBC", "Cenarion Expedition", "NEUTRAL", []),
    970:  ("TBC", "Sporeggar", "NEUTRAL", []),
    933:  ("TBC", "The Consortium", "NEUTRAL", []),
    1011: ("TBC", "Lower City", "NEUTRAL", []),
    935:  ("TBC", "The Sha'tar", "NEUTRAL", []),
    932:  ("TBC", "The Aldor", "NEUTRAL", []),
    934:  ("TBC", "The Scryers", "NEUTRAL", []),
    989:  ("TBC", "Keepers of Time", "NEUTRAL", []),
    990:  ("TBC", "The Scale of the Sands", "NEUTRAL", []),
    967:  ("TBC", "The Violet Eye", "NEUTRAL", []),
    1012: ("TBC", "Ashtongue Deathsworn", "NEUTRAL", []),
    1015: ("TBC", "Netherwing", "NEUTRAL", []),
    1031: ("TBC", "Sha'tari Skyguard", "NEUTRAL", []),
    1038: ("TBC", "Ogri'la", "NEUTRAL", []),
    1077: ("TBC", "Shattered Sun Offensive", "NEUTRAL", []),

    # === WRATH OF THE LICH KING ===
    1037: ("WotLK", "Alliance Vanguard", "ALLIANCE", []),
    1050: ("WotLK", "Valiance Expedition", "ALLIANCE", []),
    1068: ("WotLK", "Explorers' League", "ALLIANCE", []),
    1126: ("WotLK", "The Frostborn", "ALLIANCE", []),
    1094: ("WotLK", "The Silver Covenant", "ALLIANCE", []),
    1052: ("WotLK", "Horde Expedition", "HORDE", []),
    1067: ("WotLK", "The Hand of Vengeance", "HORDE", []),
    1064: ("WotLK", "The Taunka", "HORDE", []),
    1085: ("WotLK", "Warsong Offensive", "HORDE", []),
    1124: ("WotLK", "The Sunreavers", "HORDE", []),
    1091: ("WotLK", "The Wyrmrest Accord", "NEUTRAL", []),
    1090: ("WotLK", "Kirin Tor", "NEUTRAL", []),
    1106: ("WotLK", "Argent Crusade", "NEUTRAL", []),
    1098: ("WotLK", "Knights of the Ebon Blade", "NEUTRAL", []),
    1073: ("WotLK", "The Kalu'ak", "NEUTRAL", []),
    1119: ("WotLK", "The Sons of Hodir", "NEUTRAL", []),
    1104: ("WotLK", "Frenzyheart Tribe", "NEUTRAL", []),
    1105: ("WotLK", "The Oracles", "NEUTRAL", []),
    1156: ("WotLK", "The Ashen Verdict", "NEUTRAL", []),

    # === CATACLYSM ===
    1134: ("Cata", "Gilneas", "ALLIANCE", []),
    1133: ("Cata", "Bilgewater Cartel", "HORDE", []),
    1158: ("Cata", "Guardians of Hyjal", "NEUTRAL", []),
    1135: ("Cata", "The Earthen Ring", "NEUTRAL", []),
    1171: ("Cata", "Therazane", "NEUTRAL", []),
    1173: ("Cata", "Ramkahen", "NEUTRAL", []),
    1174: ("Cata", "Wildhammer Clan", "ALLIANCE", []),
    1172: ("Cata", "Dragonmaw Clan", "HORDE", []),
    1177: ("Cata", "Baradin's Wardens", "ALLIANCE", ["PVP/PVE-QUESTS"]),
    1178: ("Cata", "Hellscream's Reach", "HORDE", ["PVP/PVE-QUESTS"]),
    1204: ("Cata", "Avengers of Hyjal", "NEUTRAL", []),
    1168: ("Cata", "Guild Reputation", "NEUTRAL", []),

    # === MISTS OF PANDARIA ===
    1353: ("MoP", "Tushui Pandaren", "ALLIANCE", []),
    1352: ("MoP", "Huojin Pandaren", "HORDE", []),
    1216: ("MoP", "Shang Xi's Academy", "NEUTRAL", ["Deprecated"]),
    1242: ("MoP", "Pearlfin Jinyu", "ALLIANCE", []),
    1228: ("MoP", "Forest Hozen", "HORDE", []),
    1269: ("MoP", "Golden Lotus", "NEUTRAL", []),
    1337: ("MoP", "The Klaxxi", "NEUTRAL", []),
    1270: ("MoP", "Shado-Pan", "NEUTRAL", []),
    1341: ("MoP", "The August Celestials", "NEUTRAL", []),
    1271: ("MoP", "Order of the Cloud Serpent", "NEUTRAL", []),
    1272: ("MoP", "The Tillers", "NEUTRAL", []),
    1273: ("MoP", "Jogu the Drunk (Tillers)", "NEUTRAL", []),
    1275: ("MoP", "Ella (Tillers)", "NEUTRAL", []),
    1276: ("MoP", "Old Hillpaw (Tillers)", "NEUTRAL", []),
    1277: ("MoP", "Chee Chee (Tillers)", "NEUTRAL", []),
    1278: ("MoP", "Sho (Tillers)", "NEUTRAL", []),
    1279: ("MoP", "Haohan Mudclaw (Tillers)", "NEUTRAL", []),
    1280: ("MoP", "Tina Mudclaw (Tillers)", "NEUTRAL", []),
    1281: ("MoP", "Gina Mudclaw (Tillers)", "NEUTRAL", []),
    1282: ("MoP", "Fish Fellreed (Tillers)", "NEUTRAL", []),
    1283: ("MoP", "Farmer Fung (Tillers)", "NEUTRAL", []),
    1345: ("MoP", "The Lorewalkers", "NEUTRAL", []),
    1302: ("MoP", "The Anglers", "NEUTRAL", []),
    1358: ("MoP", "Nat Pagle", "NEUTRAL", []),
    1359: ("MoP", "The Black Prince", "NEUTRAL", []),
    1376: ("MoP", "Operation: Shieldwall", "ALLIANCE", []),
    1375: ("MoP", "Dominance Offensive", "HORDE", []),
    1387: ("MoP", "Kirin Tor Offensive", "ALLIANCE", []),
    1388: ("MoP", "Sunreaver Onslaught", "HORDE", []),
    1435: ("MoP", "Shado-Pan Assault", "NEUTRAL", []),
    1492: ("MoP", "Emperor Shaohao", "NEUTRAL", []),
    1374: ("MoP", "Brawl'gar Arena (Season 1)", "HORDE", ["Deprecated"]),
    1419: ("MoP", "Bizmo's Brawlpub (Season 1)", "ALLIANCE", ["Deprecated"]),

    # === WARLORDS OF DRAENOR ===
    1731: ("WoD", "Council of Exarchs", "ALLIANCE", []),
    1445: ("WoD", "Frostwolf Orcs", "HORDE", []),
    1710: ("WoD", "Sha'tari Defense", "ALLIANCE", []),
    1708: ("WoD", "Laughing Skull Orcs", "HORDE", []),
    1515: ("WoD", "Arakkoa Outcasts", "NEUTRAL", []),
    1711: ("WoD", "Steamwheedle Preservation Society", "NEUTRAL", []),
    1847: ("WoD", "Hand of the Prophet", "ALLIANCE", []),
    1848: ("WoD", "Vol'jin's Headhunters", "HORDE", []),
    1849: ("WoD", "Order of the Awakened", "NEUTRAL", []),
    1850: ("WoD", "The Saberstalkers", "NEUTRAL", []),
    1682: ("WoD", "Wrynn's Vanguard", "ALLIANCE", ["PVP-ONLY"]),
    1681: ("WoD", "Vol'jin's Spear", "HORDE", ["PVP-ONLY"]),
    1690: ("WoD", "Brawl'gar Arena (Season 2)", "HORDE", ["Deprecated"]),
    1691: ("WoD", "Bizmo's Brawlpub (Season 2)", "ALLIANCE", ["Deprecated"]),
    1733: ("WoD", "Delvar Ironfist (Bodyguard)", "ALLIANCE", []),
    1737: ("WoD", "Tormmok (Bodyguard)", "NEUTRAL", []),
    1738: ("WoD", "Defender Illona (Bodyguard)", "ALLIANCE", []),
    1739: ("WoD", "Vivianne (Bodyguard)", "HORDE", []),
    1740: ("WoD", "Aeda Brightdawn (Bodyguard)", "HORDE", []),

    # === LEGION ===
    1828: ("Legion", "Highmountain Tribe", "NEUTRAL", []),
    1859: ("Legion", "The Nightfallen", "NEUTRAL", []),
    1948: ("Legion", "Valarjar", "NEUTRAL", []),
    1883: ("Legion", "Dreamweavers", "NEUTRAL", []),
    1900: ("Legion", "Court of Farondis", "NEUTRAL", []),
    1894: ("Legion", "The Wardens", "NEUTRAL", []),
    2045: ("Legion", "Armies of Legionfall", "NEUTRAL", []),
    2165: ("Legion", "Army of the Light", "NEUTRAL", []),
    2170: ("Legion", "Argussian Reach", "NEUTRAL", []),
    1975: ("Legion", "Conjurer Margoss", "NEUTRAL", []),
    2097: ("Legion", "Ilyssia of the Waters", "NEUTRAL", []),
    2098: ("Legion", "Keeper Raynae", "NEUTRAL", []),
    2099: ("Legion", "Akule Riverhorn", "NEUTRAL", []),
    2100: ("Legion", "Corbyn", "NEUTRAL", []),
    2101: ("Legion", "Sha'leth", "NEUTRAL", []),
    2102: ("Legion", "Impus", "NEUTRAL", []),
    2135: ("Legion", "Chromie", "NEUTRAL", []),
    2018: ("Legion", "Talon's Vengeance", "NEUTRAL", ["PVP-ONLY"]),

    # === BATTLE FOR AZEROTH ===
    2159: ("BfA", "7th Legion", "ALLIANCE", []),
    2160: ("BfA", "Proudmoore Admiralty", "ALLIANCE", []),
    2161: ("BfA", "Order of Embers", "ALLIANCE", []),
    2162: ("BfA", "Storm's Wake", "ALLIANCE", []),
    2157: ("BfA", "The Honorbound", "HORDE", []),
    2103: ("BfA", "Zandalari Empire", "HORDE", []),
    2156: ("BfA", "Talanji's Expedition", "HORDE", []),
    2158: ("BfA", "Voldunai", "HORDE", []),
    2164: ("BfA", "Champions of Azeroth", "NEUTRAL", []),
    2163: ("BfA", "Tortollan Seekers", "NEUTRAL", []),
    2391: ("BfA", "Rustbolt Resistance", "NEUTRAL", []),
    2400: ("BfA", "Waveblade Ankoan", "ALLIANCE", []),
    2373: ("BfA", "The Unshackled", "HORDE", []),
    2415: ("BfA", "Rajani", "NEUTRAL", []),
    2417: ("BfA", "Uldum Accord", "NEUTRAL", []),
    2395: ("BfA", "Honeyback Hive", "ALLIANCE", []),
    2376: ("BfA", "Brawl'gar Arena (BfA)", "HORDE", ["Deprecated"]),

    # === SHADOWLANDS ===
    2407: ("SL", "The Ascended", "NEUTRAL", []),
    2410: ("SL", "The Undying Army", "NEUTRAL", []),
    2465: ("SL", "The Wild Hunt", "NEUTRAL", []),
    2464: ("SL", "Court of Night", "NEUTRAL", ["WB"]),
    2413: ("SL", "Court of Harvesters", "NEUTRAL", []),
    2432: ("SL", "Ve'nari", "NEUTRAL", []),
    2439: ("SL", "The Avowed", "NEUTRAL", []),
    2445: ("SL", "The Ember Court", "NEUTRAL", []),
    2462: ("SL", "Stitchmasters", "NEUTRAL", []),
    2463: ("SL", "Marasmius", "NEUTRAL", []),
    2470: ("SL", "Death's Advance", "NEUTRAL", []),
    2472: ("SL", "The Archivists' Codex", "NEUTRAL", []),
    2478: ("SL", "The Enlightened", "NEUTRAL", []),

    # === DRAGONFLIGHT ===
    2507: ("DF", "Dragonscale Expedition", "NEUTRAL", ["WB"]),
    2503: ("DF", "Maruuk Centaur", "NEUTRAL", ["WB"]),
    2511: ("DF", "Iskaara Tuskarr", "NEUTRAL", ["WB"]),
    2510: ("DF", "Valdrakken Accord", "NEUTRAL", ["WB"]),
    2564: ("DF", "Loamm Niffen", "NEUTRAL", ["WB"]),
    2574: ("DF", "Dream Wardens", "NEUTRAL", ["WB"]),
    2517: ("DF", "Wrathion", "NEUTRAL", ["WB"]),
    2518: ("DF", "Sabellian", "NEUTRAL", ["WB"]),
    2550: ("DF", "Cobalt Assembly", "NEUTRAL", []),
    2544: ("DF", "Artisan's Consortium", "NEUTRAL", []),
    2615: ("DF", "Azerothian Archives", "NEUTRAL", ["WB"]),
    2553: ("DF", "Soridormi", "NEUTRAL", ["WB"]),
    2526: ("DF", "Winterpelt Furbolg", "NEUTRAL", []),
    2523: ("DF", "Dark Talons", "HORDE", []),
    2524: ("DF", "Obsidian Warders", "ALLIANCE", []),
    2568: ("DF", "Glimmerogg Racer", "NEUTRAL", []),

    # === THE WAR WITHIN ===
    2590: ("TWW", "Council of Dornogal", "NEUTRAL", ["WB"]),
    2594: ("TWW", "The Assembly of the Deeps", "NEUTRAL", ["WB"]),
    2570: ("TWW", "Hallowfall Arathi", "NEUTRAL", ["WB"]),
    2600: ("TWW", "The Severed Threads", "NEUTRAL", ["WB"]),
    2601: ("TWW", "The Weaver", "NEUTRAL", ["WB"]),
    2605: ("TWW", "The General", "NEUTRAL", ["WB"]),
    2607: ("TWW", "The Vizier", "NEUTRAL", ["WB"]),
    2640: ("TWW", "Brann Bronzebeard", "NEUTRAL", ["WB"]),
    2653: ("TWW", "The Cartels of Undermine", "NEUTRAL", ["WB"]),
    2669: ("TWW", "Darkfuse Solutions", "NEUTRAL", ["WB"]),
    2671: ("TWW", "Venture Company (Undermine)", "NEUTRAL", ["WB"]),
    2673: ("TWW", "Bilgewater Cartel (Undermine)", "NEUTRAL", ["WB"]),
    2675: ("TWW", "Blackwater Cartel (Undermine)", "NEUTRAL", ["WB"]),
    2677: ("TWW", "Steamwheedle Cartel (Undermine)", "NEUTRAL", ["WB"]),
    2685: ("TWW", "Gallagio Loyalty Rewards Club", "NEUTRAL", ["WB"]),
    2688: ("TWW", "Flame's Radiance", "NEUTRAL", ["WB"]),
    2658: ("TWW", "The K'aresh Trust", "NEUTRAL", ["WB"]),
    2736: ("TWW", "Manaforge Vandals", "NEUTRAL", ["WB"]),

    # === MIDNIGHT (12.0 - 12.1.7) ===
    2696: ("Midnight", "Amani Tribe", "NEUTRAL", ["WB"]),
    2699: ("Midnight", "The Singularity", "NEUTRAL", ["WB"]),
    2704: ("Midnight", "Hara'ti", "NEUTRAL", ["WB"]),
    2710: ("Midnight", "Silvermoon Court", "NEUTRAL", ["WB"]),
    2711: ("Midnight", "Magisters (Silvermoon Court)", "NEUTRAL", ["WB"]),
    2712: ("Midnight", "Blood Knights (Silvermoon Court)", "NEUTRAL", ["WB"]),
    2713: ("Midnight", "Farstriders (Silvermoon Court)", "NEUTRAL", ["WB"]),
    2714: ("Midnight", "Shades of the Row (Silvermoon Court)", "NEUTRAL", ["WB"]),
    2744: ("Midnight", "Valeera Sanguinar", "NEUTRAL", ["WB"]),
    2770: ("Midnight", "Slayer's Duellum", "NEUTRAL", ["PVP/PVE-QUESTS", "WB"]),
    2772: ("Midnight", "Zul'jarra's Forces", "NEUTRAL", ["WB"]),
    2773: ("Midnight", "Captain Tokka", "NEUTRAL", ["WB"]),
    2792: ("Midnight", "Ritual Sites", "NEUTRAL", ["WB"]),
    2838: ("Midnight", "Midnight Track #2838", "NEUTRAL", ["WB"]),
}

EXP_ORDER = ["Classic", "TBC", "WotLK", "Cata", "MoP", "WoD", "Legion", "BfA", "SL", "DF", "TWW", "Midnight", "Unmapped"]

# ==============================================================================
# ACHIEVEMENTS: LOREMASTER METAS & EXPANSION METAS
# Criteria taken from the game's Achievement/CriteriaTree tables, build 12.1.7.71586.
# Each line is one requirement; if it lists several IDs, any one of them counts.
# ==============================================================================
LOREMASTER_TREE = [
    ("Loremaster of Eastern Kingdoms", (1676,), [
        ("Arathi Highlands", (4896,)),
        ("Badlands", (4900,)),
        ("Blasted Lands", (4909,)),
        ("Burning Steppes", (4901,)),
        ("Cape of Stranglethorn", (4905,)),
        ("Eastern Plaguelands", (4892,)),
        ("Hinterlands", (4897,)),
        ("Northern Stranglethorn", (4906,)),
        ("Searing Gorge", (4910,)),
        ("Swamp of Sorrows", (4904,)),
        ("Western Plaguelands", (4893,)),
        ("Westfall & Duskwood (A) or Silverpine Forest (H)", (12455, 4894,)),
        ("Hillsbrad Foothills (H) or Redridge Mountains (A)", (4895, 4902,)),
        ("Ghostlands (H) or Loch Modan & Wetlands (A)", (4908, 12456,)),
    ]),
    ("Loremaster of Kalimdor", (1678,), [
        ("Ashenvale (A/H)", (4925, 4976,)),
        ("Bloodmyst Isle (A) or Northern Barrens (H)", (4926, 4933,)),
        ("Darkshore (A) or Azshara (H)", (4928, 4927,)),
        ("Desolace", (4930,)),
        ("Dustwallow Marsh (A/H)", (4929, 4978,)),
        ("Felwood", (4931,)),
        ("Feralas (A/H)", (4932, 4979,)),
        ("Silithus", (4934,)),
        ("Southern Barrens (A/H)", (4937, 4981,)),
        ("Stonetalon Mountains (A/H)", (4936, 4980,)),
        ("Tanaris", (4935,)),
        ("Thousand Needles", (4938,)),
        ("Un'Goro Crater", (4939,)),
        ("Winterspring", (4940,)),
    ]),
    ("Loremaster of Outland", (1262,), [
        ("To Hellfire and Back (A/H)", (1189, 1271,)),
        ("Mysteries of the Marsh [Zangarmarsh]", (1190,)),
        ("Terror of Terokkar (A/H)", (1191, 1272,)),
        ("Nagrand Slam (A/H)", (1192, 1273,)),
        ("On the Blade's Edge [Blade's Edge]", (1193,)),
        ("Into the Nether [Netherstorm]", (1194,)),
        ("Shadow of the Betrayer [Shadowmoon]", (1195,)),
    ]),
    ("Loremaster of Northrend", (41,), [
        ("Nothing Boring About Borean [Borean Tundra] (A/H)", (33, 1358,)),
        ("I've Toured the Fjord [Howling Fjord] (A/H)", (34, 1356,)),
        ("Might of Dragonblight (A/H)", (35, 1359,)),
        ("Fo' Grizzle My Shizzle (A/H)", (37, 1357,)),
        ("The Empire of Zul'Drak", (36,)),
        ("Into the Basin [Sholazar]", (39,)),
        ("The Summit of Storm Peaks", (38,)),
        ("Icecrown: The Final Goal", (40,)),
    ]),
    ("Loremaster of Cataclysm", (4875,), [
        ("Sinking into Vashj'ir [Vashj'ir] (A/H)", (4869, 4982,)),
        ("Coming Down the Mountain [Hyjal]", (4870,)),
        ("Deep into Deepholm [Deepholm]", (4871,)),
        ("Unearthing Uldum [Uldum]", (4872,)),
        ("Fading into Twilight [Twilight Highlands] (A/H)", (4873, 5501,)),
    ]),
    ("Loremaster of Pandaria", (6541,), [
        ("Rally the Valley [Four Winds]", (6301,)),
        ("One Steppe Forward, Two Steppes Back [Townlong Steppes]", (6539,)),
        ("Dread Haste Makes Dread Waste [Dread Wastes]", (6540,)),
        ("Upjade Complete [Jade Forest] (A/H)", (6300, 6534,)),
        ("Mighty Roamin' Krasaranger (A/H)", (6535, 6536,)),
        ("Slum It in the Summit (A/H)", (6537, 6538,)),
    ]),
    ("Loremaster of Draenor (A) - either faction counts", (9833,), [
        ("As I Walk Through the Valley of the Shadow of Moon (A)", (8845,)),
        ("Putting the Gore in Gorgrond (A)", (8923,)),
        ("Don't Let the Tala-door Hit You on the Way Out (A)", (8920,)),
        ("Between Arak and a Hard Place (A)", (8925,)),
        ("Nagrandeur (A)", (8927,)),
    ]),
    ("Loremaster of Draenor (H) - either faction counts", (9923,), [
        ("You'll Get Caught Up In The... Frostfire! (H)", (8671,)),
        ("Putting the Gore in Gorgrond (H)", (8924,)),
        ("Don't Let the Tala-door Hit You on the Way Out (H)", (8919,)),
        ("Between Arak and a Hard Place (H)", (8926,)),
        ("Nagrandeur (H)", (8928,)),
    ]),
    ("Loremaster of Legion", (11157,), [
        ("Azsuna Matata [Azsuna]", (10763,)),
        ("That's Val'sharah Folks! [Val'sharah]", (10698,)),
        ("Vrykul Story, Bro [Stormheim]", (10790,)),
        ("Ain't No Mountain High Enough [Highmountain]", (10059,)),
        ("Good Suramaritan [Suramar]", (11124,)),
    ]),
    ("Loremaster of Kul Tiras (A) - or Zandalar counts", (12593,), [
        ("A Sound Plan [Tiragarde Sound] (A)", (12473,)),
        ("Drust Do It [Drustvar] (A)", (12497,)),
        ("Stormsong and Dance [Stormsong] (A)", (12496,)),
    ]),
    ("Loremaster of Zandalar (H) - or Kul Tiras counts", (13294,), [
        ("The Throne of Zuldazar [Zuldazar] (H)", (11861,)),
        ("The Dark Heart of Nazmir [Nazmir] (H)", (11868,)),
        ("Secrets in the Sands [Vol'dun] (H)", (12478,)),
    ]),
    ("Loremaster of Shadowlands", (14280,), [
        ("The Path to Ascension [Bastion]", (14281,)),
        ("Sojourner of Bastion", (14801,)),
        ("Blade of the Primus [Maldraxxus]", (14206,)),
        ("Sojourner of Maldraxxus", (14799,)),
        ("Awaken, Ardenweald", (14164,)),
        ("Sojourner of Ardenweald", (14800,)),
        ("The Master of Revendreth [Revendreth]", (13878,)),
        ("Sojourner of Revendreth", (14798,)),
    ]),
    ("Loremaster of the Dragon Isles (not part of The Loremaster)", (16585,), [
        ("Waking Hope", (16334,)),
        ("Sojourner of the Waking Shores", (16401,)),
        ("Ohn'a'Roll", (15394,)),
        ("Sojourner of Ohn'ahran Plains", (16405,)),
        ("Azure Spanner", (16336,)),
        ("Sojourner of Azure Span", (16428,)),
        ("Just Don't Ask Me to Spell It", (16363,)),
        ("Sojourner of Thaldraszus", (16398,)),
    ]),
    ("Loremaster of Khaz Algar (not part of The Loremaster)", (20596,), [
        ("The Isle of Dorn", (20118,)),
        ("The Ringing Deeps", (19560,)),
        ("Hallowfall", (20598,)),
        ("Azj-Kahet", (19559,)),
        ("Sojourner of Isle of Dorn", (20595,)),
        ("Sojourner of The Ringing Deeps", (40799,)),
        ("Sojourner of Hallowfall", (40844,)),
        ("Sojourner of Azj-Kahet", (40636,)),
    ]),
    ("Loremaster of Midnight (not part of The Loremaster)", (62110,), [
        ("Eversong In Reprise", (41802,)),
        ("For Zul'Aman!", (41803,)),
        ("One Does Not Simply Walk Into Harandar", (41804,)),
        ("Breaching the Voidstorm", (41806,)),
        ("Arator's Journey", (41805,)),
        ("Sojourner of Eversong Woods", (61957,)),
        ("Sojourner of Harandar", (61739,)),
        ("Sojourner of Zul'Aman", (61452,)),
        ("Sojourner of Voidstorm", (61864,)),
    ]),
]

EXPANSION_METAS = [
    ("BfA: A Farewell to Arms (Mount: Jani's Trashpile)", (40953,), [
        ("Uldir", (40960,)),
        ("Battle of Dazar'alor", (40961,)),
        ("Crucible of Storms", (13414,)),
        ("The Eternal Palace", (40962,)),
        ("Ny'alotha, the Waking City", (40963,)),
        ("Battle for Azeroth Dungeon Hero", (12807,)),
        ("I'm On Island Time", (40956,)),
        ("War Stories", (40955,)),
        ("Azerothian Diplomat", (12947,)),
        ("Expedition Leader", (13134,)),
        ("Maximum Effort", (40957,)),
        ("Undersea Usurper", (13638,)),
        ("Mecha-Done", (13541,)),
        ("Black Empire State of Mind", (40959,)),
        ("Through the Depths of Visions", (13994,)),
        ("Full Heart, Can't Lose", (40958,)),
        ("Dressed to Kill: Battle for Azeroth", (41209,)),
        ("To All the Squirrels I Set Sail to See", (14730,)),
    ]),
    ("SL: Back from the Beyond (Mount: Zovaal's Soul Eater)", (20501,), [
        ("Castle Nathria", (14715,)),
        ("Chains of Domination", (14961,)),
        ("Dead Men Tell Some Tales", (15647,)),
        ("Fake It 'Til You Make It", (15178,)),
        ("From A to Zereth", (15336,)),
        ("Many, Many Things", (15079,)),
        ("Myths of the Shadowlands Dungeons", (15651,)),
        ("On the Offensive", (15035,)),
        ("Re-Re-Re-Renowned", (15646,)),
        ("Sanctum Superior", (15025,)),
        ("Sanctum of Domination", (15126,)),
        ("Secrets of the First Ones", (15259,)),
        ("Sepulcher of the First Ones", (15417,)),
        ("Shadowlands Dilettante", (15649,)),
        ("Tower Ranger", (15324,)),
        ("Walking in Maw-mphis", (15648,)),
    ]),
    ("DF: A World Awoken (Mount: Taivan)", (19458,), [
        ("Vault of the Incarnates", (16343,)),
        ("Aberrus, the Shadowed Crucible", (18160,)),
        ("Amirdrassil, the Dream's Hope", (19331,)),
        ("Myths of the Dragonflight Dungeons", (16339,)),
        ("Loremaster of the Dragon Isles", (16585,)),
        ("Friend of the Dragon Isles", (16808,)),
        ("Dragon Quests", (19463,)),
        ("Oh My God, They Were Clutchmates", (19466,)),
        ("Dragon Isles Pathfinder", (19307,)),
        ("Across the Isles", (19486,)),
        ("You Know How to Reach Me", (17543,)),
        ("Que Zara(lek), Zara(lek)", (17785,)),
        ("Dream On", (19318,)),
        ("Now THIS is Dragon Racing!", (19478,)),
    ]),
    ("TWW: Worldsoul-Searching (Mount: Geargrinder Mk. 11)", (61451,), [
        ("Nerub-ar Palace", (40244,)),
        ("Liberation of Undermine", (41222,)),
        ("Manaforge Omega", (41598,)),
        ("All That Khaz", (41555,)),
        ("You Xal Not Pass", (41201,)),
        ("The War Within Pathfinder", (40231,)),
        ("Glory of the War Within Delver", (40438,)),
        ("Going Goblin Mode", (41586,)),
        ("Owner of a Radiant Heart", (41997,)),
        ("Unraveled and Persevering", (60889,)),
    ]),
    ("Midnight: Light Up the Night (Mount: Brilliant Petalwing)", (62386,), [
        ("Forever Song", (62261,)),
        ("Making an Amani Out of You", (61453,)),
        ("That's Aln, Folks!", (62260,)),
        ("Yelling into the Voidstorm", (62256,)),
    ]),
    ("Legion: Broken Memories", (42114,), [
        ("Loremaster of Legion", (11157,)),
        ("Good Suramaritan [Suramar]", (11124,)),
        ("Treasures of Azsuna", (11256,)),
        ("Treasures of Val'sharah", (11258,)),
        ("Treasures of Highmountain", (11257,)),
        ("Treasures of Stormheim", (11259,)),
        ("Treasures of Suramar", (11260,)),
    ]),
]


# Glory metas still in the live categories (legacy versions are left out).
# Gotchas to look for (checked by web search, Dec 2026, not tested in game):
#  - Wrath 10 and 25 player raid Glories (2137, 2138, 4602, 4603): no player
#    reports found that either size cannot be earned in current Retail. The
#    Naxxramas pair (2137, 2138) lost their mounts in patch 3.1.0, and one
#    third-party site claims they were retired (the wiki page for 2137 does not).
#  - "Been Waiting a Long Time for This" (in 4602, 4603) has had bug reports and
#    can be awkward to solo.
GLORY_METAS = [
    ("Glory of the Hero (Mount: Red Proto-Drake)", (2136,), [
        ("On The Rocks", (1919,)),
        ("Split Personality", (2150,)),
        ("Intense Cold", (2036,)),
        ("Chaos Theory", (2037,)),
        ("Watch Him Die", (1296,)),
        ("Hadronox Denied", (1297,)),
        ("Gotta Go!", (1860,)),
        ("Volazj's Quick Demise", (1862,)),
        ("Respect Your Elders", (2038,)),
        ("Volunteer Work", (2056,)),
        ("Consumption Junction", (2151,)),
        ("Better Off Dred", (2039,)),
        ("Oh Novos!", (2057,)),
        ("Defenseless", (1816,)),
        ("Lockdown!", (1865,)),
        ("Dehydration", (2041,)),
        ("A Void Dance", (2153,)),
        ("What the Eck?", (1864,)),
        ("Less-rabi", (2040,)),
        ("Snakes. Why'd It Have To Be Snakes?", (2058,)),
        ("Good Grief", (1866,)),
        ("Brann Spankin' New", (2154,)),
        ("Abuse the Ooze", (2155,)),
        ("Timely Death", (1867,)),
        ("Lightning Struck", (1834,)),
        ("Shatter Resistant", (2042,)),
        ("The Culling of Time", (1817,)),
        ("Zombiefest!", (1872,)),
        ("The Incredible Hulk", (2043,)),
        ("Lodi Dodi We Loves the Skadi", (1873,)),
        ("My Girl Loves to Skadi All the Time", (2156,)),
        ("King's Bane", (2157,)),
        ("Experienced Drake Rider", (1871,)),
        ("Make It Count", (1868,)),
        ("Ruby Void", (2044,)),
        ("Emerald Void", (2045,)),
        ("Amber Void", (2046,)),
    ]),
    ("Glory of the Raider (10 player)", (2137,), [
        ("The Dedicated Few (10 player)", (578,)),
        ("Arachnophobia (10 player)", (1858,)),
        ("Make Quick Werk of Him (10 player)", (1856,)),
        ("The Safety Dance (10 player)", (1996,)),
        ("Momma Said Knock You Out (10 player)", (1997,)),
        ("Shocking! (10 player)", (2178,)),
        ("Subtraction (10 player)", (2180,)),
        ("The Spellweaver's Downfall (10 player)", (622,)),
        ("You Don't Have an Eternity (10 player)", (1874,)),
        ("A Poke in the Eye (10 player)", (1869,)),
        ("Gonna Go When the Volcano Blows (10 player)", (2047,)),
        ("The Twilight Zone (10 player)", (2051,)),
        ("The Hundred Club (10 player)", (2146,)),
        ("And They Would All Go Down Together (10 player)", (2176,)),
        ("Denyin' the Scion (10 player)", (2148,)),
        ("Just Can't Get Enough (10 player)", (2184,)),
    ]),
    ("Glory of the Raider (25 player)", (2138,), [
        ("The Dedicated Few (25 player)", (579,)),
        ("Arachnophobia (25 player)", (1859,)),
        ("Make Quick Werk of Him (25 player)", (1857,)),
        ("The Safety Dance (25 player)", (2139,)),
        ("Momma Said Knock You Out (25 player)", (2140,)),
        ("Shocking! (25 player)", (2179,)),
        ("And They Would All Go Down Together (25 player)", (2177,)),
        ("Subtraction (25 player)", (2181,)),
        ("The Spellweaver's Downfall (25 player)", (623,)),
        ("You Don't Have an Eternity (25 player)", (1875,)),
        ("A Poke in the Eye (25 player)", (1870,)),
        ("Gonna Go When the Volcano Blows (25 player)", (2048,)),
        ("Denyin' the Scion (25 player)", (2149,)),
        ("The Twilight Zone (25 player)", (2054,)),
        ("The Hundred Club (25 player)", (2147,)),
        ("Just Can't Get Enough (25 player)", (2185,)),
    ]),
    ("Glory of the Icecrown Raider (10 player) (Mount: Bloodbathed Frostbrood Vanquisher)", (4602,), [
        ("Heroic: Storming the Citadel (10 player)", (4628,)),
        ("Heroic: The Plagueworks (10 player)", (4629,)),
        ("Heroic: The Crimson Hall (10 player)", (4630,)),
        ("Heroic: The Frostwing Halls (10 player)", (4631,)),
        ("Boned (10 player)", (4534,)),
        ("Full House (10 player)", (4535,)),
        ("I'm on a Boat (10 player)", (4536,)),
        ("I've Gone and Made a Mess (10 player)", (4537,)),
        ("Dances with Oozes (10 player)", (4538,)),
        ("Flu Shot Shortage (10 player)", (4577,)),
        ("Nausea, Heartburn, Indigestion... (10 player)", (4578,)),
        ("The Orb Whisperer (10 player)", (4582,)),
        ("Once Bitten, Twice Shy (10 player)", (4539,)),
        ("Portal Jockey (10 player)", (4579,)),
        ("All You Can Eat (10 player)", (4580,)),
        ("Been Waiting a Long Time for This (10 player)", (4601,)),
    ]),
    ("Glory of the Icecrown Raider (25 player) (Mount: Icebound Frostbrood Vanquisher)", (4603,), [
        ("Heroic: Storming the Citadel (25 player)", (4632,)),
        ("Heroic: The Plagueworks (25 player)", (4633,)),
        ("Heroic: The Crimson Hall (25 player)", (4634,)),
        ("Heroic: The Frostwing Halls (25 player)", (4635,)),
        ("Boned (25 player)", (4610,)),
        ("Full House (25 player)", (4611,)),
        ("I'm on a Boat (25 player)", (4612,)),
        ("I've Gone and Made a Mess (25 player)", (4613,)),
        ("Dances with Oozes (25 player)", (4614,)),
        ("Flu Shot Shortage (25 player)", (4615,)),
        ("Nausea, Heartburn, Indigestion... (25 player)", (4616,)),
        ("The Orb Whisperer (25 player)", (4617,)),
        ("Once Bitten, Twice Shy (25 player)", (4618,)),
        ("Portal Jockey (25 player)", (4619,)),
        ("All You Can Eat (25 player)", (4620,)),
        ("Been Waiting a Long Time for This (25 player)", (4621,)),
        ("Neck-Deep in Vile (25 player)", (4622,)),
    ]),
    ("Glory of the Cataclysm Hero (Mount: Volcanic Stone Drake)", (4845,), [
        ("Cataclysm Dungeon Hero", (4844,)),
        ("Crushing Bones and Cracking Skulls", (5281,)),
        ("Arrested Development", (5282,)),
        ("Too Hot to Handle", (5283,)),
        ("Ascendant Descending", (5284,)),
        ("Rotten to the Core", (5287,)),
        ("No Static at All", (5288,)),
        ("Extra Credit Bonus Stage", (5289,)),
        ("Kill It With Fire!", (5290,)),
        ("Acrocalypse Now", (5291,)),
        ("Headed South", (5292,)),
        ("I Hate That Song", (5293,)),
        ("Straw That Broke the Camel's Back", (5294,)),
        ("Sun of a....", (5295,)),
        ("Faster Than the Speed of Light", (5296,)),
        ("Ready for Raiding", (5366,)),
        ("Rat Pack", (5367,)),
        ("Prototype Prodigy", (5368,)),
        ("It's Frost Damage", (5369,)),
        ("I'm on a Diet", (5370,)),
        ("Vigorous VanCleef Vindicator", (5371,)),
        ("Pardon Denied", (5503,)),
        ("To the Ground!", (5504,)),
        ("Bullet Time", (5505,)),
        ("Don't Need to Break Eggs to Make an Omelet", (5298,)),
    ]),
    ("Glory of the Cataclysm Raider (Mount: Drake of the East Wind)", (4853,), [
        ("Heroic: Magmaw", (5094,)),
        ("Heroic: Omnotron Defense System", (5107,)),
        ("Heroic: Maloriak", (5108,)),
        ("Heroic: Atramedes", (5109,)),
        ("Heroic: Chimaeron", (5115,)),
        ("Heroic: Nefarian", (5116,)),
        ("Heroic: Halfus Wyrmbreaker", (5118,)),
        ("Heroic: Valiona and Theralion", (5117,)),
        ("Heroic: Ascendant Council", (5119,)),
        ("Heroic: Cho'gall", (5120,)),
        ("Heroic: Conclave of Wind", (5122,)),
        ("Heroic: Al'Akir", (5123,)),
        ("Parasite Evening", (5306,)),
        ("Achieve-a-tron", (5307,)),
        ("Silence is Golden", (5308,)),
        ("Full of Sound and Fury", (5309,)),
        ("Aberrant Behavior", (5310,)),
        ("Keeping it in the Family", (4849,)),
        ("The Only Escape", (5300,)),
        ("Double Dragon", (4852,)),
        ("Elementary", (5311,)),
        ("The Abyss Will Gaze Back Into You", (5312,)),
        ("Stay Chill", (5304,)),
        ("Four Play", (5305,)),
    ]),
    ("Glory of the Firelands Raider (Mount: Corrupted Egg of Millagazor)", (5828,), [
        ("Heroic: Beth'tilac", (5807,)),
        ("Heroic: Lord Rhyolith", (5808,)),
        ("Heroic: Shannox", (5806,)),
        ("Heroic: Alysrazor", (5809,)),
        ("Heroic: Baleroc", (5805,)),
        ("Heroic: Majordomo Fandral Staghelm", (5804,)),
        ("Death from Above", (5821,)),
        ("Not an Ambi-Turner", (5810,)),
        ("Do a Barrel Roll!", (5813,)),
        ("Bucket List", (5829,)),
        ("Share the Pain", (5830,)),
        ("Only the Penitent...", (5799,)),
    ]),
    ("Glory of the Dragon Soul Raider (Mount: Twilight Harbinger)", (6169,), [
        ("Heroic: Morchok", (6109,)),
        ("Heroic: Warlord Zon'ozz", (6110,)),
        ("Heroic: Yor'sahj the Unsleeping", (6111,)),
        ("Heroic: Hagara the Stormbinder", (6112,)),
        ("Heroic: Ultraxion", (6113,)),
        ("Heroic: Warmaster Blackhorn", (6114,)),
        ("Don't Stand So Close to Me", (6174,)),
        ("Taste the Rainbow!", (6129,)),
        ("Ping Pong Champion", (6128,)),
        ("Minutes to Midnight", (6084,)),
        ("Deck Defender", (6105,)),
        ("Maybe He'll Get Dizzy...", (6133,)),
        ("Chromatic Champion", (6180,)),
    ]),
    ("Glory of the Pandaria Hero (Mount: Crimson Cloud Serpent)", (6927,), [
        ("Pandaria Dungeon Hero", (6925,)),
        ("Hydrophobia", (6460,)),
        ("Cleaning Up", (6475,)),
        ("Seeds of Doubt", (6671,)),
        ("Hopocalypse Now!", (6420,)),
        ("Keep Rollin' Rollin' Rollin'", (6089,)),
        ("How Did He Get Up There?", (6400,)),
        ("Ling-Ting's Herbal Journey", (6402,)),
        ("Glintrok N' Roll", (6478,)),
        ("What Does This Button Do?", (6736,)),
        ("Quarrelsome Quilen Quintet", (6713,)),
        ("Respect", (6477,)),
        ("The Obvious Solution", (6472,)),
        ("Hate Leads to Suffering", (6471,)),
        ("Bomberman", (6479,)),
        ("Conscriptinator", (6476,)),
        ("Humane Society", (6684,)),
        ("Mosh Pit", (6427,)),
        ("Burning Man", (6928,)),
        ("And Stay Dead!", (6929,)),
        ("Attention to Detail", (6531,)),
        ("Rattle No More", (6394,)),
        ("Sanguinarian", (6396,)),
        ("School's Out Forever", (6821,)),
        ("Where's My Air Support?", (6688,)),
        ("Return to Sender", (6485,)),
        ("Run with the Wind", (6822,)),
        ("Polyformic Acid Science", (6715,)),
    ]),
    ("Glory of the Pandaria Raider (Mount: Heavenly Crimson Cloud Serpent)", (6932,), [
        ("Must Love Dogs", (6823,)),
        ("Anything You Can Do, I Can Do Better...", (6674,)),
        ("Sorry, Were You Looking for This?", (7056,)),
        ("Straight Six", (6686,)),
        ("Overzealous", (6937,)),
        ("Candle in the Wind", (6936,)),
        ("Like an Arrow to the Face", (6553,)),
        ("Less Than Three", (6683,)),
        ("I Heard You Like Amber...", (6518,)),
        ("Timing is Everything", (6922,)),
        ("Power Overwhelming", (6717,)),
        ("Face Clutchers", (6824,)),
        ("Who's Got Two Green Thumbs?", (6933,)),
        ("The Mind-Killer", (6825,)),
        ("Heroic: Stone Guard", (6719,)),
        ("Heroic: Feng the Accursed", (6720,)),
        ("Heroic: Gara'jal the Spiritbinder", (6721,)),
        ("Heroic: Four Kings", (6722,)),
        ("Heroic: Elegon", (6723,)),
        ("Heroic: Will of the Emperor", (6724,)),
        ("Heroic: Imperial Vizier Zor'lok", (6725,)),
        ("Heroic: Blade Lord Ta'yak", (6726,)),
        ("Heroic: Garalon", (6727,)),
        ("Heroic: Wind Lord Mel'jarak", (6728,)),
        ("Heroic: Amber-Shaper Un'sok", (6729,)),
        ("Heroic: Grand Empress Shek'zeer", (6730,)),
        ("Heroic: Protectors of the Endless", (6731,)),
        ("Heroic: Tsulong", (6732,)),
        ("Heroic: Lei Shi", (6733,)),
    ]),
    ("Glory of the Thundering Raider (Mount: Armored Skyscreamer)", (8124,), [
        ("Heroic: Jin'rokh the Breaker", (8056,)),
        ("Heroic: Horridon", (8057,)),
        ("Heroic: Council of Elders", (8058,)),
        ("Heroic: Tortos", (8059,)),
        ("Heroic: Megaera", (8060,)),
        ("Heroic: Ji-Kun", (8061,)),
        ("Heroic: Durumu the Forgotten", (8062,)),
        ("Heroic: Primordius", (8063,)),
        ("Heroic: Dark Animus", (8064,)),
        ("Heroic: Iron Qon", (8065,)),
        ("Heroic: Twin Empyreans", (8066,)),
        ("Lightning Overload", (8094,)),
        ("Cretaceous Collector", (8038,)),
        ("Cage Match", (8073,)),
        ("One-Up", (8077,)),
        ("Head Case", (8082,)),
        ("Soft Hands", (8097,)),
        ("You Said Crossing the Streams Was Bad", (8098,)),
        ("Genetically Unmodified Organism", (8037,)),
        ("Ritualist Who?", (8081,)),
        ("Can't Touch This", (8087,)),
        ("From Dusk 'til Dawn", (8086,)),
        ("A Complete Circuit", (8090,)),
    ]),
    ("Glory of the Orgrimmar Raider (Mount: Galakras)", (8454,), [
        ("No More Tears", (8536,)),
        ("Go Long", (8528,)),
        ("None Shall Pass", (8532,)),
        ("Swallow Your Pride", (8521,)),
        ("The Immortal Vanguard", (8530,)),
        ("Fire in the Hole!", (8520,)),
        ("Rescue Raiders", (8453,)),
        ("Gamon Will Save Us!", (8448,)),
        ("Unlimited Potential", (8538,)),
        ("Criss Cross", (8529,)),
        ("Giant Dinosaur vs. Mega Snail", (8527,)),
        ("Lasers and Magnets and Drills! Oh My!", (8543,)),
        ("Now We are the Paragon", (8531,)),
        ("Strike!", (8537,)),
    ]),
    ("Glory of the Draenor Raider (Mount: Gorestrider Gronnling)", (8985,), [
        ("Flame On!", (8948,)),
        ("Hurry Up, Maggot!", (8947,)),
        ("More Like Wrecked-us", (8974,)),
        ("A Fungus Among Us", (8975,)),
        ("Brothers in Arms", (8958,)),
        ("Pair Annihilation", (8976,)),
        ("Lineage of Power", (8977,)),
        ("The Iron Price", (8978,)),
        ("He Shoots, He Ores", (8979,)),
        ("Stamp Stamp Revolution", (8980,)),
        ("Fain Would Lie Down", (8981,)),
        ("The Steel Has Been Brought", (8929,)),
        ("There's Always a Bigger Train", (8982,)),
        ("Ya, We've Got Time...", (8930,)),
        ("Would You Give Me a Hand?", (8983,)),
        ("Be Quick or Be Dead", (8984,)),
        ("Ashes, Ashes...", (8952,)),
    ]),
    ("Glory of the Draenor Hero (Mount: Frostplains Battleboar)", (9396,), [
        ("Draenor Dungeon Hero", (9391,)),
        ("A Gift of Earth and Fire", (8993,)),
        ("Come With Me If You Want to Live", (9005,)),
        ("Is Draenor on Fire?", (9008,)),
        ("Militaristic, Expansionist", (9083,)),
        ("Expert Timing", (9081,)),
        ("Take Cover!", (9082,)),
        ("...They All Fall Down", (9023,)),
        ("This Is Why We Can't Have Nice Things", (9024,)),
        ("No Ticket", (9007,)),
        ("Water Management", (9017,)),
        ("Weed Whacker", (9223,)),
        ("What's Your Sign?", (9018,)),
        ("Icky Ichors", (9025,)),
        ("Souls of the Lost", (9026,)),
        ("Magnets, How Do They Work?", (9045,)),
        ("Leeeeeeeeeeeeeroy...?", (9058,)),
        ("Bridge Over Troubled Fire", (9056,)),
        ("Dragonmaw? More Like Dragonfall!", (9057,)),
    ]),
    ("Glory of the Hellfire Raider (Mount: Infernal Direwolf)", (10149,), [
        ("Nearly Indestructible", (10026,)),
        ("Turning the Tide", (10057,)),
        ("Waves Came Crashing Down All Around", (10013,)),
        ("Don't Fear the Reaper", (10054,)),
        ("A Race Against Slime", (9972,)),
        ("Get In My Belly!", (9979,)),
        ("Pro Toss", (9988,)),
        ("I'm a Soul Man", (10086,)),
        ("This Land Was Green and Good Until...", (10012,)),
        ("You Gotta Keep 'em Separated", (10087,)),
        ("Non-Lethal Enforcer", (9989,)),
        ("Bad Manner(oth)", (10030,)),
        ("Echoes of Doomfire", (10073,)),
    ]),
    ("Glory of the Legion Hero (Mount: Leyfeather Hippogryph)", (11163,), [
        ("But You Say He's Just a Friend", (10456,)),
        ("Stay Salty", (10457,)),
        ("Ready for Raiding V", (10458,)),
        ("Egg-cellent!", (10766,)),
        ("Burning Down the House", (10769,)),
        ("Got to Ketchum All", (10996,)),
        ("Can't Eat Just One", (10875,)),
        ("Stag Party", (10544,)),
        ("I Got What You Mead", (10542,)),
        ("Surge Protector", (10543,)),
        ("I Made a Food!", (10554,)),
        ("You're Just Making It WORSE!", (10553,)),
        ("Who's Afraid of the Dark?", (10680,)),
        ("A Specter, Illuminated", (10707,)),
        ("You Used to Scrawl Me In Your Fel Tome", (10709,)),
        ("Black Rook Moan", (10710,)),
        ("Adds? More Like Bads", (10711,)),
        ("Instant Karma", (10413,)),
        ("Helheim Hath No Fury", (10411,)),
        ("Poor Unfortunate Souls", (10412,)),
        ("No Time to Waste", (10776,)),
        ("Clean House", (10775,)),
        ("Arcanic Cling", (10773,)),
        ("Waiting for Gerdo", (10610,)),
        ("Dropping Some Eaves", (10611,)),
    ]),
    ("Glory of the Legion Raider (Mount: Grove Defiler)", (11180,), [
        ("Buggy Fight", (10555,)),
        ("Webbing Crashers", (10771,)),
        ("Scare Bear", (10753,)),
        ("Took the Red Eye Down", (10830,)),
        ("Imagined Dragons World Tour", (10663,)),
        ("Use the Force(s)", (10772,)),
        ("I Attack the Darkness", (10755,)),
        ("Cage Rematch", (10678,)),
        ("Grand Opening", (10697,)),
        ("Gluten Free", (10742,)),
        ("A Change In Scenery", (10817,)),
        ("Elementalry!", (10851,)),
        ("Not For You", (10704,)),
        ("Burning Bridges", (10575,)),
        ("Infinitesimal", (10699,)),
        ("I've Got My Eyes On You", (10696,)),
    ]),
    ("Glory of the Tomb Raider (Title: The Tomb Raider)", (11763,), [
        ("Fel Turkey!", (11724,)),
        ("Grin and Bear It", (11696,)),
        ("Bingo!", (11683,)),
        ("Five Course Seafood Buffet", (11676,)),
        ("Sky Walker", (11675,)),
        ("Great Soul, Great Purpose", (11674,)),
        ("Wax On, Wax Off", (11773,)),
        ("Dark Souls", (11770,)),
        ("Grand Fin-ale", (11699,)),
    ]),
    ("Glory of the Argus Raider (Mount: Antoran Gloomhound)", (11987,), [
        ("Hard to Kill", (11949,)),
        ("Together We Stand", (11948,)),
        ("Worm-monger", (11930,)),
        ("Portal Combat", (11928,)),
        ("Don't Sweat the Technique", (11915,)),
        ("Hounds Good To Me", (12065,)),
        ("This is the War Room!", (12129,)),
        ("Spheres of Influence", (12067,)),
        ("The World Revolves Around Me", (12030,)),
        ("Remember the Titans", (12046,)),
        ("Stardust Crusaders", (12257,)),
    ]),
    ("Glory of the Ulduar Raider (Mount: Rusted Proto-Drake and Ironbound Proto-Drake)", (12401,), [
        ("Orbit-uary", (12320,)),
        ("Stokin' the Furnace", (12325,)),
        ("Iron Dwarf, Medium Rare", (12322,)),
        ("Heartbreaker", (12330,)),
        ("I Choose You, Steelbreaker", (12334,)),
        ("Disarmed", (12338,)),
        ("Crazy Cat Lady", (12341,)),
        ("I Could Say That This Cache Was Rare", (12347,)),
        ("Lose Your Illusion", (12352,)),
        ("Knock, Knock, Knock on Wood", (12366,)),
        ("Firefighter", (12369,)),
        ("I Love the Smell of Saronite in the Morning", (12373,)),
        ("One Light in the Darkness", (12387,)),
    ]),
    ("Glory of the Uldir Raider (Mount: Bloodgorged Crawg)", (12806,), [
        ("Double Dribble", (12551,)),
        ("Elevator Music", (12937,)),
        ("Parental Controls", (12938,)),
        ("Thrash Mouth - All Stars", (12823,)),
        ("What's in the Box?", (12828,)),
        ("Now We Got Bad Blood", (12772,)),
        ("Edgelords", (12830,)),
        ("Existential Crisis", (12836,)),
    ]),
    ("Glory of the Wartorn Hero (Mount: Reins of the Obsidian Krolusk)", (12812,), [
        ("Pecking Order", (12550,)),
        ("I'm in Charge Now!", (12548,)),
        ("That Sweete Booty", (12998,)),
        ("Losing My Profession", (12489,)),
        ("Run Wild Like a Man On Fire", (12495,)),
        ("Alchemical Romance", (12490,)),
        ("Breath of the Shrine", (12600,)),
        ("The Void Lies Sleeping", (12601,)),
        ("Trust No One", (12602,)),
        ("Bringing Hexy Back", (12270,)),
        ("Gold Fever", (12272,)),
        ("It's Lit!", (12273,)),
        ("Not a Fun Guy", (12549,)),
        ("Taint Nobody Got Time For That", (12498,)),
        ("Sporely Alive", (12499,)),
        ("Remix to Ignition", (12457,)),
        ("Shot Through the Heart", (12462,)),
        ("Pitch Invasion", (12855,)),
        ("Ready for Raiding VI", (12854,)),
        ("Stand by Me", (12727,)),
        ("A Fish Out of Water", (12726,)),
        ("It Belongs in a Mausoleum!", (12722,)),
        ("How to Keep a Mummy", (12723,)),
        ("Wrap God", (12721,)),
    ]),
    ("Glory of the Dazar'alor Raider (Mount: Dazar'alor Windreaver)", (13315,), [
        ("Can I Get a Hek Hek Hek Yeah?", (13316,)),
        ("Walk the Dinosaur", (13325,)),
        ("Praise the Sunflower", (13345,)),
        ("Barrel of Monkeys", (13383,)),
        ("Snow Fun Allowed", (13410,)),
        ("I Got Next!", (13401,)),
        ("Hidden Dragon", (13431,)),
        ("De Lurker Be'loa", (13430,)),
        ("We Got Spirit, How About You?", (13425,)),
    ]),
    ("Glory of the Eternal Raider (Mount: Azshari Bloatray)", (13687,), [
        ("You and What Army?", (13684,)),
        ("Fun Run", (13767,)),
        ("Intro to Marine Biology", (13628,)),
        ("Simple Geometry", (13629,)),
        ("If It Pleases the Court", (13633,)),
        ("A Smack of Jellyfish", (13724,)),
        ("Lactose Intolerant", (13716,)),
        ("The Best of Us", (13768,)),
    ]),
    ("Glory of the Ny'alotha Raider (Mount: Wriggling Parasite)", (14146,), [
        ("Smoke Test", (14019,)),
        ("Mana Sponge", (14008,)),
        ("Phase 3: Prophet", (14037,)),
        ("Buzzer Beater", (14024,)),
        ("Realizing Your Potential", (14023,)),
        ("You Can Pet the Dog, But...", (13990,)),
        ("Temper Tantrum", (14026,)),
        ("Total Annihilation", (14139,)),
        ("How? Isn't it Obelisk?", (13999,)),
        ("Bloody Mess", (14038,)),
        ("Cleansing Treatment", (14147,)),
        ("It's Not A Cult", (14148,)),
    ]),
    ("Glory of the Shadowlands Hero (Mount: Voracious Gorger)", (14322,), [
        ("Bountiful Harvest", (14295,)),
        ("Surgeon's Supplies", (14320,)),
        ("Ready for Raiding VII", (14285,)),
        ("Hooked On Hydroponics", (14503,)),
        ("Someone Could Trip on These!", (14291,)),
        ("Hunger for Knowledge", (14375,)),
        ("Full Gores Meal", (14347,)),
        ("Going Viral", (14296,)),
        ("Riding with my Slimes", (14292,)),
        ("Picking Up the Pieces", (14567,)),
        ("Breaking Bad", (14284,)),
        ("Nobody Puts Denathrius in a Corner", (14352,)),
        ("Couple's Therapy", (14374,)),
        ("Highly Communicable", (14354,)),
        ("Thinking with...", (14606,)),
        ("Goliath Offline", (14331,)),
        ("ExSPEARiential", (14323,)),
        ("I Can See My House From Here", (14327,)),
        ("Three Choose One", (14297,)),
        ("Fresh Meat!", (14607,)),
        ("Royal Rumble", (14533,)),
        ("Residue Evil", (14286,)),
        ("I Only Have Eyes For You", (14290,)),
        ("Kaal-ed Shot", (14289,)),
    ]),
    ("Glory of the Nathria Raider (Mount: Rampart Screecher)", (14355,), [
        ("Blind as a Bat", (14293,)),
        ("Taking Care of Business", (14523,)),
        ("Burning Bright", (14608,)),
        ("Private Stock", (14617,)),
        ("Feed the Beast", (14376,)),
        ("I Don't Know What I Expected", (14524,)),
        ("Pour Decision Making", (14619,)),
        ("Dirtflap's Revenge", (14294,)),
        ("Feed Me, Seymour!", (14525,)),
        ("Clear Conscience", (14610,)),
    ]),
    ("Glory of the Dominant Raider (Mount: Hand of Hrestimorak)", (15130,), [
        ("Name A Better Duo, I'll Wait", (14998,)),
        ("Eye Wish You Were Here", (15065,)),
        ("To the Nines", (15003,)),
        ("Tormentor's Tango", (15105,)),
        ("I Used to Bullseye Deeprun Rats Back Home", (15058,)),
        ("Whack-A-Soul", (15131,)),
        ("Knowledge is Power", (15132,)),
        ("Flawless Fate", (15040,)),
        ("Together Forever", (15108,)),
        ("This World is a Prism", (15133,)),
    ]),
    ("Glory of the Sepulcher Raider (Mount: Shimmering Aurelid)", (15491,), [
        ("Amidst Ourselves", (15315,)),
        ("Four Ring Circus", (15397,)),
        ("Power ON", (15381,)),
        ("Shimmering Secrets", (15386,)),
        ("The Protoform Matrix", (15419,)),
        ("We Are All Made of Stars", (15396,)),
        ("Where the Wild Corgis Are", (15400,)),
        ("Wisdom Comes From the Desert", (15401,)),
        ("Xy Never, Ever Marks the Spot.", (15398,)),
        ("Damnation Aviation", (15494,)),
    ]),
    ("Glory of the Dragonflight Hero (Mount: Shellack)", (16295,), [
        ("See Me After Class", (16434,)),
        ("Duck, Duck, Spruce!", (16329,)),
        ("Growlbossify", (16296,)),
        ("All Bark, All Bite", (16430,)),
        ("So You Can Kill This in a Way That Matters...", (16404,)),
        ("Toxicity Strike Team", (16517,)),
        ("Hungry Hungry Hornswog", (16426,)),
        ("Go With the Flow", (16427,)),
        ("Knowledge is... Preserved?", (16438,)),
        ("Ready for Raiding VIII", (16432,)),
        ("Liquid Hot Magma", (16453,)),
        ("Are You My Broodmother?", (16440,)),
        ("Dragon Kill Points", (16402,)),
        ("Does Steam Do Fire Damage?", (16320,)),
        ("You Must Be Made of Hide", (16330,)),
        ("Icy What You Did There", (16445,)),
        ("The Cracked Crystal", (16331,)),
        ("What Are The Chances...", (16447,)),
        ("Weapons of the Maruukai", (16456,)),
        ("Ohuna Incubation", (16620,)),
        ("Nokhud Deed Goes Unnoticed", (16602,)),
        ("It's a Trogg Eat Trogg World", (16337,)),
        ("No, You're Stunning!", (16282,)),
        ("Like Sands Through the Hourglass", (16281,)),
    ]),
    ("Glory of the Vault Raider (Mount: Raging Magmammoth)", (16355,), [
        ("What Frozen Things Do", (16335,)),
        ("Little Friends", (16365,)),
        ("The Lunker Below", (16364,)),
        ("I Was Saving That For Later", (16419,)),
        ("Nothing But Air", (16458,)),
        ("The Power is MINE!", (16450,)),
        ("Incubation Extermination", (16442,)),
        ("The Ol Raszle Daszle", (16451,)),
    ]),
    ("Glory of the Aberrus Raider (Mount: Shadowflame Shalewing)", (18251,), [
        ("Cosplate", (18229,)),
        ("I'll Make My Own Shadowflame", (18168,)),
        ("Tabula Rasa", (18173,)),
        ("Are You Even Trying?", (18228,)),
        ("Whac-A-Swog", (18230,)),
        ("Eggscellent Eggsecution", (18193,)),
        ("Escar-Go-Go-Go", (18172,)),
        ("Objects in Transit May Shatter", (18149,)),
        ("We'll Never See That Again, Surely", (17877,)),
    ]),
    ("Glory of the Dream Raider (Mount: Reins of the Shadow Dusk Dreamsaber)", (19349,), [
        ("Meaner Pastures", (19322,)),
        ("Cruelty Free", (19320,)),
        ("Swog Champion", (19321,)),
        ("Ducks In A Row", (19193,)),
        ("Don't Let the Doe Hit You On The Way Out", (19089,)),
        ("A Dream Within a Dream", (19394,)),
        ("Haven't We Done This Before?", (19319,)),
        ("Whelp, I'm Lost", (19393,)),
        ("Memories of Teldrassil", (19390,)),
    ]),
    ("Glory of the Nerub-ar Raider (Mount: Shadowed Swarmite)", (40232,), [
        ("Slimy Yet Satisfying", (40261,)),
        ("You Can't See Me", (40260,)),
        ("Sik Parry Bro", (40255,)),
        ("Cowabunga", (40262,)),
        ("Would You Still /love Me if I Was a Worm...", (40263,)),
        ("Kill Streak", (40264,)),
        ("Love is in the Lair", (40730,)),
        ("Missed 'Em by That Much", (40266,)),
    ]),
    ("Glory of the War Within Delver (Mount: Ivory Goliathus)", (40438,), [
        ("Delve Loremaster: War Within", (40537,)),
        ("The War Within: Leave No Treasure Unfound", (40506,)),
        ("Sporesweeper", (40445,)),
        ("Spider Senses", (40453,)),
        ("Daystormer", (40454,)),
        ("My First Nemesis or My New Nemesis or My Stab-Happy Nemesis", (40103, 41530, 42193,)),
        ("Brann Development or Branntastic", (40538, 40635,)),
    ]),
    ("Glory of the Liberation of Undermine Raider (Mount: Junkmaestro's Magnetomech)", (41286,), [
        ("Hold My Gear!", (41208,)),
        ("One Rank Higher", (41119,)),
        ("The Splash Zone", (41554,)),
        ("Just /Dance", (41338,)),
        ("Conveyor Slayer", (41711,)),
        ("Garbage In, Garbage Out", (41596,)),
        ("Sleep with the Fishes", (41337,)),
        ("Scheming on a Thing", (41347,)),
    ]),
    ("Glory of the Omega Raider (Mount: Umbral K'arroc)", (41597,), [
        ("Of Mice and Manaforges", (42118,)),
        ("Time to Vote! Cute or Scary?", (41613,)),
        ("Mother of All Tantrums", (41614,)),
        ("Cheat Meal", (41615,)),
        ("I See... Absolutely Nothing", (41616,)),
        ("Breaking the Fourth Wall", (41617,)),
        ("King's Ransom", (41618,)),
        ("Defying Gravity", (41619,)),
    ]),
    ("Glory of the Midnight Raider (Mount: Tenebrous Harrower)", (61380,), [
        ("Nothing to See Here", (62352,)),
        ("The Only Winning Move Is Not To Play", (62106,)),
        ("Hungry Hungry Hatchlings", (62058,)),
        ("It's Treason Then", (61514,)),
        ("Ready, Set, Snap!", (61911,)),
        ("Aura Farming", (61936,)),
        ("We Will, In Fact, See It Again", (61346,)),
        ("Falling Between The Quacks", (61454,)),
        ("Eggsistential Crisis", (61381,)),
        ("All the Things She Said", (62406,)),
    ]),
    ("Glory of the War Within Hero", (61566,), [
        ("Mythic: Ara-Kara, City of Echoes", (40375,)),
        ("Mythic: Cinderbrew Meadery", (40366,)),
        ("Mythic: City of Threads", (40379,)),
        ("Mythic: Darkflame Cleft", (40429,)),
        ("Mythic: Priory of the Sacred Flame", (40596,)),
        ("Mythic: The Dawnbreaker", (40604,)),
        ("Mythic: The Rookery", (40642,)),
        ("Mythic: The Stonevault", (40648,)),
        ("Mythic: Operation: Floodgate", (41341,)),
        ("Mythic: Eco-Dome Al'dani", (42782,)),
    ]),
    ("Glory of the Midnight Hero", (61568,), [
        ("Mythic: Den of Nalorakk", (61643,)),
        ("Mythic: Magisters' Terrace", (61214,)),
        ("Mythic: Maisara Caverns", (61645,)),
        ("Mythic: Murder Row", (41962,)),
        ("Mythic: Nexus-Point Xenas", (61647,)),
        ("Mythic: The Blinding Vale", (61649,)),
        ("Mythic: Voidscar Arena", (61510,)),
        ("Mythic: Windrunner Spire", (41291,)),
    ]),
    ("Glory of the Midnight Delver (Mount: Giganto Manis)", (61906,), [
        ("Delve Loremaster: Midnight", (61741,)),
        ("Midnight: Leave No Treasure Unfound", (61901,)),
        ("Curio Fanatic: Midnight", (61723,)),
        ("My Shady Nemesis or My Venomous Nemesis", (61797, 63326,)),
    ]),
    ("Glory of the Venomous Raider (Mount: Crimson Venomfang)", (63254,), [
        ("Well, Well, Little Sky", (63418,)),
        ("Is Venom Stasis A Joke To You?", (63250,)),
        ("Accidental Inclusion", (63645,)),
        ("Kept You Waiting Huh?", (63397,)),
        ("Jumping Through Hoops", (63391,)),
        ("Taking a Bite out of Slime", (63656,)),
        ("Watch Out Behind You", (63669,)),
        ("No Egg Scramble", (63609,)),
    ]),
]

PATHFINDERS = [
    ("Draenor Pathfinder (Mount: Soaring Skyterror)", (10018,), [
        ("Draenor Explorer", (8935,)),
        ("Loremaster of Draenor (A/H)", (9833, 9923,)),
        ("Securing Draenor (A/H)", (9564, 9562,)),
        ("Master Treasure Hunter", (10348,)),
        ("Tanaan Diplomat (A/H)", (10350, 10349,)),
    ]),
    ("Broken Isles Pathfinder, Part One (Reward: Increased Mount Speed in Broken Isles)", (11190,), [
        ("Broken Isles Explorer", (11188,)),
        ("Loremaster of Legion", (11157,)),
        ("Variety is the Spice of Life", (11189,)),
        ("Broken Isles Diplomat", (10672,)),
        ("A Glorious Campaign", (10994,)),
    ]),
    ("Broken Isles Pathfinder, Part Two (Reward: Increased Mount Speed in Broken Isles)", (11446,), [
        ("Broken Isles Pathfinder, Part One", (11190,)),
        ("Explore Broken Shore", (11543,)),
        ("Legionfall Commander", (11545,)),
    ]),
    ("Battle for Azeroth Pathfinder, Part One (Reward: Increased Mount Speed in Kul Tiras and Zandalar)", (12989,), [
        ("Battle for Azeroth Explorer", (12988,)),
        ("Azerothian Diplomat", (12947,)),
        ("Wide World of Quests", (13144,)),
        ("Loremaster of Kul Tiras (A) or Zandalar Forever! (H)", (12593, 12479,)),
        ("Ready for War (A/H)", (12510, 12509,)),
    ]),
    ("Battle for Azeroth Pathfinder, Part Two (Mount: Wonderwing 2.0) [also needs Revered: Rustbolt Resistance, plus Waveblade Ankoan (A) or The Unshackled (H)]", (13250,), [
        ("Battle for Azeroth Pathfinder, Part One", (12989,)),
        ("Explore Nazjatar", (13712,)),
        ("Explore Mechagon", (13776,)),
    ]),
    ("Dragon Isles Pathfinder", (19307,), [
        ("Waking Hope", (16334,)),
        ("Ohn'a'Roll", (15394,)),
        ("Azure Spanner", (16336,)),
        ("Just Don't Ask Me to Spell It", (16363,)),
        ("Embers of Neltharion", (17739,)),
        ("Dragon Isles Explorer", (16761,)),
        ("Explore Zaralek Cavern", (17766,)),
        ("Explore the Emerald Dream", (19309,)),
    ]),
    ("The War Within Pathfinder", (40231,), [
        ("The Isle of Dorn", (20118,)),
        ("The Ringing Deeps", (19560,)),
        ("Hallowfall", (20598,)),
        ("Azj-Kahet", (19559,)),
        ("Khaz Algar Explorer", (40790,)),
    ]),
    ("Midnight Pathfinder (Reward: Finery Funds)", (61839,), [
        ("The Midnight Explorer", (61854,)),
        ("Eversong In Reprise", (41802,)),
        ("One Does Not Simply Walk Into Harandar", (41804,)),
        ("For Zul'Aman!", (41803,)),
        ("Arator's Journey", (41805,)),
        ("Breaching the Voidstorm", (41806,)),
    ]),
]

HOLIDAY_METAS = [
    ("What a Long, Strange Trip It's Been (Mount: Violet Proto-Drake)", (2144,), [
        ("To Honor One's Elders", (913,)),
        ("Fool For Love", (1693,)),
        ("Noble Gardener", (2798,)),
        ("For the Children", (1793,)),
        ("The Flame Warden (A) or The Flame Keeper (H)", (1038, 1039,)),
        ("Brewmaster", (1683,)),
        ("Hallowed Be Thy Name", (1656,)),
        ("Merrymaker", (1691,)),
    ]),
]


# ==============================================================================
# FUTURE REFERENCE: the "account" object (seen Dec 2026)
# The bookmarklet saves localStorage "characters" and all of "account", in one
# file. The script reads only these from "account":
#   characters     - every character, synced or not: {auth, id, meta}
# The rest is saved but unused. Collection analysis is not planned, because these
# hold only numeric IDs and would need a name lookup:
#   appearanceIds, mountIds, toyIds, heirloomIds  - lists of IDs
#   pets           - list of {id, level, quality}
#   decor          - was empty
#   lastImportedAt
# Each character also has skills [{tierId, points}] and recipeIds (no names).
# If reconsidered: github.com/ipoltorak/wow-text-en had mount and pet names
# that matched nearly all of those IDs.
# ==============================================================================


def resolve_local_file(filename):
    for candidate in (Path.cwd() / filename, Path(__file__).resolve().parent / filename):
        if candidate.is_file():
            return candidate
    return None


def export_time(path):
    """When an export was made: the timestamp in its name, else the file's date."""
    match = EXPORT_PATTERN.fullmatch(path.name)
    if match.group(1):
        try:
            return datetime.strptime(match.group(1), "%Y%m%d-%H%M%S").timestamp()
        except ValueError:
            pass
    return path.stat().st_mtime


def find_newest_export():
    """Newest export in the current folder or the script's folder."""
    found = [
        path
        for folder in (Path.cwd(), Path(__file__).resolve().parent)
        for path in folder.glob("*.json")
        if EXPORT_PATTERN.fullmatch(path.name) and path.is_file()
    ]
    return max(found, key=export_time) if found else None


def find_input_file(file_args):
    if file_args:
        p = Path(file_args[0]).expanduser()
        if p.is_file():
            return p
        print(f"Error: File not found: {p}", file=sys.stderr)
        sys.exit(1)

    found = find_newest_export()
    if found:
        return found

    print("Could not find an exported 'wow-completionism.object*.json' file.")
    print("Move your export into the same folder as this script,")
    print("or pass the file path as an argument:")
    print(f"  py {Path(__file__).name} \"path/to/your-file.json\"")
    print(f"  (Run `py {Path(__file__).name} --help` for full setup instructions.)")
    sys.exit(1)


def run_reputations(chars):
    by_fid = defaultdict(list)
    for c in chars:
        meta = c.get("meta") or {}
        auth = c.get("auth") or {}
        cname = meta.get("name") or auth.get("name")
        realm = meta.get("realmName") or auth.get("realm")
        side = meta.get("side", "?")
        lvl = meta.get("level", 0)
        for r in c.get("reputations") or []:
            fid = r.get("id")
            is_max = bool(r.get("isMax")) or (r.get("tierName") == "Exalted")
            tier = r.get("tier", 0)
            prog = r.get("tierProg", 0)
            tmax = r.get("tierMax", 0)
            tname = r.get("tierName", "?")
            by_fid[fid].append((is_max, tier, prog, tmax, tname, cname, realm, side, lvl))

    by_exp = defaultdict(list)
    for fid, (exp, name, fside, tags) in FACTIONS.items():
        entries = by_fid.get(fid, [])
        entries.sort(key=lambda x: (x[0], x[1], x[2]), reverse=True)
        by_exp[exp].append((fid, name, fside, tags, entries))

    for fid, entries in by_fid.items():
        if fid not in FACTIONS:
            entries.sort(key=lambda x: (x[0], x[1], x[2]), reverse=True)
            by_exp["Unmapped"].append((fid, f"Faction #{fid}", "?", ["UNMAPPED"], entries))

    print("#" * 78)
    print(f"# REPUTATIONS REPORT ({len(chars)} characters)")
    print("#" * 78 + "\n")

    for exp in EXP_ORDER:
        items = by_exp.get(exp, [])
        if not items:
            continue
        print("=" * 78)
        print(f"EXPANSION: {exp} ({len(items)} tracked)")
        print("=" * 78)

        maxed = [x for x in items if x[4] and x[4][0][0]]
        needed = [x for x in items if not (x[4] and x[4][0][0])]

        if maxed:
            print(f"  [MAXED: {len(maxed)}]")
            for fid, name, fside, tags, entries in sorted(maxed, key=lambda x: x[1]):
                ex_chars = [f"{e[5]}-{e[6]}" for e in entries if e[0]]
                tag_str = f" [{','.join(tags)}]" if tags else ""
                who = f"All {len(chars)} characters" if len(ex_chars) == len(chars) > 1 else ", ".join(ex_chars)
                print(f"    OK  {name} ({fid}){tag_str} -> {who}")

        if needed:
            print(f"  [INCOMPLETE: {len(needed)}]")
            for fid, name, fside, tags, entries in sorted(
                needed,
                key=lambda x: (x[4][0][1], x[4][0][2]) if x[4] else (-1, -1),
                reverse=True,
            ):
                tag_str = f" [{','.join(tags)}]" if tags else ""
                print(f"    --> {name} ({fid}, {fside}){tag_str}")
                if not entries:
                    print("        - (Untouched / Hidden on all characters)")
                    continue
                standings = defaultdict(list)  # identical standings share one line
                for is_max, tier, prog, tmax, tname, cname, realm, side, lvl in entries:
                    prog_str = f"{prog}/{tmax}" if tmax else f"{prog}"
                    standings[f"{tname} ({prog_str})"].append(f"{cname}-{realm} ({side}, Lvl {lvl})")
                for standing, who in standings.items():
                    print(f"        - {standing}: {', '.join(who)}")
        print()


def character_name(c):
    meta = c.get("meta") or {}
    auth = c.get("auth") or {}
    return f"{meta.get('name') or auth.get('name')}-{meta.get('realmName') or auth.get('realm')}"


def character_key(c):
    auth = c.get("auth") or {}
    return tuple(str(auth.get(k) or "").lower() for k in ("region", "realm", "name"))


def run_sync_dates(chars, account_chars):
    today = date.today()
    rows = []
    for c in chars:
        stamp = str(c.get("lastImportedAt") or "")[:10]
        try:
            stale = (today - datetime.strptime(stamp, "%Y-%m-%d").date()).days > STALE_DAYS
        except ValueError:
            stamp, stale = "unknown", False
        rows.append((stamp, character_name(c), "*" if stale else " "))

    print("=" * 78)
    print("CHARACTER SYNC DATES (oldest first)")
    print("=" * 78)
    print("This report shows each character as of its last sync.")
    print(f"Characters not synced in the last {STALE_DAYS} days show * after their sync date.")
    if account_chars:
        print("Characters never synced on Completionism are listed separately below.\n")
    else:
        print("Characters never synced on Completionism are NOT shown.\n")
    print("  Last synced   Character")
    for stamp, name, mark in sorted(rows):
        print(f"  {stamp:<10}{mark}   {name}")
    print()

    if not account_chars:
        return
    synced = {character_key(c) for c in chars}
    never = [c for c in account_chars if character_key(c) not in synced]
    if not never:
        print("Every character on the account list has been synced.\n")
        return
    never.sort(key=lambda c: (-((c.get("meta") or {}).get("level") or 0), character_name(c)))
    print(f"NEVER SYNCED ({len(never)}) - this report has no progress data for them:")
    print("  Level   Character")
    for c in never:
        level = (c.get("meta") or {}).get("level") or "?"
        print(f"  {level:<5}   {character_name(c)}")
    print()


def has_any(ach_set, id_tuple):
    return any(aid in ach_set for aid in id_tuple)


def print_meta_group(union_ach, tree, unit_label):
    for meta_name, meta_ids, subs in tree:
        done = has_any(union_ach, meta_ids)
        done_subs = [sname for sname, sids in subs if has_any(union_ach, sids)]
        need_subs = [f"{sname} {sids}" for sname, sids in subs if not has_any(union_ach, sids)]
        status = "COMPLETE" if done else f"INCOMPLETE ({len(done_subs)}/{len(subs)} tracked {unit_label})"
        if not done and subs and len(done_subs) == len(subs):
            status = f"CHECK IN GAME: all tracked {unit_label} done, meta not recorded"
        print(f"  [{status}] {meta_name} {meta_ids}")
        if not done and subs:
            if done_subs:
                print(f"    Done:   {', '.join(done_subs)}")
            if need_subs:
                print(f"    Needed: {', '.join(need_subs)}")


def run_achievements(chars):
    union_ach = set()
    for c in chars:
        union_ach.update(c.get("achievementIds") or [])

    print("#" * 78)
    print(f"# ACHIEVEMENTS REPORT ({len(union_ach)} unique completed IDs across {len(chars)} chars)")
    print("#" * 78 + "\n")

    print("=" * 78)
    print("LOREMASTER METAS (The Loremaster: 7520)")
    print("=" * 78)
    tl_done = 7520 in union_ach
    print(f"  Overall 'The Loremaster' (7520): {'COMPLETE' if tl_done else 'INCOMPLETE'}\n")
    print_meta_group(union_ach, LOREMASTER_TREE, "parts")
    print()

    print("=" * 78)
    print("EXPANSION META ACHIEVEMENTS")
    print("=" * 78)
    print_meta_group(union_ach, EXPANSION_METAS, "parts")
    print()

    for title, tree in (("GLORY META ACHIEVEMENTS (Dungeons, Raids, Delves)", GLORY_METAS),
                        ("PATHFINDER ACHIEVEMENTS", PATHFINDERS),
                        ("HOLIDAY META ACHIEVEMENT", HOLIDAY_METAS)):
        print("=" * 78)
        print(title)
        print("=" * 78)
        print_meta_group(union_ach, tree, "parts")
        print()


def run_preferences():
    prefs_path = resolve_local_file(PREFS_FILENAME)
    print("=" * 78)
    print(f"USER PREFERENCES & CHARACTER DESIGNATIONS ({PREFS_FILENAME})")
    print("=" * 78)
    if prefs_path:
        content = prefs_path.read_text(encoding="utf-8-sig", errors="replace").strip()
        if content:
            print(content)
        else:
            print(f"  ({PREFS_FILENAME} exists but is empty.)")
    else:
        print(f"  (No {PREFS_FILENAME} found. Create one in the same folder as this script")
        print("   to persist character reservations, goals, or notes across sessions.)")
    print("=" * 78 + "\n")


def get_output_filename(show_rep, show_ach):
    if show_rep and not show_ach:
        return "wow-completionism.output-only-reputation.txt"
    if show_ach and not show_rep:
        return "wow-completionism.output-only-achievement.txt"
    return "wow-completionism.output.txt"


def main():
    args = sys.argv[1:]
    flags = {a for a in args if a.startswith("-")}
    files = [a for a in args if not a.startswith("-")]

    if "--help" in flags or "-h" in flags:
        print_handoff_preamble()
        return

    unknown = flags - {"--rep", "--ach", "--quiet", "-q", "--help", "-h"}
    if unknown:
        print(f"Error: Unknown option: {' '.join(sorted(unknown))} (try --help)", file=sys.stderr)
        sys.exit(1)

    path = find_input_file(files)
    quiet = ("--quiet" in flags) or ("-q" in flags)

    show_rep = "--rep" in flags
    show_ach = "--ach" in flags
    if not (show_rep or show_ach):
        show_rep = show_ach = True

    out_name = get_output_filename(show_rep, show_ach)
    out_path = Path(__file__).resolve().parent / out_name
    cmd_str = " ".join([Path(sys.argv[0]).name] + args)

    try:
        with open(path, "r", encoding="utf-8-sig") as f:
            chars = json.load(f)
    except (OSError, ValueError) as e:
        print(f"Error: Could not read {path.name}: {e}", file=sys.stderr)
        print("Export the file again with the bookmarklet (see --help).", file=sys.stderr)
        sys.exit(1)
    account_chars = []
    if isinstance(chars, dict):  # {"characters": [...], "account": {...}}
        account = chars.get("account")
        if isinstance(account, dict):
            account_chars = [c for c in account.get("characters") or [] if isinstance(c, dict)]
        chars = chars.get("characters")
    if not isinstance(chars, list) or not all(isinstance(c, dict) for c in chars):
        print(f"Error: {path.name} is not a Completionism character export.", file=sys.stderr)
        sys.exit(1)

    buf = io.StringIO()
    with contextlib.redirect_stdout(buf):
        print_handoff_preamble(path, cmd_str=cmd_str, out_name=out_name)
        run_sync_dates(chars, account_chars)
        if show_rep:
            run_reputations(chars)
        if show_ach:
            run_achievements(chars)
        run_preferences()
        print(f"Next: attach {out_name} to a new AI conversation and ask for help with it (see STEP 4).\n")

    report_text = buf.getvalue()
    out_path.write_text(report_text, encoding="utf-8")

    if quiet:
        print(f"Command:     {cmd_str}")
        print(f"Input file:  {path.name}")
        print(f"Output file: {out_name}")
    else:
        print(report_text, end="")


if __name__ == "__main__":
    main()
