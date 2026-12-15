# sonos-buddy

Kit open-source (MIT) pour utiliser **toutes** vos enceintes Sonos — anciens modèles non-AirPlay
(Play:1, Play:3, Play:5 gen 1, Connect) comme récents modèles AirPlay 2 (One, Era, Five) — depuis
la barre de menu de votre Mac Apple Silicon, **sans ouvrir l'app Sonos S2**.

- Toutes les enceintes Sonos apparaissent comme **sorties AirPlay natives** dans l'app Musique,
  Control Center et le menu Volume de macOS.
- **Grouper / dégrouper** des enceintes depuis la barre de menu, avec l'état réel (groupes actifs,
  volume, lecture en cours).
- 100 % natif arm64 (aucun Rosetta), 100 % local, gratuit.
- Agnostique : aucun nom d'enceinte ni IP en dur dans le code ; découverte automatique ;
  configuration personnelle dans `~/.config/sonos-buddy/`.

## Prérequis

- macOS 13 (Ventura) ou ultérieur, **Apple Silicon (arm64)** — le script d'installation refuse
  explicitement les autres architectures.
- [Homebrew](https://brew.sh).
- Mac et enceintes Sonos sur le **même Wi-Fi**, sans isolation client/point d'accès.
- Ports réseau : **UDP 1900** (SSDP), **UDP 5353** (mDNS/Bonjour), **TCP 1400** (UPnP Sonos),
  plus des ports éphémères pour AirPlay. Voir `docs/TROUBLESHOOTING.md` pour le pare-feu macOS.

## Installation (une commande)

```bash
./install.sh
```

L'installation :

1. vérifie macOS + arm64 ;
2. installe **SwiftBar** via Homebrew si absent ;
3. crée un `.venv` Python et installe `soco>=0.30` ;
4. télécharge la release **épinglée** (`1.12.7`) du projet
   [philippe44/AirConnect](https://github.com/philippe44/AirConnect), vérifie son empreinte
   **SHA-256** puis extrait le binaire `airupnp` **macOS arm64** dans `bin/` ;
5. génère et charge le LaunchAgent `com.sonos-buddy.airconnect` (démarrage auto au login,
   logs dans `~/Library/Logs/sonos-buddy/`) ;
6. copie le plugin dans `~/Library/Application Support/SwiftBar/Plugins/sonos_buddy.py`
   (shebang réécrit vers le Python du `.venv`) ;
7. crée `~/.config/sonos-buddy/presets.json` depuis l'exemple si absent.

Désinstallation (conserve le repo et la config) :

```bash
./uninstall.sh
```

## Utilisation

- **Sorties AirPlay** : ouvrez Control Center → Son (ou l'app Musique → sortie audio)
  et choisissez votre enceinte ou groupe Sonos. AirPlay vers un membre d'un groupe Sonos fait
  jouer **tout le groupe**.
- **Barre de menu** : cliquez sur l'icône SwiftBar → résumé, préréglages, puis une section par
  enceinte (`[x]` = dans un groupe, `[ ]` = seule) avec volume, morceau en cours et actions
  (lecture/pause, volume ±10, muet, rejoindre/quitter un groupe).

### Préréglages (`~/.config/sonos-buddy/presets.json`)

```json
{
  "presets": [
    {
      "name": "Salon complet",
      "coordinator": "Salon",
      "members": ["Era 100"]
    }
  ]
}
```

Les noms sont des `player_name` Sonos (jamais d'IP). La variable d'environnement
`SONOS_BUDDY_CONFIG_DIR` permet de surcharger le dossier de configuration (utilisée par les tests).

## Architecture

```
┌────────────────────┐   AirPlay (mDNS/Bonjour, ports éphémères)   ┌─────────────────────────┐
│  macOS             │ ◄────────────────────────────────────────► │ airupnp (AirConnect)     │
│  Musique / Control │                                            │  LaunchAgent            │
│  Center / Volume   │                                            │  découvre les Sonos    │
└────────────────────┘                                            │  en SSDP (UDP 1900)     │
        ▲                                                         └───────────┬─────────────┘
        │ SwiftBar (barre de menu)                                         │ UPnP (TCP 1400)
┌────────────────────┐                                                      ▼
│  sonos_buddy.py     │ ◄────────── HTTP UPnP local (TCP 1400, via SoCo) ──► ┌─────────────┐
│  (plugin SwiftBar) │                                                   │  enceintes  │
└────────────────────┘                                                   │  Sonos      │
                                                                         └─────────────┘
```

- **Composant A — pont AirPlay → Sonos** : le binaire `airupnp` d'AirConnect annonce chaque Sonos
  comme récepteur AirPlay. Sélection de la sortie côté macOS, groupage côté Sonos.
- **Composant B — menu bar** : SwiftBar + `src/sonos_buddy.py` (SoCo, UPnP local TCP 1400) pour
  groupes, volume et lecture.

## Tests (100 % locaux, aucun accès réseau)

```bash
python3 -m py_compile src/sonos_buddy.py tests/test_sonos_buddy.py
bash -n install.sh uninstall.sh
python3 -m unittest discover -s tests -v
```

Les tests injectent un faux module `soco` dans `sys.modules` (3 enceintes simulées : 2 groupées
+ 1 seule) et vérifient le menu généré ainsi que chaque sous-commande.

## Limites connues

- Mac en veille → les sorties AirPlay (pont AirConnect) sont indisponibles.
- Le rendu réel du menu SwiftBar et le pont AirConnect ne se valident que sur un vrai Mac.
- Voir `docs/TROUBLESHOOTING.md` (Sonos invisibles, pare-feu, veille, conflits avec S2,
  fallback Local API Sonos sur websocket `:1443` si un firmware récent bloque SoCo).

## Licence

[MIT](LICENSE)

## Contributing

Issues et pull requests bienvenues. Merci de garder le code agnostique (aucune IP, aucun nom
d'enceinte en dur) et les tests 100 % locaux.
