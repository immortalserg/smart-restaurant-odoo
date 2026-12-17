# Installation de SmartRestaurant pour Odoo 20

[Русский](install.ru.md) · [English README](../README.md)

## Prérequis

- **Odoo 20 Community.** Les modules ne s'installent pas sur Odoo 19 ou antérieur (ils utilisent le nouveau système de droits d'Odoo 20).
- La base PostgreSQL utilisée par votre Odoo.
- Modules : `smart_restaurant_base` (rôles), `smart_restaurant_kds` (postes de cuisine) et `smart_restaurant_translate` (traduction automatique via LibreTranslate, optionnel). Point de Vente et Restaurant sont installés automatiquement comme dépendances.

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

## Traduction automatique (LibreTranslate)

1. Installez le module **SmartRestaurant Auto Translate** (Applications).
2. Paramètres → Langues : activez les langues souhaitées (par exemple le russe et le français).
3. **SmartRestaurant** (menu des applications) → Configuration → **Settings** → bloc **Automatic translation (LibreTranslate)** : activez-le, indiquez l'adresse du serveur, par exemple `http://192.168.20.99:5000` (pas `localhost` : Odoo tourne dans son propre conteneur), et la clé API si le serveur en demande une. Enregistrez puis cliquez sur **Test connection**.
4. Pour les enregistrements existants, cliquez sur **Translate existing names** : les langues qui affichent encore le même texte que votre langue sont mises en file d'attente.

Fonctionnement : à la création ou à la modification du nom d'un produit, d'une catégorie PdV ou d'un poste dans n'importe quelle langue, les autres langues actives sont traduites en arrière-plan en quelques secondes. Une traduction corrigée à la main (fenêtre Traduire ou formulaire dans cette langue) n'est plus jamais écrasée. Si vous videz une langue dans la fenêtre Traduire, elle redevient automatique. File d'attente et erreurs : SmartRestaurant → Configuration → **Translation Queue**.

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
