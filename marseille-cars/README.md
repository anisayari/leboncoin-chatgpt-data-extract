# Notebook Analyse: Marseille Cars

Dataset: `marseille-cars/marseille-cars.csv`

Ce README est structure comme un mini notebook d'analyse.

## Perimetre volontairement limite

Pour rester dans une logique strictement informationnelle:

- je n'ai conserve qu'environ **la moitie des annonces voitures, uniquement sur Marseille**,
- je n'ai pas cherche a produire un dump complet,
- l'objectif est de documenter un point technique, pas d'impacter l'activite de la plateforme.

## 0) Setup

```bash
python3 -m pip install -r requirements.txt
```

## 1) Chargement des donnees

Les lignes sans identifiant, marque, modèle, année, kilométrage ou prix
exploitables sont écartées. Le script garde une annonce par identifiant,
en privilégiant la date de publication la plus récente. À date égale
ou en l’absence de date, la dernière ligne valide l’emporte.
Les dates locales suivent le format jour/mois/année. Les dates ISO avec
fuseau horaire sont comparées en UTC. Les codes comme `001` et `NA`
restent du texte.

Le classement des modèles et les distributions de prix regroupent chaque
couple marque-modèle séparément. Deux marques utilisant le même nom de
modèle ne partagent donc plus leurs prix. En cas d’égalité, le tri se fait
par marque puis par modèle.

Les chiffres ci-dessous tiennent compte de la déduplication.
Le nombre historique de modèles correspond aux libellés sans la marque. Les graphiques
historiques du dépôt ont été générés avant celle-ci. La commande de la
section 11 permet de les recalculer.

### Vérifier ses propres fichiers

Les nombres acceptent un point ou une virgule décimale et des milliers
séparés par espaces, par groupes de trois. Avec une virgule pour séparer
les colonnes du CSV, écrivez par exemple `"12 000,50"` entre guillemets.
Les valeurs comme `12 34` ou `1e3` sont écartées. Un décalage de colonnes
à cause d’une virgule non protégée peut interrompre l’analyse.
Seules les dates complètes au format français ou ISO sont prises en compte
pour départager les annonces. Une date relative ou incohérente est traitée
comme une date manquante.

Les années doivent être des entiers positifs. Le seuil
`--min-brand-listings` ne s’applique qu’au classement des prix moyens
par marque. Si aucune marque n’atteint ce seuil, le graphique le signale.

### Consulter les nouveaux graphiques hors ligne

Choisissez un dossier de sortie vide avec `--output-dir`. La commande y
écrit les huit pages HTML et une copie de `plotly.min.js`. Conservez ce
fichier à côté des pages, y compris lors d’un déplacement du dossier.
Les HTML restent interactifs sans connexion et sans export PNG.
Les pages historiques du dépôt ne sont pas régénérées automatiquement.

## 2) Apercu du dataset

- Lignes brutes `2 300`, annonces uniques `2 095`
- Marques: `40`
- Modeles: `616`
- Prix moyen: `22 068 EUR`
- Prix median: `18 390 EUR`
- Quartiles prix (Q1 / Q3): `13 490 EUR` / `24 390 EUR`
- Km moyen: `69 439`
- Km median: `56 000`
- Annee mediane: `2021`
- Correlation prix/km: `-0.337`

Lecture rapide:
- Marche fortement concentre sur des marques generalistes.
- Presence d'un segment premium visible dans le haut de distribution.
- Relation negative nette entre prix et kilometrage.

Lecture textuelle complementaire:
- Le **prix median a 18 390 EUR** est plus robuste que la moyenne (`22 068 EUR`) car la moyenne est tiree vers le haut par les annonces premium/luxe.
- 50% des annonces se situent entre **13.5k EUR** et **24.4k EUR**, ce qui donne une zone de marche "coeur" assez lisible.
- Le kilometrage median a **56 000 km** et l'annee mediane **2021** indiquent un stock majoritairement recent.
- En volume, Peugeot, Renault, Citroen et Volkswagen dominent, ce qui structure fortement la dynamique de prix locale.

## 3) Marques les plus representees

![Marques les plus representees](outputs/01_marques_plus_representees.png)

[Version interactive](outputs/01_marques_plus_representees.html)

Notes:
- Peugeot, Renault, Citroen et Volkswagen dominent en volume.
- Le marche local est tire par des vehicules de grande diffusion.

## 4) Modeles les plus representees

![Modeles les plus representes](outputs/02_modeles_plus_representes.png)

[Version interactive](outputs/02_modeles_plus_representes.html)

Notes:
- Top modele: 208, puis Clio et C3.
- Forte presence de citadines et SUV compacts.

## 5) Modeles par marque (treemap)

![Modeles par marque](outputs/03_modeles_par_marque_treemap.png)

[Version interactive](outputs/03_modeles_par_marque_treemap.html)

Notes:
- La profondeur de gamme varie selon les marques.
- Certaines marques sont concentrees sur peu de modeles forts.

## 6) Marques les plus cheres (prix moyen)

![Marques les plus cheres](outputs/04_marques_plus_cheres.png)

[Version interactive](outputs/04_marques_plus_cheres.html)

Notes:
- Porsche, Land Rover, Volvo, Cupra et Mercedes ressortent en tete.
- Le classement est calcule avec un seuil minimal d'annonces pour limiter le bruit.

## 7) Variance des prix par modele

![Variance des prix par modele](outputs/05_variance_prix_par_modele.png)

[Version interactive](outputs/05_variance_prix_par_modele.html)

Notes:
- Variance elevee sur les modeles tres representes.
- Meme modele != meme niveau de prix (annee, finition, etat, km).

## 8) Distribution du kilometrage

![Distribution du kilometrage](outputs/06_distribution_km.png)

[Version interactive](outputs/06_distribution_km.html)

Notes:
- Concentration importante entre ~20k et ~100k km.
- Longue trainee sur les hauts kilometrages.

## 9) Prix vs kilometrage

![Prix vs kilometrage](outputs/07_prix_vs_km.png)

[Version interactive](outputs/07_prix_vs_km.html)

Notes:
- Tendance globale decroissante: plus le km augmente, plus le prix baisse.
- Dispersion restante due a la marque, au modele et a l'annee.

## 10) Distribution des prix

![Distribution des prix](outputs/08_distribution_prix.png)

[Version interactive](outputs/08_distribution_prix.html)

Notes:
- Masse principale de l'offre dans les segments de prix intermediaires.
- Queue haute visible sur les vehicules premium/luxe.

## 11) Reproduire l'analyse

```bash
python3 marseille-cars/analyze_marseille_cars.py \
  --input marseille-cars/marseille-cars.csv \
  --output-dir marseille-cars/outputs
```

## 12) Limites data

- Casse de marque parfois incoherente (`Bmw` vs `BMW`).
- Quelques outliers de prix peuvent tirer la moyenne.
- Snapshot temporel: les conclusions evoluent avec les nouvelles extractions.
