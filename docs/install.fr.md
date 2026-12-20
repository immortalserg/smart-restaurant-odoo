# Installation de SmartRestaurant pour Odoo 20

[Русский](install.ru.md) · [English README](../README.md)

## Prérequis

- **Odoo 20 Community.** Les modules ne s'installent pas sur Odoo 19 ou antérieur (ils utilisent le nouveau système de droits d'Odoo 20).
- La base PostgreSQL utilisée par votre Odoo.
- Modules : `smart_restaurant_base` (rôles), `smart_restaurant_kds` (postes de cuisine) `smart_restaurant_translate` (traduction automatique via LibreTranslate, optionnel) et `smart_restaurant_catalog` (ingrédients, recettes, import/export, photos ; installe le module Fabrication). Point de Vente et Restaurant sont installés automatiquement comme dépendances.

## Quelle branche choisir

| Branche | Usage |
|---|---|
| `20.0` | Version stable |
| `develop` | Développement en cours (PR brouillon n°1), pour tester les nouveautés |

## Option 1. Home Assistant, application « Odoo 20 Community (DEV) »

L'application du dépôt [ha-apps](https://github.com/immortalserg/ha-apps) charge les modules supplémentaires depuis le dossier `/share/odoo20_dev/addons` (lecture seule). Pour l'application de production « Odoo 20 Community », le dossier est `/share/odoo20/addons`.

1. Créez le dossier `odoo20_dev/addons` dans le partage `share` (via l'application Samba share ou Terminal & SSH).
2. Clonez le dépôt dans ce dossier. Si git est sur votre ordinateur, montez `share` en SMB (par exemple sur `/share`) puis :
   ```sh
   git clone -b develop https://github.com/immortalserg/smart-restaurant-odoo /share/odoo20_dev/addons
   ```
   Pour la version stable, remplacez `develop` par `20.0`. Les modules doivent se trouver directement dans `addons` : `addons/smart_restaurant_kds/__manifest__.py`.
3. Redémarrez l'application. Le journal doit afficher `Extra addons from /share/odoo20_dev/addons`.
4. Ouvrez Odoo (port 8072 pour DEV, 8071 pour la production) et suivez « Installation dans Odoo ».

## Option 2. Serveur Odoo 20 classique

1. Clonez le dépôt dans un dossier, par exemple `/opt/odoo/smart-restaurant-odoo` :
   ```sh
   git clone -b 20.0 https://github.com/immortalserg/smart-restaurant-odoo /opt/odoo/smart-restaurant-odoo
   ```
2. Ajoutez ce dossier à `addons_path` dans la configuration d'Odoo :
   ```ini
   addons_path = /usr/lib/python3/dist-packages/odoo/addons,/opt/odoo/smart-restaurant-odoo
   ```
3. Redémarrez Odoo et suivez « Installation dans Odoo ».

## Option 3. Docker pour le développement

À la racine du dépôt :
```sh
docker compose up -d
```
Odoo est accessible sur `http://localhost:8069`. Créez une base de données et suivez « Installation dans Odoo ».

## Installation dans Odoo

1. Paramètres → en bas de page **Activer le mode développeur**.
2. Applications → **Mettre à jour la liste des applications** → Mettre à jour.
3. Dans la recherche des Applications, retirez le filtre « Applications » et tapez `SmartRestaurant`.
4. Sur **SmartRestaurant KDS**, cliquez sur **Activer**.

L'import par Applications → Importer un module ne fonctionne pas : Odoo n'accepte ainsi que des modules sans code Python.

## Tableau de bord SmartRestaurant

L'application **SmartRestaurant** s'ouvre sur un tableau de bord. Il montre les compteurs de la cuisine (nouveaux, en préparation, prêts à servir, en attente depuis plus de 15 minutes) et des boutons regroupés par section : Point de vente, Cuisine, Écrans, Catalogue, Configuration. Les boutons suivent les droits de l'utilisateur :

- **Cuisinier** : les écrans cuisine (un par poste et « tous les postes ») et les tickets cuisine.
- **Caissier** : en plus, les caisses (le bouton ouvre la session comme « Ouvrir la caisse »), les commandes et l'écran menu pour les clients.
- **Responsable** : tout, y compris le catalogue, les postes, la file de traduction, les points de vente et les utilisateurs. Les paramètres et les langues sont réservés à l'administrateur.

Les écrans cuisine et l'écran menu s'ouvrent dans une nouvelle fenêtre. Le lien de cette fenêtre peut être ouvert sur une tablette. L'écran menu reprend toutes les langues installées et le jeton.

Les paramètres SmartRestaurant ont un interrupteur **« Astuces de prise en main Odoo »**. Il est désactivé par défaut : à l'installation, le module coupe les visites guidées d'Odoo pour tous les utilisateurs.

Le tableau se met à jour toutes les 30 secondes. Les autres modules ajoutent leurs boutons par la méthode `sr.dashboard._sr_dashboard_sections()`.

## Types de commande et travail sans écran cuisine

Dans les paramètres SmartRestaurant :

- **Écran cuisine (KDS)**, bloc « Cuisine ». Désactivé, les commandes ne vont pas en cuisine : pas de bouton « Envoyer », pas de tickets cuisine ni de statuts sur la caisse. Pour un caissier qui est aussi le cuisinier.
- **Types de commande : sur place / à emporter**, bloc « Point de vente ». Pour une nouvelle commande, la caisse demande « Sur place » ou « À emporter ». Une commande à table est toujours « Sur place ». Le type est enregistré dans la commande. Appliqué à tous les points de vente de la société.

## Traduction automatique (LibreTranslate)

1. Installez le module **SmartRestaurant Auto Translate** (Applications).
2. Paramètres → Langues : activez les langues souhaitées (par exemple le russe et le français).
3. **SmartRestaurant** (menu des applications) → Configuration → **Settings** → bloc **Automatic translation (LibreTranslate)** : activez-le, indiquez l'adresse du serveur, par exemple `http://192.168.20.99:5000` (pas `localhost` : Odoo tourne dans son propre conteneur), et la clé API si le serveur en demande une. Enregistrez puis cliquez sur **Test connection**.
4. Pour les enregistrements existants, cliquez sur **Translate existing names** : les langues qui affichent encore le même texte que votre langue sont mises en file d'attente.

Fonctionnement : à la création ou à la modification du nom d'un produit, d'une catégorie PdV ou d'un poste dans n'importe quelle langue, les autres langues actives sont traduites en arrière-plan en quelques secondes. Une traduction corrigée à la main (fenêtre Traduire ou formulaire dans cette langue) n'est plus jamais écrasée. Si vous videz une langue dans la fenêtre Traduire, elle redevient automatique. File d'attente et erreurs : SmartRestaurant → Configuration → **Translation Queue**.

## Catalogue : ingrédients, recettes, import et photos

Installez **SmartRestaurant Catalog**. Dans SmartRestaurant → **Catalog** :

- **Ingredients** — ingrédients (produits stockés, non vendus au PdV). Chaque fiche produit a la case **Ingredient**.
- **Recipes** — recettes (nomenclatures de type « Kit ») : la vente d'un plat consomme ses ingrédients. Une ligne peut être **Removable** (le client peut la retirer). Les suppléments payants sont dans l'onglet **Paid extras** du plat.
- **Export** — Excel (feuilles Ingredients, Dishes, Recipes) ou JSON ; c'est aussi le modèle d'import.
- **Import** — Excel/JSON avec aperçu « New / Changed / Unchanged / Error », cases « Apply », puis **Apply**. Les produits existants sont reconnus par la Référence, sinon par le nom. Unités : kg, g, L, ml, Units. Les en-têtes peuvent être en français (Nom, Catégorie, Prix, Plat, Ingrédient, Quantité, Type). Type de ligne : required / removable / extra (obligatoire / retirable / supplément). Un plat sans lignes de recette dans le fichier garde sa recette.
- **Upload Photos** — choisissez beaucoup de photos ou un ZIP, nommées comme les produits (`Burger.jpg`, `cheese_burger.png` ou la Référence), dans n'importe quelle langue active ; majuscules, espaces, « _ » et « - » sans importance. **Match** montre ce qui correspond, ce qui est proche (à confirmer) et ce qui manque (à choisir à la main). **Save photos** enregistre.
- **Photos par dossier (Samba) :** le plus pratique pour un grand menu. Copiez les photos dans `\\homeassistant\share\smartrestaurant\photos\` (dans HA `/share/smartrestaurant/photos`, chemin modifiable dans Paramètres SmartRestaurant → Photos) : plats dans `dishes`, ingrédients dans `ingredients`, images des catégories PdV dans `categories` (`rolls-to-go.jpg`, `BBQ Platter.png`). Les noms de fichiers suivent les mêmes règles que ci-dessus. Puis SmartRestaurant → Catalog → **Photo Folder** → **Sync now**, ou activez **Sync automatically** dans les paramètres (toutes les N minutes, les fichiers nouveaux ou modifiés sont pris). La liste montre ce qui est enregistré, ce qui est proche (bouton **Confirm**) et ce qui manque : choisissez le plat à la main puis **Confirm**, le choix est mémorisé. Odoo garde sa propre copie de chaque image : les fichiers du dossier peuvent être modifiés ou supprimés. L'application SmartRestaurant de HA crée ce dossier et lance la synchronisation au démarrage. L'assistant **Upload Photos** peut aussi lire le dossier (source « Photo folder on the server »).

## Modificateurs à la caisse (module SmartRestaurant POS)

Installez **SmartRestaurant POS** (Apps ou option `modules` de l'application SmartRestaurant dans HA). Le module construit les modificateurs des plats à partir des recettes :
- les ingrédients de la recette cochés **Removable** deviennent des cases « Without … » (« Sans … ») ;
- les suppléments payants du plat (onglet Paid extras) deviennent des cases « + … » avec leur prix.

À la caisse, choisir un tel plat ouvre une fenêtre avec ces cases, le prix est recalculé, le choix apparaît sur la ligne de commande, le ticket, en cuisine et sur la borne de commande. Les modificateurs se mettent à jour seuls quand la recette, les suppléments ou le nom d'un ingrédient changent ; les noms sont traduits avec les ingrédients. Bouton **Rebuild modifiers** : Paramètres → SmartRestaurant → Point of Sale. Les autres attributs des plats (taille, piquant) ne sont pas modifiés. Rouvrez la caisse pour voir les changements.

**Mode SmartRestaurant de la caisse :** Point de Vente → Configuration → Paramètres → bloc PoS Interface → **SmartRestaurant mode**, puis choisissez les langues des drapeaux (vide : toutes les langues actives). La caisse prend l'aspect de l'ancien SmartRestaurant : plats à gauche en cartes blanches avec photo et prix, panier à droite avec − / + sur chaque ligne, pavé numérique caché derrière le lien « Numpad ». La liste des langues (avec drapeaux) de la barre du haut change la langue du caissier et rechargent la caisse (2–3 secondes, le panier est conservé) : toute l'interface, les noms des plats, catégories, modificateurs et les tickets passent dans cette langue. Après le paiement, l'écran « Amount Paid » affiche aussi le montant reçu et la monnaie à rendre. Rouvrez la caisse avant de tester.

## Cuisine (KDS)

Module **SmartRestaurant KDS** (installez-le s'il manque). Une station « Kitchen » pour tous les plats est créée ; vos stations (grill, bar…) avec leurs catégories PdV : Point de Vente → Configuration → Kitchen Stations.
- Sur une caisse restaurant (Is a Bar/Restaurant), le bouton **Send** envoie les nouveaux plats en cuisine (un complément de commande = une nouvelle carte). Une commande payée sans Send (à emporter) part en cuisine au paiement.
- Écran cuisine : SmartRestaurant → Kitchen → **Kitchen Screen** (ou `/smartrestaurant/kds` ; sur une tablette, connectez-vous en cuisinier). Colonnes « Nouvelles → En préparation → Prêt » : boutons « Commencer », « Prêt », « Remis », ↶ pour revenir. Temps depuis l'envoi, orange après 10 min, rouge après 20 ; son à chaque nouvelle commande. Choix de la station en haut.
- Historique : SmartRestaurant → Kitchen → **Kitchen Tickets** (qui et quand a commencé, préparé, remis).
- La caisse et la cuisine se mettent à jour instantanément. À la caisse : notification « Commande … prête — table … » avec un son ; au-dessus du panier, l'état de chaque envoi (« En cuisine », « En préparation », « Prêt ») et le bouton **Handed over** (« Remis ») ; sur le plan de salle, une étiquette d'état sur la table.

## Écran menu pour les clients

Installez **SmartRestaurant Menu Board**. Dans SmartRestaurant → Configuration → Settings → bloc **Menu screens** se trouvent le lien de l'écran et le jeton d'accès.

- **Fully Kiosk / navigateur sur la TV :** utilisez le lien comme page de démarrage.
- **Home Assistant :** carte **Webpage** (iframe) avec ce lien. Si HA est en https et Odoo en http, le navigateur bloque le cadre ; ouvrez alors l'écran directement dans Fully Kiosk.
- Paramètres : `langs=fr_FR,de_DE,en_US` (langues à tour de rôle), `rotate=20` (secondes par langue), `categories=1,2` (ces catégories PdV et leurs sous-catégories), `columns=3`, `theme=light`, `photos=0`, `descriptions=0`, `title=Nom`.
- Le menu se met à jour seul (toutes les minutes), un long menu défile lentement. Prix TTC.
- **API pour vos cartes HA :** `/smartrestaurant/api/menu?token=…&lang=fr_FR` (JSON) et `/smartrestaurant/api/image/<id>/512?token=…` (photo 128/256/512/1024/1920), images des catégories `/smartrestaurant/api/category-image/<id>?token=…`.
- Si une catégorie PdV a une image, l'écran menu l'affiche en bannière au-dessus de la section.
- Le jeton ne donne accès qu'au menu. **New token** en crée un nouveau (les anciens liens cessent de fonctionner). **Menu without token** : uniquement sur un réseau local de confiance.

## Vérification

- Le menu des applications contient **SmartRestaurant** (visible par les managers) : Kitchen → **Kitchen Stations**, Catalog (produits, catégories PdV), Configuration (paramètres, points de vente, utilisateurs et rôles, langues, file de traduction).
- SmartRestaurant → Kitchen → **Kitchen Stations** : créez un poste et choisissez ses catégories PdV.
- Paramètres → Utilisateurs → un utilisateur → section **SmartRestaurant** : rôles Cook, Cashier, Manager.

## Mise à jour

```sh
git -C /share/odoo20_dev/addons pull      # ou le chemin de votre copie
```
Puis redémarrez Odoo (l'application) et, dans Applications, sur le module : **⋮ → Mettre à niveau**. Sans mise à niveau, les nouveaux champs, écrans et droits ne sont pas appliqués.

## Problèmes fréquents

| Symptôme | À vérifier |
|---|---|
| Le module n'apparaît pas | Liste des applications mise à jour et filtre « Applications » retiré ; bon chemin (modules directement dans un dossier de `addons_path`) |
| Journal : `Optional addons folder … not found` | Dossier créé dans le mauvais partage ou avec un autre nom |
| Erreur sur `ir.access` ou la version à l'installation | Ce n'est pas Odoo 20 |
| Changements invisibles après `git pull` | Redémarrage et mise à niveau du module nécessaires |
