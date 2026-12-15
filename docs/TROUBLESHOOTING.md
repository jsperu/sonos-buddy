# Dépannage — sonos-buddy

## Les enceintes Sonos n'apparaissent pas

1. **Même réseau** : Mac et enceintes sur le même Wi-Fi, sans *isolation client* ni *AP isolation*
   activée sur le point d'accès (souvent actif sur les réseaux invités).
2. **VLAN** : si les Sonos sont sur un VLAN séparé, autorisez le trafic UDP 1900 (SSDP) et
   UDP 5353 (mDNS) entre le Mac et ce VLAN, ainsi que le TCP 1400.
3. **Pare-feu macOS** : Réglages système → Réseau → Pare-feu → autorisez les connexions
   entrantes pour `airupnp` et `SwiftBar` (ou désactivez le pare-feu sur le réseau domestique).
4. **Vérifiez le pont** : `tail -f ~/Library/Logs/sonos-buddy/airconnect.log` doit montrer la
   découverte SSDP des enceintes. Relancez le LaunchAgent :
   `launchctl unload ~/Library/LaunchAgents/com.sonos-buddy.airconnect.plist && launchctl load ~/Library/LaunchAgents/com.sonos-buddy.airconnect.plist`

## Ports utilisés

| Protocole | Port | Usage |
|---|---|---|
| UDP | 1900 | SSDP — découverte des enceintes Sonos par airupnp |
| UDP | 5353 | mDNS/Bonjour — annonce des récepteurs AirPlay |
| TCP | 1400 | UPnP Sonos — contrôle local via SoCo (menu bar) |
| TCP | éphémères | Sessions AirPlay |

## Le menu SwiftBar affiche « Aucune enceinte trouvée »

- Vérifiez le réseau (voir ci-dessus) : SoCo découvre aussi en SSDP (UDP 1900) + TCP 1400.
- Testez manuellement : `.venv/bin/python -c "import soco; print(soco.discover())"`.
- Le plugin est copié dans `~/Library/Application Support/SwiftBar/Plugins/sonos_buddy.py`
  avec un shebang vers le `.venv` ; si vous avez déplacé le repo, réexécutez `./install.sh`.

## Firmware récent incompatible avec SoCo

Certains firmwares récents restreignent l'API UPnP locale. Fallback : la **Local API Sonos**
(websocket `:1443`, compte développeur gratuit sur developer.sonos.com) — piste d'évolution,
non fournie par ce kit.

## Veille du Mac

Mac en veille → le pont AirConnect est suspendu → les sorties AirPlay Sonos disparaissent
des sorties disponibles. C'est un comportement accepté et documenté : réveillez le Mac pour
rejouer vers une enceinte Sonos.

## AirPlay vers un groupe

AirPlay vers **n'importe quel membre** d'un groupe Sonos fait jouer **tout le groupe** :
la sélection de la sortie se fait côté macOS, le groupage côté Sonos (géré dans l'app S2 ou
d via le menu bar).

## Conflits avec l'app S2

- S2 et ce kit coexistent, mais évitez de modifier les mêmes groupes simultanément depuis S2
  et le menu bar pour ne pas créer d'état incohérent.
- Sur Mac, S2 est une app Intel/Rosetta : c'est précisément ce que ce kit évite d'ouvrir.
