# Fetch Jobs

## Description
`fetch-jobs` est un agrégateur d'offres d'emploi conçu pour automatiser la recherche d'annonces sur différents sites (Leboncoin, Pôle emploi, OptionCarriere, Indeed, Adecco, Talent, Meteojob, etc.).  

Il utilise une combinaison hybride de **requests**, **cloudscraper** et **Selenium** pour contourner les protections anti-bot, avec persistance des stratégies par domaine (`strategies.json`).  
Les résultats sont centralisés dans plusieurs formats (TXT, JSON, CSV, all-in-one CSV) afin d’être exploitables localement ou directement sur GitHub.

## Fonctionnalités principales
- Recherche multi-sites, multi-villes autour d’un centre (par défaut Carnoules, Var).  
- Gestion adaptative des anti-bots :
  - `requests` avec rotation d’user-agent
  - `cloudscraper` pour bypass Cloudflare
  - `selenium` (avec gestion automatique du WebDriver) pour pages dynamiques
- Parsers spécialisés par site (Leboncoin, Pôle emploi, OptionCarriere, Indeed).  
- Stratégies de récupération persistantes par domaine (`strategies.json`).  
- Validation automatique des liens pour éviter les offres mortes.  
- Résultats exportés dans plusieurs formats :
  - `jobs_combined.txt`
  - `jobs_combined.json`
  - `jobs_combined.csv`
  - `jobs_all_combined.csv` (fusion avec stratégies).

## Installation

### 1. Cloner le projet
```bash
git clone https://github.com/<ton-user>/fetch-jobs.git
cd fetch-jobs


### 2. Créer un environnement virtuel

python3 -m venv venv
source venv/bin/activate


### 3. Installer les dépendances
pip install -r requirements.txt


### 4. Chrome/Chromium requis pour Selenium

Installe Google Chrome ou Chromium selon ton système.
webdriver-manager se charge automatiquement de télécharger le bon chromedriver.
*

## Utilisation

# Lancer la recherche avec :

python3 fetch-jobs.py

# Résultats générés

Après exécution, tu obtiendras :

jobs_combined.txt → liste lisible des offres

jobs_combined.json → données structurées

jobs_combined.csv → tableau exploitable (Excel, LibreOffice, etc.)

jobs_all_combined.csv → version enrichie incluant les stratégies appliquées


## Personnalisation

Modifier la liste des villes dans SEARCH_CITIES (par défaut Carnoules et alentours).

Ajuster le rayon ou l’URL manuelle pour Leboncoin.

Ajouter/retirer des sites dans build_search_urls().

Ajuster le filtre KEYWORDS_RE pour cibler d’autres types de contrat que le temps partiel.


## Limitations

Certains sites mettent à jour régulièrement leurs systèmes anti-bots, ce qui peut rendre la récupération instable.

Leboncoin bloque parfois après plusieurs requêtes rapides : le script gère ça en essayant Selenium ou en changeant d’UA, mais le blocage peut persister.

La recherche est centrée sur Carnoules par défaut, il faut adapter pour d’autres zones.

## Licence

Projet personnel. À usage libre pour l’automatisation de recherche d’emploi.

ENJOY !