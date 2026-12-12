# Notebook Analyse: Appartement Paris

Dossier data: `appartement-paris/`  
Ce dossier est pret pour accumuler plusieurs extractions CSV dans le temps.

## Perimetre volontairement limite

Pour garder un objectif informationnel et eviter un dump massif:

- j'ai volontairement limite l'extraction des **appartements a Paris** aux annonces **<= 225 000 EUR**,
- le script d'analyse conserve ce cadre (cap par defaut a 225k),
- le but est de prouver un point technique sans chercher a nuire a la plateforme.

## 0) Setup

```bash
python3 -m pip install -r requirements.txt
```

## 1) Execution

Depuis la racine du repo:

```bash
python3 appartement-paris/analyze_paris_apartments.py \
  --max-price 225000 \
  --output-dir appartement-paris/outputs
```

Le script charge automatiquement tous les CSV de `appartement-paris/*.csv`,
les concatene et deduplique par `id` (on garde la version la plus recente de l'annonce).

Les deux codes postaux `75016` et `75116` correspondent au même
arrondissement. Ils sont regroupés sous `75016`. À date égale, la dernière
ligne lue l’emporte. Une date absente ne remplace jamais une date connue.
Les dates locales suivent le format jour/mois/année, les horodatages ISO
sont comparés en UTC. Les identifiants restent du texte, y compris `NA`.
Le graphique par nombre de pièces conserve les fractions positives sans
les arrondir à l’entier inférieur.
Les graphiques historiques ont été générés avant cette correction.
La commande ci-dessus permet de les recalculer.

### Vérifier ses propres fichiers

Les nombres acceptent un point ou une virgule décimale et des milliers
séparés par espaces, par groupes de trois. Avec une virgule pour séparer
les colonnes du CSV, écrivez par exemple `"12 000,50"` entre guillemets.
Les valeurs comme `12 34` ou `1e3` sont écartées. Un décalage de colonnes
à cause d’une virgule non protégée peut interrompre l’analyse.
Seules les dates complètes au format français ou ISO sont prises en compte
pour départager les annonces. Une date relative ou incohérente est traitée
comme une date manquante.

Pour analyser exclusivement vos propres fichiers, ajoutez
`--input-dir dossier-local --input-glob "lot-*.csv"` à la commande.
Le seuil `--min-arr-listings` ne s’applique qu’au graphique de comparaison
des prix au mètre carré. Les annonces dont la surface, le prix ou le
prix au mètre carré est invalide sont écartées.

### Consulter les nouveaux graphiques hors ligne

Choisissez un dossier de sortie vide avec `--output-dir`. La commande y
écrit les huit pages HTML et une copie de `plotly.min.js`. Conservez ce
fichier à côté des pages, y compris lors d’un déplacement du dossier.
Les HTML restent interactifs sans connexion et sans export PNG.
Les pages historiques du dépôt ne sont pas régénérées automatiquement.

## 2) Snapshot actuel

Sur les fichiers presents actuellement:

- Lignes brutes concatenees: `1904`
- Annonces uniques apres deduplication: `1407`
- Arrondissements couverts: `20`
- Prix median: `170 000 EUR`
- Quartiles prix (Q1 / Q3): `130 000 EUR` / `205 000 EUR`
- Surface mediane: `17 m2`
- Prix median au m2: `10 083.33 EUR/m2`
- Correlation prix/surface: `0.758`

Lecture rapide:

- Marche majoritairement professionnel (`pro` ~78.4% des annonces).
- Forte dispersion de prix selon la surface et l'arrondissement.
- Le prix au m2 varie sensiblement entre arrondissements.
- Les arrondissements les plus representes sont `75018`, `75019` et `75011`.
- Le DPE le plus frequent reste `E`.

Lecture textuelle complementaire:

- Le **prix median a 170 000 EUR** est proche de la moyenne (`164 573 EUR`), ce qui indique une distribution assez compacte dans ce perimetre de prix.
- 50% des annonces se situent entre **130k EUR** et **205k EUR** dans ce snapshot.
- La **surface mediane a 17 m2** confirme une forte presence de petites surfaces dans l'extraction actuelle.
- La correlation **prix/surface de 0.758** confirme un lien positif important entre surface et prix.

## 3) Annonces par arrondissement

![Annonces par arrondissement](outputs/01_annonces_par_arrondissement.png)

[Version interactive](outputs/01_annonces_par_arrondissement.html)

## 4) Prix median au m2 par arrondissement

![Prix m2 par arrondissement](outputs/02_prix_m2_par_arrondissement.png)

[Version interactive](outputs/02_prix_m2_par_arrondissement.html)

## 5) Distribution des prix

![Distribution des prix](outputs/03_distribution_prix.png)

[Version interactive](outputs/03_distribution_prix.html)

## 6) Distribution des surfaces

![Distribution des surfaces](outputs/04_distribution_surface.png)

[Version interactive](outputs/04_distribution_surface.html)

## 7) Prix vs surface

![Prix vs surface](outputs/05_prix_vs_surface.png)

[Version interactive](outputs/05_prix_vs_surface.html)

## 8) Variance du prix au m2 par pieces

![Variance prix m2 par pieces](outputs/06_variance_prix_m2_par_pieces.png)

[Version interactive](outputs/06_variance_prix_m2_par_pieces.html)

## 9) Repartition DPE

![Repartition DPE](outputs/07_repartition_dpe.png)

[Version interactive](outputs/07_repartition_dpe.html)

## 10) Repartition type vendeur

![Repartition type vendeur](outputs/08_repartition_type_vendeur.png)

[Version interactive](outputs/08_repartition_type_vendeur.html)

## 11) Remarques data quality

- Le dossier peut contenir des snapshots repetes des memes annonces.
- La deduplication par `id` est appliquee pour une lecture de stock annonce propre.
- Les analyses evolueront automatiquement quand tu ajoutes de nouveaux CSV dans ce dossier.
