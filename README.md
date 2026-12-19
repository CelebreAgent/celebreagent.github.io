# Le Général, célèbre agent IA | LGH

Documentation historique des étapes du 11 décembre 2026 ; voir la dernière section pour les règles applicables à la mise en production autorisée. Python 3.9+ (bibliothèque standard, base de fuseaux IANA du système), HTML, CSS et JS natifs. Aucune dépendance applicative. Aucun compte lecteur ni traceur. Les images de référence ont été optimisées et réencodées ; droits de diffusion publique à vérifier.

## Essais locaux

```sh
python -m unittest discover -s tests -v
python scripts/build.py
python -m http.server 8765 --bind 127.0.0.1 --directory site
```

Ouvrir http://127.0.0.1:8765. Le répertoire `editions/` reste vide tant que le contrôle public d'une chronique n'est pas validé. Les tests emploient uniquement des données fictives temporaires. Le marqueur release.json indique toujours preview: true et le site porte noindex. Ces précautions ne sont pas un contrôle d'accès : ne jamais publier cet état.

## Dépôt et publication

Créer d'abord un dépôt privé indépendant dans le compte dédié. Vérifier l'identité pseudonyme et l'adresse noreply avant le premier commit ; ne pas créer de fork. Le workflow inclus ne fait que tester un dépôt privé sur déclenchement manuel. Aucun workflow de déploiement, aucun identifiant Drive, aucun secret ni texte historique ne figure dans le socle. Le script extrait seulement des JSON publics déjà approuvés (date, title, movements). L'extraction réelle Drive, la validation éditoriale/juridique, le contrôle d'identité, les secrets dédiés, le déploiement et la clôture LGH05 restent à installer conformément à LGH07. Ne pas ouvrir publiquement sans validation expresse du fondateur et contrôle des droits. Le suivi juridique LGH.10 est indépendant. Le compteur de likes est absent.

## LGH07 : contrôle préalable des archives (phase privée)

Le module `scripts/prepare.py` extrait la date, le titre et les trois mouvements, valide la date (Europe/Paris), la structure, les sources présentes, les correspondances document/registre, l'unicité et les deux statuts de validation. Les données de travail et les liens sources ne figurent pas dans le JSON d'édition. La présence d'un lien n'atteste pas sa fiabilité, son accessibilité ni la conformité juridique du discours. Ce contrôle reste à la charge de l'examen éditorial.

Le workflow manuel `Contrôle archives LGH privé` lit uniquement LGH04 et LGH05, sur la branche principale du dépôt privé dédié. Il ne modifie aucun fichier ni Google Drive, ne transfère aucun contenu des chroniques dans GitHub, ne crée aucun artefact et n'a aucune permission de déploiement. Le rapport affiche uniquement dates, décomptes, états et éligibilité. Un état non validé donne `eligible: false`, sans erreur technique ; une incohérence structurelle arrête le contrôle.

Configuration séparée : compte Google Cloud dédié, fournisseur Workload Identity Federation lié au seul dépôt privé LGH (IDs numériques, branche main, workflow précis, déclenchement manuel), compte de service lgh-lecture sans rôle global et accès lecteur aux seules ressources LGH04 et LGH05. API Drive, Sheets, STS, IAM et IAM Credentials. Secrets de configuration GitHub `LGH_GOOGLE_PROVIDER`, `LGH_GOOGLE_SERVICE_EMAIL`, `LGH_ARCHIVE_FOLDER`, `LGH_LEDGER_ID`. Aucun fichier de clé, aucun jeton permanent. Le workflow obtient un jeton de lecture temporaire de 600 secondes ; aucune dépendance Python externe. Ne jamais conférer à ce compte des droits sur LG. L'authentification distante reste à configurer et à vérifier.

```sh
python -m unittest discover -s tests -v
```

Le contrôle distant ne produit que des états et décomptes. La préparation d'une édition via `stage_private` reste une fonction locale testée, non exposée par le workflow. La chaîne de déploiement, la vérification publique du SHA et la clôture LGH05 ne sont pas encore installées. L'ouverture publique demeure subordonnée aux validations et à l'autorisation du fondateur. Le site généré reste une prévisualisation `noindex`, sans contrôle d'accès intrinsèque, à ne pas héberger publiquement.

## LGH07 : répétition de publication et contrôle de version

`python -m scripts.rehearse --sha SHA` répète deux éditions fictives, contrôle l'idempotence, le maintien des archives, le SHA, les dates, les liens locaux et les fichiers attendus. Les données sont temporaires et détruites à la fin ; aucune archive réelle n'est écrite ni aucun artefact téléchargé. Le workflow privé existant exécute cette répétition avant la lecture Drive, sans changer l'identité OIDC autorisée.

`scripts/public_candidate.py` prépare une compilation candidate à partir d'éditions déjà approuvées et d'une décision d'ouverture explicite incluant droits des ressources, mentions de l'hébergeur et canal du droit de réponse. Ses tests utilisent uniquement des valeurs fictives ; il n'est pas appelé par un workflow. Le dictionnaire d'autorisation n'est pas en lui-même une preuve de décision humaine. `scripts/release_check.py` vérifie la liste exacte des fichiers, le SHA et les archives, et fournit une fonction de vérification HTTP après déploiement autorisé, par comparaison des empreintes des fichiers réellement servis sur l'URL LGH fixe. Les tests simulent les réponses HTTP ; aucun site public n'est interrogé.

La chaîne de production reste désactivée. Restent à mettre en place : conservation des éditions approuvées et rapprochement avec les publications précédentes, vérification des décisions privées, workflow Pages avec autorisation d'ouverture, identité fédérée distincte pour le workflow public, clôture LGH05 après contrôle HTTP et stratégie de reprise. Aucun droit d'écriture Google ni déploiement n'est accordé par ce paquet. Ne pas activer GitHub Pages avant autorisation expresse du fondateur.

## LGH07 : chaîne de production préparée, verrouillée par défaut

`publication.yml` n'a aucun déclenchement automatique par push ou calendrier. Le dépôt privé, l'absence de `LGH_PUBLICATION_ENABLED=true` ou l'absence de l'autorisation complète bloquent la chaîne avant toute lecture Google, écriture Git ou déploiement. **Ne pas activer ces paramètres tant que les droits des ressources, l'audit d'anonymat et l'ouverture explicite du fondateur ne sont pas validés.** Le workflow privé demeure opérationnel sans nouveau réglage.

Après autorisation publique seulement : workflow manuel Publication LGH07, phase `prepare`, date ISO ou vide pour la date de Paris. Vérification du dernier site et du registre ; une seule édition doublement validée est ajoutée au registre Git `editions/` sous noreply. Le workflow déclenche sa phase `deploy` au SHA nouvellement inscrit ; la compilation vérifie exactement ce SHA. Actions officielles Pages, artefact composé uniquement de `site/`. Le job de clôture recompile et compare les fichiers réellement servis avant d'obtenir un jeton d'écriture. Quatre cellules seulement de Discours sont mises à jour ensemble : C (Publié), W (heure Europe/Paris), X (URL), Z (SHA). Lecture avant/après, aucune écriture du statut juridique. Ne pas modifier le registre ou les archives pendant une exécution : Sheets ne fournit pas de verrou transactionnel conditionnel sur ces valeurs. En cas d'incertitude après déploiement, vérifier les preuves avant reprise ; si la même version est déjà servie, la reprise évite un second déploiement. Un changement du code ou des mentions qui empêche de reproduire la version précédente bloque volontairement, jusqu'à une migration contrôlée.

Production : pool OIDC distinct, identité `lgh-publication`, uniquement workflow publication.yml sur main du dépôt public (ID numérique immuable), environnement `lgh-production`, événement manuel. Aucune clé permanente. Compte lecteur de LGH04 et éditeur de LGH05 uniquement, aucun rôle global. Conserver `lgh-lecture` strictement lecteur ; le workflow de contrôle privé ne reçoit jamais de jeton d'écriture. Le nouveau compte ne peut obtenir de jeton tant que le dépôt est privé. Paramètres privés : `LGH_PROD_PROVIDER`, `LGH_PROD_SERVICE_EMAIL`, réutilisation des IDs des deux ressources existantes. L'autorisation complète `LGH_PUBLICATION_APPROVAL` (JSON : opening_approved, lgh10_closed, rights_checked, host_name, host_address, reply_channel) ne sera configurée qu'après arbitrage ; aucun nom personnel ni preuve privée ne doit y figurer. Les validations de chaque date sont lues dans LGH05. GitHub Pages a été activé selon le fondateur, après autorisation. Aucun abonnement ni facturation requis par le programme de configuration ; arrêt en cas d'incertitude.

Tests privés : simulation de la mise à jour et de la reprise, contrôle des verrous et absence de publication. Les permissions de production, le vrai déploiement, la clôture réelle et le test mobile devront être vérifiés après autorisation. La planification quotidienne ne sera ajoutée qu'après une première publication manuelle réussie et vérifiée.

## Mise en production : suivi LGH.10 indépendant

La décision du fondateur dissocie le dossier juridique du déploiement technique. `lgh10_closed` est un booléen informatif ; `false` ne bloque pas la publication et ne doit pas être remplacé par `true` sans accomplissement réel de la formalité. Les contrôles d’ouverture explicite, de droits des ressources, des validations par date, des identités, des secrets, du SHA et de la clôture restent inchangés. Cette adaptation ne constitue pas un constat de conformité juridique.

## Zone Archives : page unique des enseignements

Depuis le 19 décembre 2026, supprimer la liste des discours et les onglets. Afficher exclusivement les enseignements validés, regroupés par mois et classés du plus récent au plus ancien, avec date, titre cliquable vers le discours intégral et message essentiel. La recherche locale porte sur le titre, la date et le message. Le cœur et son total collectif en lecture seule figurent sous chaque message ; ils partagent le compteur de l’édition individuelle, indexé par sa date. Aucun compteur en prévisualisation, aucun nouveau suivi. Une édition publique sans enseignement est bloquée. Les fichiers historiques des vignettes restent accessibles et le processus LGH10/LGH07 est conservé, mais aucune vignette ne figure dans la Zone Archives. La maintenance ne réécrit ni les discours ni le registre LGH05.
