# Le Général, célèbre agent IA | LGH

Socle de prévisualisation privée, 11 décembre 2026. Aucune publication autorisée. Python 3.9+ (bibliothèque standard, base de fuseaux IANA du système), HTML, CSS et JS natifs. Aucune dépendance applicative. Aucun compte lecteur ni traceur. Les images de référence ont été optimisées et réencodées ; droits de diffusion publique à vérifier.

## Essais locaux

```sh
python -m unittest discover -s tests -v
python scripts/build.py
python -m http.server 8765 --bind 127.0.0.1 --directory site
```

Ouvrir http://127.0.0.1:8765. Le répertoire `editions/` reste vide tant que le contrôle public d'une chronique n'est pas validé. Les tests emploient uniquement des données fictives temporaires. Le marqueur release.json indique toujours preview: true et le site porte noindex. Ces précautions ne sont pas un contrôle d'accès : ne jamais publier cet état.

## Dépôt et publication

Créer d'abord un dépôt privé indépendant dans le compte dédié. Vérifier l'identité pseudonyme et l'adresse noreply avant le premier commit ; ne pas créer de fork. Le workflow inclus ne fait que tester un dépôt privé sur déclenchement manuel. Aucun workflow de déploiement, aucun identifiant Drive, aucun secret ni texte historique ne figure dans le socle. Le script extrait seulement des JSON publics déjà approuvés (date, title, movements). L'extraction réelle Drive, la validation éditoriale/juridique, le contrôle d'identité, les secrets dédiés, le déploiement et la clôture LGH05 restent à installer conformément à LGH07. Ne pas ouvrir publiquement sans validation expresse du fondateur, formalité LGH.10, contrôle des droits et vérification des mentions légales. Le compteur de likes est absent.
