#!/usr/bin/env python3
"""sonos-buddy : plugin SwiftBar pour piloter les enceintes Sonos depuis la barre de menu macOS.

Sans argument : imprime le menu au format SwiftBar sur stdout.
Avec arguments : exécute une sous-commande (apply, join, ungroup, playpause, vol, mute).
"""

import json
import os
import sys

CONFIG_DIR = os.environ.get("SONOS_BUDDY_CONFIG_DIR", os.path.expanduser("~/.config/sonos-buddy"))
PRESETS_FILE = os.path.join(CONFIG_DIR, "presets.json")
SCRIPT_PATH = os.path.abspath(__file__)

USAGE = ("usage: sonos_buddy.py [apply <préréglage> | join <coord> <membre> | "
         "ungroup <nom> | playpause <nom> | vol <nom> <delta> | mute <nom>]")


def log_error(message):
    sys.stderr.write("[sonos-buddy] %s\n" % message)


def get_soco():
    import soco
    return soco


def clamp_volume(value):
    return max(0, min(100, int(value)))


def load_presets(path=None):
    if path is None:
        path = PRESETS_FILE
    try:
        with open(path, "r", encoding="utf-8") as fh:
            data = json.load(fh)
    except FileNotFoundError:
        return []
    except (OSError, ValueError) as exc:
        log_error("lecture de %s impossible: %s" % (path, exc))
        return []
    presets = data.get("presets", [])
    return presets if isinstance(presets, list) else []


def discover_players():
    players = get_soco().discover()
    if not players:
        return []
    return sorted(players, key=lambda p: p.player_name.lower())


def find_player(players, name):
    for player in players:
        if player.player_name == name:
            return player
    return None


def group_of(player):
    group = getattr(player, "group", None)
    if group is None:
        return None, []
    members = list(getattr(group, "members", None) or [])
    return getattr(group, "coordinator", None), members


def track_label(player):
    try:
        info = player.get_current_track_info() or {}
    except Exception:
        return "—"
    title = info.get("title") or "—"
    artist = info.get("artist")
    if artist:
        return "%s — %s" % (title, artist)
    return title


def escape_param(value):
    return str(value).replace("\\", "\\\\").replace('"', '\\"')


def action(label, *params):
    args = " ".join('param%d="%s"' % (i + 1, escape_param(value)) for i, value in enumerate(params))
    return '%s | bash="%s" %s refresh=true terminal=false' % (label, SCRIPT_PATH, args)


def build_menu(players, presets):
    lines = []
    if not players:
        lines.append("🎵 Aucune enceinte trouvée (vérifier le réseau)")
        lines.append("---")
        lines.append(action("Relancer la découverte"))
        return "\n".join(lines) + "\n"

    groups = {}
    for player in players:
        coord, members = group_of(player)
        if coord is not None and len(members) > 1:
            groups[coord.player_name] = len(members)

    lines.append("🎵 %d enceinte(s) · %d groupe(s) actif(s)" % (len(players), len(groups)))
    lines.append("---")

    if presets:
        lines.append("Préréglages")
        for preset in presets:
            name = preset.get("name", "")
            if name:
                lines.append(action("▶ %s" % name, "apply", name))
        lines.append("---")

    for player in players:
        coord, members = group_of(player)
        in_group = len(members) > 1
        marker = "[x]" if in_group else "[ ]"
        role = ""
        if in_group and coord is not None:
            if coord.player_name == player.player_name:
                role = " (coordinateur)"
            else:
                role = " (groupe «%s»)" % coord.player_name
        try:
            volume = int(player.volume)
        except Exception:
            volume = 0
        try:
            muted = bool(player.mute)
        except Exception:
            muted = False
        try:
            playing = player.play_state == "PLAYING"
        except Exception:
            playing = False

        header = "%s %s%s — vol %d%%%s — %s" % (
            marker, player.player_name, role, volume,
            " 🔇" if muted else "", track_label(player))
        if playing:
            header += " ▶"
        lines.append(header)

        toggle = "⏸ Pause" if playing else "▶ Lecture"
        lines.append(action("  %s — %s" % (toggle, player.player_name), "playpause", player.player_name))
        lines.append(action("  🔊 +10 — %s" % player.player_name, "vol", player.player_name, "10"))
        lines.append(action("  🔉 -10 — %s" % player.player_name, "vol", player.player_name, "-10"))
        mute_label = "🔈 Réactiver le son" if muted else "🔇 Muet"
        lines.append(action("  %s — %s" % (mute_label, player.player_name), "mute", player.player_name))
        if in_group:
            lines.append(action("  Quitter le groupe — %s" % player.player_name, "ungroup", player.player_name))
        else:
            for other in players:
                if other.player_name == player.player_name:
                    continue
                lines.append(action("  Rejoindre «%s»" % other.player_name,
                                    "join", other.player_name, player.player_name))
        lines.append("---")

    if lines and lines[-1] == "---":
        lines.pop()
    return "\n".join(lines) + "\n"


def cmd_apply(players, preset_name):
    for preset in load_presets():
        if preset.get("name") == preset_name:
            coord = find_player(players, preset.get("coordinator", ""))
            if coord is None:
                log_error("apply: coordinateur «%s» introuvable" % preset.get("coordinator"))
                return 1
            failed = False
            for member_name in preset.get("members", []):
                member = find_player(players, member_name)
                if member is None:
                    log_error("apply: enceinte «%s» introuvable" % member_name)
                    failed = True
                    continue
                member.join(coord)
            return 1 if failed else 0
    log_error("apply: préréglage «%s» introuvable" % preset_name)
    return 1


def cmd_join(players, coord_name, member_name):
    coord = find_player(players, coord_name)
    member = find_player(players, member_name)
    if coord is None or member is None:
        log_error("join: «%s» ou «%s» introuvable" % (coord_name, member_name))
        return 1
    member.join(coord)
    return 0


def cmd_ungroup(players, name):
    player = find_player(players, name)
    if player is None:
        log_error("ungroup: «%s» introuvable" % name)
        return 1
    player.unjoin()
    return 0


def cmd_playpause(players, name):
    player = find_player(players, name)
    if player is None:
        log_error("playpause: «%s» introuvable" % name)
        return 1
    if player.play_state == "PLAYING":
        player.pause()
    else:
        player.play()
    return 0


def cmd_vol(players, name, delta):
    player = find_player(players, name)
    if player is None:
        log_error("vol: «%s» introuvable" % name)
        return 1
    player.set_volume(clamp_volume(int(player.volume) + int(delta)))
    return 0


def cmd_mute(players, name):
    player = find_player(players, name)
    if player is None:
        log_error("mute: «%s» introuvable" % name)
        return 1
    player.mute = not player.mute
    return 0


def main(argv):
    if len(argv) == 1:
        try:
            players = discover_players()
        except Exception as exc:
            log_error("découverte impossible: %s" % exc)
            players = []
        sys.stdout.write(build_menu(players, load_presets()))
        return 0

    command, args = argv[1], argv[2:]
    handlers = {
        "apply": (cmd_apply, 1),
        "join": (cmd_join, 2),
        "ungroup": (cmd_ungroup, 1),
        "playpause": (cmd_playpause, 1),
        "vol": (cmd_vol, 2),
        "mute": (cmd_mute, 1),
    }
    if command not in handlers:
        log_error(USAGE)
        return 2
    handler, arity = handlers[command]
    if len(args) != arity:
        log_error(USAGE)
        return 2
    if command == "vol":
        try:
            int(args[1])
        except ValueError:
            log_error(USAGE)
            return 2

    try:
        players = discover_players()
    except Exception as exc:
        log_error("découverte impossible: %s" % exc)
        players = []

    try:
        return handler(players, *args)
    except Exception as exc:
        log_error("%s a échoué: %s" % (command, exc))
        return 1


if __name__ == "__main__":
    sys.exit(main(sys.argv))
