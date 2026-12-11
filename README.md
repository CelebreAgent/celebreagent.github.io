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

## LGH07 : contrôle préalable des archives (phase privée)

Le module `scripts/prepare.py` extrait la date, le titre et les trois mouvements, valide la date (Europe/Paris), la structure, les sources présentes, les correspondances document/registre, l'unicité et les deux statuts de validation. Les données de travail et les liens sources ne figurent pas dans le JSON d'édition. La présence d'un lien n'atteste pas sa fiabilité, son accessibilité ni la conformité juridique du discours. Ce contrôle reste à la charge de l'examen éditorial.

Le workflow manuel `Contrôle archives LGH privé` lit uniquement LGH04 et LGH05, sur la branche principale du dépôt privé dédié. Il ne modifie aucun fichier ni Google Drive, ne transfère aucun contenu des chroniques dans GitHub, ne crée aucun artefact et n'a aucune permission de déploiement. Le rapport affiche uniquement dates, décomptes, états et éligibilité. Un état non validé donne `eligible: false`, sans erreur technique ; une incohérence structurelle arrête le contrôle.

Configuration à effectuer séparément, depuis le compte dédié : compte de service Google limité aux deux ressources LGH04 et LGH05 en lecture, API Drive et Sheets activées, secrets GitHub `LGH_GOOGLE_SERVICE_ACCOUNT`, `LGH_GOOGLE_SERVICE_EMAIL`, `LGH_ARCHIVE_FOLDER`, `LGH_LEDGER_ID`. Jamais de clé ou identifiant Drive dans Git. Ce mode utilise le flux OAuth serveur à serveur avec OpenSSL pour la signature, sans bibliothèque Python supplémentaire. Étudier une authentification de courte durée sans clé persistante avant le déploiement public. Ne jamais conférer à ce compte des droits sur LG. Les secrets ne sont pas encore configurés ni testés.

```sh
python -m unittest discover -s tests -v
python -m scripts.drive_check
# Facultatif et uniquement en local, avec autorisation éditoriale et juridique :
python -m scripts.drive_check --date YYYY-MM-DD --stage-local
```

La préparation locale bloque si une édition déjà publiée nécessite une vérification préalable, si une même date contient un autre texte, ou si la validation manque. Un fichier identique n'est pas réécrit. Ce mode ne déclenche jamais de push ni de déploiement. La chaîne de déploiement, la vérification publique du SHA et la clôture LGH05 ne sont pas encore installées. L'ouverture publique demeure subordonnée à LGH.10, aux validations et à l'autorisation du fondateur. Le site généré reste une prévisualisation `noindex`, sans contrôle d'accès intrinsèque, à ne pas héberger publiquement.
