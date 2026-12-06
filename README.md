# Sans Veille

Petite fenêtre Windows qui empêche la mise en veille du PC — sans service, sans
installation, sans dépendance.

<p align="center">
  <img src="docs/screenshot-inactif.png" width="300" alt="Sans Veille inactif">
  &nbsp;&nbsp;
  <img src="docs/screenshot-actif.png" width="300" alt="Sans Veille actif">
</p>

## Fonctionnalités

- **Blocage de la veille** via l'API Windows `SetThreadExecutionState`
  (`ES_CONTINUOUS | ES_SYSTEM_REQUIRED`, ré-armé toutes les 30 s).
- **Garder l'écran allumé** en option (`ES_DISPLAY_REQUIRED`).
- **Arrêt automatique** après 5 à 720 minutes (durée réglable par pas de 5).
- **Chronomètre** de la session en cours et état visible en un coup d'œil.
- **Interface sombre moderne** : rendu Canvas, coins arrondis (Windows 11),
  barre de titre assortie, mise à l'échelle DPI.
- **Toujours au premier plan**, compacte, dans le coin inférieur droit.
- **Fermer la fenêtre libère la veille** immédiatement.
- **Zéro dépendance** : Python 3 + tkinter + ctypes.

## Installation

### Option 1 — Exécutable (recommandé)

1. Ouvrir la page [Releases](../../releases).
2. Télécharger `SansVeille.exe`.
3. Le lancer (aucune installation, aucun droit administrateur).

> L'exécutable n'est pas signé numériquement : Windows SmartScreen peut demander
> une confirmation au premier lancement (« Informations complémentaires » →
> « Exécuter quand même »).

### Option 2 — Depuis les sources

Prérequis : Windows 10/11 et Python 3.10 ou plus récent (l'installateur officiel
inclut tkinter).

```powershell
python app.py
```

ou double-cliquez sur `Lancer.vbs` pour démarrer sans fenêtre de console.

## Utilisation

| Action | Effet |
| --- | --- |
| Bouton power (ou `Espace` / `Entrée`) | Bascule le blocage de la veille |
| « Garder l'écran allumé » | Empêche aussi l'extinction de l'écran |
| « Arrêt automatique » | Active la limite de durée |
| « Durée » `−` / `+` | Ajuste la durée de 5 à 720 minutes |
| Fermer la fenêtre | Libère immédiatement la veille |

Un appui sur `−`/`+` qui ramène la durée sous le temps déjà écoulé coupe
immédiatement le blocage.

### Auto-test

```powershell
python app.py --selftest
```

Active le blocage pendant ~1,2 s puis se ferme. Utile pour vérifier qu'un build
fonctionne sans intervention.

## Compiler l'exécutable

Prérequis : Python 3.10+ et PyInstaller.

```powershell
python -m pip install -r requirements-dev.txt
powershell -ExecutionPolicy Bypass -File build.ps1
```

Le script régénère `icon.ico` puis produit `dist\SansVeille.exe` (un seul fichier,
sans console). L'icône est dessinée par `tools/make_icon.py` (aucune dépendance).

## Structure du projet

```
.
├── app.py                  # application (UI Canvas + logique Windows)
├── Lancer.vbs              # lancement sans console via pythonw
├── build.ps1               # génération de icon.ico + exe PyInstaller
├── icon.ico                # icône (générée par tools/make_icon.py)
├── tools/
│   └── make_icon.py        # générateur d'icône multi-tailles
├── docs/                   # captures d'écran
└── .github/workflows/
    └── build.yml           # CI : build de l'exe + release sur tag
```

## Limitations

- Le blocage est lié à la session : fermer la session, redémarrer ou forcer la
  veille à la main reste prioritaire.
- Une stratégie d'entreprise (GPO) ou la fermeture du capot peut imposer la
  veille malgré l'application.
- Les options ne sont pas persistées entre deux lancements.
- Windows uniquement (l'application utilise `kernel32`/`dwmapi`).

## Licence

[MIT](LICENSE)
