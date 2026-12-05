# Application de gestion générale

Application pour l'organisation quotidienne.

Projet Django `app_gestion`, contenant des applications :

- `note_taking` pour la prise de notes,
- `todolist` pour la gestion des tâches.

## Installation et lancement

Prérequis : Python 3.14 ou supérieur.

```powershell
python -m venv .venv
.venv\Scripts\Activate.ps1
pip install -r requirements-dev.txt
python manage.py migrate
python manage.py tailwind runserver
```

L'application est ensuite accessible sur <http://127.0.0.1:8000/>.

`tailwind runserver` lance le serveur Django et reconstruit la feuille de style Tailwind à chaque modification d'un gabarit ou d'un script. Les erreurs et chaque modification d'une note (sans son texte) sont aussi écrites dans `logs/app.log`, ou dans le dossier de la variable d'environnement `APP_GESTION_LOG_DIR` (#468). Au premier lancement, il télécharge le CLI de Tailwind (environ 110 Mo, sans Node) dans `.django_tailwind_cli/` : c'est une étape d'installation, l'application elle-même ne fait aucune requête vers l'extérieur. La feuille compilée (`static/css/tailwind.css`) n'est pas versionnée ; pour la construire une seule fois, sans serveur : `python manage.py tailwind build`.

### Dépendances

Les dépendances sont maintenues à la main, avec des versions épinglées :

- `requirements.txt` : dépendances d'exécution,
  - `Django`,
  - `Markdown` pour le rendu HTML des notes,
  - `nh3` pour filtrer le HTML écrit dans les notes (liste blanche, #241),
  - `django-htmx` pour les mises à jour partielles de pages (recherche de notes),
  - `django-tailwind-cli` pour compiler la feuille Tailwind (CLI autonome de Tailwind, sans Node),
  - `Pillow` pour le stockage des images de notes (`ImageField`) ;
- `requirements-dev.txt` : dépendances d'exécution et outillage de développement (`mypy`, `django-stubs`, `ruff`, `djlint` pour les gabarits, `coverage` pour la couverture des tests).

Pour ajouter ou mettre à jour une dépendance, l'installer dans le venv puis reporter la version installée (`pip list`) dans le fichier concerné. Dependabot propose chaque semaine les mises à jour, en PR.

### Front

HTML, CSS et JavaScript natifs, sans Node. Seule étape de build : la feuille Tailwind, compilée par `django-tailwind-cli` (voir « Installation et lancement »). Les notes étant privées, l'application ne charge aucune ressource depuis Internet : tout est servi en local (#217, #218). Les tests le vérifient : aucune page ni aucun gabarit ne cite de ressource externe (`<script>`, `<link>`, `<img>` en `http(s)://`), et le lanceur de tests (`app_gestion/test_runner.py`) fait échouer toute connexion réseau.

| Outil | Rôle | Chargement |
|---|---|---|
| [Tailwind CSS](https://tailwindcss.com/) | style de l'interface (classes utilitaires) | version 4.3.3 (`TAILWIND_CLI_VERSION`), compilée dans `static/css/tailwind.css` (non versionnée) et chargée par `{% tailwind_css %}` dans `core/templates/base.html` ; thème, styles de base et animations des alertes dans la source `assets/css/source.css` |
| [Material Symbols Rounded](https://fonts.google.com/icons) | icônes (Material 3, variante arrondie, licence Apache 2.0) | fichiers SVG dans `static/icons/`, recopiés dans les pages par `{% icon "nom" %}` (#218) ; une icône s'ajoute avec `python manage.py add_icon <nom>` ; icône d'onglet `core/static/core/favicon.svg` |
| [htmx](https://htmx.org/) | mises à jour partielles de pages (recherche de notes, navigation des calendriers) | version 1.9.11, embarquée dans `static/vendor/htmx/` (licence, provenance et empreinte dans son README), chargée une fois dans `core/templates/base.html` ; attributs écrits `data-hx-…`, la forme valide en HTML (#259) |
| [KaTeX](https://katex.org/) | affichage des formules LaTeX des notes (#99) | version 0.18.11, embarquée dans `static/vendor/katex/` (licence, provenance et empreintes dans son README, polices `woff2` seulement), chargée par `note_taking/templates/note_taking/base.html` avec `note_taking/math.js`, qui rend les formules après chaque échange htmx ; `note_taking/siunitx.js` y ajoute `\qty`, `\unit` et `\num` de siunitx (#519) |
| [CodeMirror 6](https://codemirror.net/) | éditeur des notes : coloration du Markdown, historique, recherche (Ctrl+F) ; le `<textarea>` reste le champ envoyé (#89) | 13 modules ES embarqués dans `static/vendor/codemirror/` (licences, versions et empreintes dans son README, liste dans `packages.json`), résolus par une import map (`{% codemirror_importmap %}`) et chargés par `note_taking/editor.js` sur les pages de création et de modification d'une note ; téléchargés par `python manage.py vendor_codemirror` |

Tailwind détecte les classes dans les fichiers du dépôt (gabarits, code Python, scripts), hors fichiers ignorés par git : une classe n'est générée que si elle est écrite quelque part en entier.

Règle de style : tout le style est en classes Tailwind (#79), dans les gabarits, les composants ou les scripts qui créent des éléments. Il ne reste que deux ensembles de règles CSS propres, pour ce que Tailwind ne couvre pas : `note_taking/static/note_taking/style.css` (HTML produit par le Markdown des notes, sur lequel on ne peut pas mettre de classes : listes, titres, tableaux, callouts) et le bloc `@layer components` de `assets/css/source.css` (animations et ancrage des popovers natives, dont l'apparence est en classes Tailwind, #154, #292, #178), rangé dans ce layer pour que les classes Tailwind puissent le surcharger. Une nouvelle feuille CSS ne se justifie que dans un cas semblable ; une feuille hors `@layer` l'emporte sur toutes les classes Tailwind. Les classes Tailwind sont écrites en entier, sans les construire par morceaux, pour que la compilation les trouve.

Couleurs (#128) : uniquement celles de Tailwind, une famille par rôle : `slate` pour les gris, `blue` pour la couleur principale, `red` pour le danger et les erreurs, `amber` pour les avertissements, `green` pour les succès, plus `white` et `black`. Pas de couleur en dur, ni en classe arbitraire (`bg-[oklch(…)]`), ni dans les feuilles CSS propres, qui utilisent les variables de Tailwind (`var(--color-slate-200)`). Ces variables existent toutes grâce à `@import "tailwindcss" theme(static)` dans `assets/css/source.css`. Seules exceptions : les couleurs des callouts reprises de Quarto (`note_taking/static/note_taking/style.css`), et les ombres et voiles noirs transparents. `core/tests/test_colors.py` vérifie la règle.

Couleurs des projets (#162) : chaque projet a une famille parmi `orange`, `yellow`, `lime`, `emerald`, `teal`, `cyan`, `sky`, `indigo`, `violet`, `purple`, `fuchsia`, `pink`, `rose`, c'est-à-dire hors gris et hors familles qui ont un rôle, pour qu'un projet ne se confonde pas avec un état. Elles sont réservées aux projets : seule la pastille (`{% project_badge %}`, classes dans `core/project_colors.py`) les emploie. Un projet créé sans couleur, par l'import d'une note ou d'une tâche, reçoit la famille la moins utilisée. Avec `DEBUG = True`, une section « Debug » du menu donne la galerie des alertes (`/debug/alerts/`, #156) et l'analyse JSON d'une note (`/debug/notes/json/`, #235) ; sans `DEBUG`, ces adresses n'existent pas. L'accueil général (`/`) montre la note du jour (à ouvrir ou à créer) et les tâches en retard ou à échéance proche (#233). La page « Projets » (`/projects/`, liée depuis l'accueil général) permet de créer un projet, d'en modifier la couleur et la description, et de le supprimer s'il n'est utilisé par aucune note ni tâche.

Liens (#127) : un style de base pour tout lien sans classe (`a:not([class])`, bloc `@layer base` de `assets/css/source.css`), y compris dans le contenu des notes : `blue-700` souligné, plus foncé avec un soulignement épaissi au survol, contour visible au focus clavier. Un lien de texte s'écrit donc sans classe ; un lien qui a sa propre apparence (bouton, menu, case du calendrier) porte ses classes et n'est pas concerné.

Formulaires (#132) : les champs ont un style de base (`@layer base` de `assets/css/source.css`) : largeur bornée à leur conteneur (`max-w-full`, sans quoi une longue option de `<select>` élargit la page), bordure `slate-300`, contour `blue-700` au focus, bordure rouge si `aria-invalid="true"` (posé par Django sur un champ en erreur), erreurs `.errorlist` en `red-800`, cases en `blue-700`, bouton « Parcourir » des champs fichier à l'image d'un bouton `ghost`. Un formulaire à plusieurs champs est une grille, libellés à gauche : le `<form>` porte `grid grid-cols-[max-content_1fr] items-baseline gap-x-3 gap-y-3`, `{{ form }}` y rend deux cellules par champ (`core/templates/core/forms/grid.html`, via `FORM_RENDERER`). Le bouton d'envoi n'est pas dans la grille : il est en haut à droite, dans la barre de page (#546), en `ghost` à icône seule comme la barre d'outils d'une note, et envoie le formulaire par son identifiant (`{% button "Enregistrer la note" icon="save" variant="ghost" icon_only=True form="note-form" %}`). Exception : le bilan des tâches d'une note, dont le bouton, avec son libellé, est à la fin du formulaire, après les tâches revues (#466). Un formulaire à un seul champ garde libellé et champ sur une ligne. Le libellé d'un champ haut (zone de texte, liste à choix multiples), dont la ligne de base est la dernière ligne, est aligné sur sa **première** ligne (`self-start` et un décalage égal à la bordure et au rembourrage du champ, #379) ; une liste à choix multiples a une largeur minimale (`min-w-48`), et le champ Tags sans aucun tag en base dit d'où ils viennent (`TagSelectMultiple`, lié au champ par `aria-describedby`). Le champ Chemin prend la largeur de sa cellule (`w-full min-w-64 max-w-md`, `SectionPathInput`), dans le formulaire de tâche comme dans le bilan d'une note. Un champ de texte placé dans une colonne étroite en prend toute la largeur, pour qu'une saisie courante ne soit pas tronquée : `w-full` pour la zone « Texte » de la recherche, `min-w-0 flex-1` pour le nom d'une recherche enregistrée, à côté de son bouton (#370). Un champ en `w-full` ne donne plus de largeur minimale à sa colonne : celle de la zone « Texte » a donc la sienne (`lg:grid-cols-[minmax(16rem,1fr)_3fr]`), sans quoi elle tomberait au quart de la page dans une fenêtre étroite, et le champ serait plus étroit qu'avant.

Dates (#129) : trois formats d'affichage, selon l'usage, définis dans `core/dates.py` (`DATE_FORMATS`) : **long** « lundi 24 novembre 2025 » quand la date nomme une note (titres, liens « Note du … »), **moyen** « 24 novembre 2025 » dans un texte ou une fiche (échéance, dates d'une image, messages), **court** « lun. 24 nov. 2025 » dans les tableaux et les listes. Le premier du mois s'écrit « 1er » dans les trois formats (« jeudi 1er octobre 2026 », #383). Dans une page, `{% date_time valeur "long" %}` produit `<time datetime="2025-11-24">lundi 24 novembre 2025</time>` ; dans un attribut ou un message, le filtre `{{ valeur|date_text:"moyen" }}` (en Python, `core.dates.date_text`). Le filtre `date` de Django ne sert plus qu'aux formats techniques (`Y-m-d`, `c`, `Y-m`) et au mois du calendrier (`F Y`).

Titres et vocabulaire (#130) : le titre d'onglet suit le modèle « Page · Section » (« Liste des notes · Notes », « Tâche « Relire » · Tâches ») ; une page définit `{% block title %}`, le gabarit de base de son application ajoute la section (`{% block title_suffix %}`), et l'accueil général s'appelle « Gestion générale ». L'accueil d'une app a pour titre d'onglet son titre de page, sans section : « Calendrier des notes », « Calendrier des tâches » (#191). Un titre dit ce que montre la page, et c'est l'entrée du menu marquée `aria-current` lue dans sa section : « Calendrier » sous « Notes » (#378). Une date dans un titre d'onglet est au format moyen. Un élément de la liste de l'app des TODO est une **tâche** (« Créer une tâche », « sous-tâche ») ; le marqueur TODO écrit dans les notes garde son nom. Un morceau de note (voir « Structure générale ») est un **passage** (#362) : « 3 passages dans 2 notes » dans la recherche, « 5 passages et 2 tâches » sur la page Chemins. Le code dit aussi passage (`Passage`, #387) ; l'ancien mot « note part » n'apparaît dans aucune page, aucun message ni aucune aide, ce que `core/tests/test_vocabulary.py` vérifie.

Messages de confirmation (#192) : chaque création, modification et suppression d'un projet, d'une note, d'une tâche ou d'une image affiche un toast de succès, de la même forme : l'objet nommé, au présent (« Le projet « ASTERICS » est créé. », « La tâche « Relire » est modifiée. », « La note du 24 novembre 2025 est supprimée. », « L'image « banc.png » est supprimée. »). Une note se nomme par sa date au format moyen. Si l'analyse d'une note échoue, seul le message d'erreur s'affiche. `core/tests/test_action_messages.py` vérifie chaque message.

Toasts (#293) : les messages sont des notifications **rendues par le serveur** (`{% message_toast %}`, reprise de research-paper-relationship-graph), en bas à droite : visibles sans JavaScript, où elles restent affichées. `core/static/core/toasts.js` ajoute un bouton de fermeture, la touche Échap et la disparition des **succès et informations seulement** (6 s, en pause au survol et au focus) ; les avertissements et les erreurs restent jusqu'à leur fermeture. Une erreur est annoncée par `role="alert"`, les autres messages par `role="status"`. Un script en crée un par `Toast.show(message, "error")` ou `"success"`.

Composants partagés, à charger avec `{% load ui %}` (balises dans `core/templatetags/ui.py`, gabarits dans `core/templates/core/components/`) :

| Balise | Rendu |
|---|---|
| `{% icon "nom" class="size-4 text-amber-600" label="…" %}` | icône Material Symbols en SVG inline, de la couleur du texte ; 24 px (`size-6`) sans classe ; décorative (`aria-hidden`), sauf avec `label`, pour une icône seule qui porte un sens (`role="img"`, `aria-label`) |
| `{% nav_link "app:vue" "Libellé" "icône" %}` | lien du menu, marqué actif (`aria-current="page"`) sur sa page ; les entrées viennent de la `NavSection` de chaque `AppConfig` (#232) |
| `{% button "Libellé" href=url icon="…" variant="…" type="submit" icon_only=True disabled=True form="id" describedby="id" %}` | bouton : `<a>` si `href` est fourni, sinon `<button type="…">` ; variantes `primary` (par défaut), `danger`, `ghost` (fond transparent) et `ghost-danger` (voir la règle d'usage ci-dessous) ; avec `icon_only`, le libellé passe en `aria-label` ; `disabled` désactive un `<button>` (pas un lien) ; `form="id"` relie un `<button>` placé hors de son formulaire (pas un lien) ; `describedby="id"` pose `aria-describedby`, par exemple vers la raison pour laquelle le bouton est désactivé |
| `{% tag_list tags %}` | liste de tags en pastilles, rien si elle est vide |
| `{% project_badge projet link=True %}` | pastille d'un projet : un point de sa couleur devant son nom, rien sans projet ; avec `link`, le nom mène à la fiche du projet (#205) |
| `{% kbd "←" %}` | raccourci clavier en `<kbd>` discret (bordure, petite taille) ; un bouton dont la page gère le raccourci l'annonce avec `keyshortcuts="ArrowLeft"` (`aria-keyshortcuts`) |

Exemples :

```django
{% load ui %}
{% button "Importer" %}
{% url 'todolist:task_edit' task.pk as url %}{% button "Modifier" href=url %}
{% button "Supprimer la note" icon="delete" href=url variant="ghost-danger" icon_only=True %}
```

Usage des variantes de bouton (#145) : un bouton **plein** (`primary`, `danger`) pour l'action principale d'une page ou d'une zone, en général une seule (Importer, Ouvrir la note du jour…) ; un bouton **`ghost`** pour la barre d'outils à côté du titre : actions sur l'objet affiché (exporter, modifier, et supprimer en `ghost-danger`) et enregistrement d'un formulaire ; et pour la navigation (mois précédent/suivant, retour). Toutes les variantes ont la même forme, sans marge : l'espacement revient au conteneur. Au survol, le fond d'un bouton plein s'éclaircit ; un `ghost`, sans fond, en prend un. Les suppressions (`danger`, `ghost-danger`) ont le texte en rouge.

Icônes des boutons (#131) : tout bouton a une icône (paramètre `icon`, jamais un caractère dans le libellé comme « + »), une par action, la même partout (`core/tests/test_icons.py` le vérifie) :

| Action | Icône |
|---|---|
| créer, ajouter | `add` |
| modifier | `edit` |
| supprimer | `delete` |
| renommer | `edit` |
| chemins d'un projet | `account_tree` |
| écarter, rétablir (tâche issue d'une note) | `playlist_remove`, `restore_from_trash` |
| enregistrer | `save` |
| exporter | `download` |
| importer | `upload` |
| retour | `arrow_back` |
| mois précédent, suivant | `chevron_left`, `chevron_right` |
| aujourd'hui, note du jour | `today` |
| terminer (l'édition d'une note), valider (un tableau) | `check_circle` |
| annuler, abandonner (l'édition d'un tableau) | `close` |
| formater (un tableau) | `table` |
| copier (le chemin d'un fichier) | `content_copy` |
| regrouper les titres répétés d'une note | `account_tree` |

Sélection (#497) : l'interface (boutons, menu, plan, raccourcis, textes indicatifs des champs, compteurs) ne se sélectionne pas ; Ctrl+A puis copier sur la page d'une note ne ramène que son titre et son contenu. Règles dans `assets/css/source.css`, détail dans `docs/architecture.md` (« Composants d'interface »).

Confirmation avant envoi (#126, #292) : toute suppression, tout écart ou rétablissement passe par `{% confirm_button %}` (`core/templatetags/ui.py`), une **popover HTML native** sans JavaScript. Le bouton de la page (`type="button"`, `popovertarget`) l'ouvre ; le navigateur la ferme (Échap, clic à côté, « Annuler ») et la place sous le bouton, alignée sur son bord droit, par l'ancrage CSS (`.confirm-popover`, retournée au-dessus si la place manque). Elle contient le message et un formulaire POST, avec « Annuler » (`ghost`) puis l'action (« Supprimer » ou « Écarter » en `danger`, « Rétablir » en `primary`). Sans JavaScript, elle fonctionne aussi. Le bouton d'une suppression impossible est désactivé, relié à sa raison (`describedby`), et n'ouvre rien. Le message **ne reprend pas le nom de l'objet** (un titre de tâche peut être très long, avec un lien) : la page ou la ligne montre déjà de quoi il s'agit ; il dit seulement ce qui disparaît avec lui (« et ses 2 sous-tâches »). La popover ne défile jamais : le texte passe à la ligne et la hauteur s'adapte. Les vues de suppression n'acceptent que POST : il n'y a pas de page de confirmation.

Les principes de ces composants (un composant par rôle, l'apparence en variante, des paramètres ajoutés seulement quand une page en a besoin) sont décrits dans `docs/architecture.md`, section « Composants d'interface ».


Le type checking se fait avec `mypy` et `django-stubs` (configuration dans `mypy.ini`) :

```powershell
mypy .
```

Le lint et le formatage se font avec `ruff` (configuration dans `pyproject.toml`) :

```powershell
ruff check .        # lint (ajouter --fix pour corriger automatiquement)
ruff format .       # formatage
```

Les tests se lancent avec :

```powershell
python manage.py test
```

Le parseur de notes est testé sur une note d'exemple (`note_taking/tests/data/exemple.qmd`) dont le résultat attendu est figé dans `exemple.json`. Après un changement de comportement voulu, régénérer ce fichier puis relire son diff :

```powershell
$env:UPDATE_GOLDEN = "1"; python manage.py test note_taking.tests.test_parser; Remove-Item Env:UPDATE_GOLDEN
```

Les commits de formatage pur sont listés dans `.git-blame-ignore-revs`. Pour que `git blame` les ignore :

```powershell
git config blame.ignoreRevsFile .git-blame-ignore-revs
```

### Structure du dépôt

```
app_gestion/          # configuration du projet (settings, urls)
core/                 # éléments communs : projets, sections (sujets), tags, page d'accueil, gabarit de base, statiques
images/               # images utilisables dans les notes (modèle, import)
note_taking/          # application de prise de notes
todolist/             # application de gestion des tâches
docs/                 # documentation (architecture et décisions)
assets/css/source.css # source de la feuille Tailwind (thème, styles de base)
static/               # statiques communs : bibliothèques embarquées (vendor/), feuille compilée (css/, non versionnée)
manage.py
db.sqlite3            # base de données (non versionnée)
media/note_images/    # images importées (non versionnées)
notes_quarto_files/   # fichiers sources .qmd des notes (non versionnés)
```

## Prise de notes

Les notes sont organisées par jour : une note correspond à une date (unique) et son contenu est stocké en base de données (champ `body`), au format markdown / quarto. La base fait foi : le corps est stocké sans bloc d'en-tête (`---` / `date: …` / `---`), la date étant celle de la note.

Une note peut être :

- créée et modifiée directement dans l'application (`/notes/new/`, puis `/notes/<AAAA-MM-JJ>/edit/`),
- importée depuis un ou plusieurs fichiers quarto (`.qmd`),
- réimportée depuis son fichier : depuis la liste des notes, ou par le bouton « Importer le fichier de la note » de sa page (#134). Une note déjà en base n'est jamais remplacée d'office : si le fichier diffère, le compte rendu montre les deux versions côte à côte et ce qui change, et propose de garder la version importée (#115).

À chaque enregistrement, le contenu est analysé et découpé en *passages* (voir ci-dessous), et les tâches éventuelles sont générées.

**Capture rapide** (#386) : depuis n'importe quelle page, Ctrl+Maj+K (⌘⇧K sur un Mac) ou l'entrée « Saisie rapide » en tête du menu ajoute une ligne, ou une tâche, à la note du jour, créée au besoin. Entrée l'enregistre ; par défaut en tête de note, sans projet, ou en fin de la section choisie dans le plan, ou sous un nouveau titre. La page en cours ne bouge pas.

Si une note a changé depuis l'ouverture de son éditeur (capture rapide, autre onglet), les deux modifications sont **réunies** quand elles ne se touchent pas (#472) : la note est enregistrée, un toast le dit, et l'éditeur reprend les lignes venues d'ailleurs sans perdre le curseur. Sinon l'enregistrement est refusé et le texte saisi gardé : l'encadré dit ce qui a changé dans la version enregistrée, sous quel titre (#471) ; on peut la voir, puis la remplacer.

Dans l'éditeur, **« Enregistrer la note »** (et Ctrl+S) enregistre **sans quitter l'éditeur** (#389) : la page ne bouge pas, et le résultat s'affiche en toasts (note modifiée, titres à vérifier, liens vers des notes absentes, tâches à revoir). **« Terminer l'édition »** enregistre puis affiche la note, ou le bilan des tâches à revoir. Le premier enregistrement d'une nouvelle note mène à son éditeur.

### Import de fichiers

Le nom du fichier doit être la date de la note au format `AAAA-MM-JJ` (exemple : `2025-11-24.qmd`).

Le fichier doit commencer par un bloc de métadonnées dont la date correspond au nom du fichier :

```
---
date: 2025-11-24
---
```

Ce bloc sert uniquement à vérifier la date : il est retiré avant l'enregistrement. Dans l'éditeur de l'application, un bloc d'en-tête éventuel est traité de la même manière (une date différente de celle de la note est refusée).

### Structure générale

Une note est structurée de cette manière :

```
# Projet (exemple : ASTERICS)
## Réunion
### Préparation
#### Ordre du jour
```

Un seul niveau a un sens propre à l'application : `#` donne le **projet** (#287). Les titres suivants, `##` à `######`, forment le **chemin** sous le projet, sans limite de profondeur : ici « Réunion › Préparation › Ordre du jour ». Un texte hérite du projet et du chemin des titres au-dessus de lui. Un titre est un niveau, quel que soit son texte : une virgule ou une barre oblique n'y change rien (« Conception, approvisionnement et fabrication », « Rapport RT17/A »).

Le contenu est découpé en *passages* (le modèle `Passage`, #362, #387) : un passage est une section **telle qu'écrite**, le texte entre un titre et le suivant, à sa place dans la note. Un titre répété (`# A` … `# B` … `# A`) donne deux passages, chacun avec son lien vers sa propre occurrence dans la page de la note ; un bloc `{.metadata}` écrit après du texte en ouvre un nouveau sous le même titre, pour que ses tags ne valent que pour la suite. Les passages sont recalculés à chaque enregistrement de la note : c'est un index, pour la recherche, les compteurs et les tâches, la note fait foi. Les projets sont créés automatiquement s'ils n'existent pas encore ; un nom de projet ignore la casse (#374) : `# chantier nord` retrouve « Chantier Nord », écrit comme la première fois. Projets, chemins et tags sont communs aux notes et aux tâches (app `core`). Un projet utilisé par une note ou une tâche ne peut pas être supprimé.

Un chemin est une suite de **sections** du modèle, un arbre sous le projet (#295) : le même titre sous deux projets est deux sections, et deux titres qui ne diffèrent que par la casse sont le même niveau, écrit comme la première fois. Le nom d'un niveau est le texte du titre **sans ses attributs** Pandoc (#367) : `## Réunion de chantier {#reu-12}` est le niveau « Réunion de chantier », comme l'affiche la note. Une section qu'aucune note ni tâche n'utilise plus est supprimée à l'enregistrement d'une note.

Une tâche s'écrit en case à cocher, `- [ ] texte` : voir « Génération des tâches ».

Un titre peut **sauter un niveau** (`# Projet` puis `### Détail`, sans `##`) : le chemin reste « Détail » sous le projet, car il se fait des titres et pas de leur niveau. L'enregistrement de la note (création, modification, version importée gardée) **le signale** par un avertissement après le message de succès (« Ligne 5 : le titre « Détail » (###) saute un niveau sous « Projet » (#). »), avec le nombre des autres titres dans le même cas ; le compte rendu d'import les liste sous chaque note créée. Un titre `##` à `######` **sans projet** (`#`) au-dessus de lui est signalé aussi : son contenu est gardé sans projet. Le texte de la note n'est jamais réécrit.

Un projet ou un niveau **qui vient d'être créé** alors qu'un existant en est proche (#374 : casse, accents, ponctuation ou pluriel simple, comme la recherche) est signalé de la même façon : « Niveau « Reunion de chantier » créé : un niveau proche, « Réunion de chantier », existe déjà au même endroit (Chantier Nord). ». Rien n'est réécrit : on corrige le titre, ou on réunit les deux niveaux depuis la page Chemins.

Le texte écrit **avant le premier titre `#`** (une note prise vite, sans choisir de projet) est un passage **sans projet** (#385) : la recherche le trouve (son résultat mène au « Début de la note », et la vue Document le range sous « Sans projet »), ses images sont liées, et ses cases deviennent des tâches à ranger (voir « Génération des tâches »). L'enregistrement le rappelle, en premier avertissement : « 3 lignes sans projet, avant le premier titre « # » : à ranger sous un projet. ».

Les titres présents dans les blocs de code (` ``` `) et dans les callouts (`::: {.callout-note ...}`) ne sont pas interprétés.

### Chemins d'un projet : arbre, renommage et réunion

**Fiche d'un projet** (#205) : `/projects/<id>/`, depuis la page Projets et les pastilles de projet, réunit ses tâches, ses notes, ses images et sa frise ; l'arbre de ses chemins la restreint à un niveau, descendants compris.

**Renommer un projet** (#170) : sur la page « Modifier le projet », le bouton « Renommer le projet » ouvre le même parcours en trois temps que pour un niveau (ci-dessous) : le nouveau nom, un **bilan** qui liste ses titres `#` dans les notes (la note, la ligne), puis l'écriture. Le projet est renommé **en place** : sa couleur, sa description, ses passages, ses niveaux et ses tâches le suivent, et **tous** ses titres `#` sont réécrits (un titre gardé sous l'ancien nom recréerait l'ancien projet). Un titre de projet est repéré comme le parseur nomme le projet : le titre entier, casse et espaces ignorés. Le nom est refusé s'il est vide, identique, ou celui d'un autre projet ; un simple changement de casse est permis.

**Changer un titre `#` dans une note** (#170) : écrire `# Gamma` à la place de `# Alpha` dans l'éditeur, c'est peut-être renommer le projet, ou seulement ranger cette note ailleurs. À la fin de l'édition, un **bilan** demande, pour chaque titre de projet renommé :
- **renommer le projet partout** : « Alpha » prend le nom « Gamma », avec sa couleur, ses niveaux et ses tâches, et son titre est réécrit dans les autres notes ;
- **seulement dans cette note** (choix par défaut, ce qui est enregistré) : « Gamma » est un nouveau projet, « Alpha » garde ses autres notes ;
- **ne pas renommer** : le titre de la note reprend « Alpha ».

Dans tous les cas, les tâches de la note suivent leur titre, sans doublon. Écrire le nom d'un projet qui existe déjà n'est pas un renommage : le texte y est rangé, sans bilan. Le renommage attend le choix même si l'on enregistre plusieurs fois sans quitter l'éditeur (Ctrl+S) ; il est oublié si le titre reprend son ancien nom.

La page **Chemins** d'un projet (`/projects/<id>/paths/`, bouton sur la page Projets, #299) montre l'arbre de ses niveaux, indenté, avec ce qui utilise chacun : passages et tâches (« 5 passages et 2 tâches »), **descendants compris**.

**Renommer un niveau** réécrit ses titres dans les notes, en trois temps : le nouveau nom, puis un **bilan** qui liste chaque titre à réécrire (la note, la ligne, la suite des titres) avec une case cochée que l'on peut décocher, puis l'écriture, qui se fait en une seule fois. Un titre est repéré par la **suite des titres au-dessus de lui**, projet compris, et non par son niveau : `### Réunion` sans `##` au-dessus est le même niveau que `## Réunion`. Un titre décoché garde son ancien nom : l'ancien et le nouveau niveau coexistent alors, chacun avec ses notes. Si tous les titres sont renommés, le niveau l'est **en place** : ses sous-niveaux et les tâches saisies à la main qui le portent le suivent. Les tâches issues des notes gardent leur fiche (avancement, échéance, parent, état) et suivent leur nouveau chemin. Les attributs d'un titre (`{#id .classe}`) sont gardés. Le nom est refusé s'il est vide ou identique ; un simple changement de casse est permis. Si une note a changé entre le bilan et la confirmation, rien n'est écrit.

**Réunir deux niveaux** (#373) : renommer un niveau avec le nom d'un niveau frère (même parent, casse ignorée) les réunit, dans le même parcours. La page l'annonce, puis le bilan liste les titres à réécrire et ce que la réunion entraîne : ce qui change de niveau (passages et tâches, sous-niveaux compris), les sous-niveaux de même nom réunis à leur tour, ceux qui passent sous le niveau gardé, et ceux dont le nom n'est que proche (« Preparation » et « Préparation »), qui restent deux et se réunissent ensuite. Le niveau gardé est celui qui existait (son nom, sa casse) : les titres sont réécrits à son nom. Si tous les titres sont cochés, l'autre niveau disparaît, et ses tâches saisies à la main le rejoignent ; sinon, il garde les notes décochées. Si deux tâches de même texte d'une même note se retrouvaient sous le même chemin, elles n'en feraient plus qu'une : la note est refusée et rien n'est écrit. La page Chemins marque les niveaux frères aux noms proches (accents, ponctuation, pluriel simple), avec un lien « Réunir avec … » qui ouvre ce bilan.

**Supprimer un niveau** n'est possible que s'il est **inutilisé, descendants compris** : le bouton est désactivé, relié à ce qui l'utilise, sinon. La suppression emporte ses sous-niveaux et passe par la confirmation (popover) qui le dit. Un niveau utilisé se renomme. Une tâche écartée ne retient pas le niveau : elle le perd (sa fiche garde son chemin écrit).

### Tags supplémentaires

Il est possible d'ajouter plus de tags en ajoutant un bloc avec la classe `metadata` :

```
::: {.metadata}
tags: [tag supplémentaire 1, tag supplémentaire 2]
:::
```

Ce sont les **seuls tags** d'une note (#296) : les titres font le chemin, pas des tags. Un tag a une **portée**, jamais un niveau : il s'applique à la branche où il est écrit, sous-niveaux compris. Si au même niveau un autre jeu de tags est donné, il remplace le précédent :

```
# Projet
## Sujet
### Section 1

Tags : aucun

::: {.metadata}
tags: [m1, m2]
:::

Tags : m1, m2

::: {.metadata}
tags: [m3, m4]
:::

Tags : m3, m4

#### Section 2

Tags : m3, m4

::: {.metadata}
tags: [m5, m6]
:::

Tags : m3, m4, m5, m6

### Section 3

Tags : aucun
```

Un niveau qui doit apparaître dans le chemin s'écrit donc en titre, pas en tag. Ces deux notes ne donnent pas la même chose :

```
# P                     chemin : S › S-S
## S                    tag    : tag, sur toute la branche de S
::: {.metadata}
tags: [tag]
:::
### S-S
```

```
# P                     chemin : S › tag › S-S
## S                    tags   : aucun
### tag
#### S-S
```

Ces tags restent transverses : on les retrouve quel que soit le projet. Après une évolution de l'analyse, `python manage.py reprocess_notes` recalcule les passages de toutes les notes et supprime les tags que plus rien n'utilise.

### Génération des tâches

Une tâche s'écrit comme une **case à cocher** vide, la syntaxe de Pandoc et de Quarto, n'importe où dans une note (#297) :

```
# Projet
## Sujet
### Réunion

- [ ] Première tâche
- [ ] Deuxième tâche
  - [ ] Sous-tâche
- [x] Déjà fait : ni tâche ni rien
- Une idée, qui n'est pas une tâche
```

La tâche est rangée dans le **chemin des titres au-dessus d'elle** (ici « Sujet › Réunion »). Une case cochée `- [x]` n'est pas une tâche : elle est ignorée, comme tout élément de liste sans case.

Pour qu'une note reste lisible en texte brut, sans cases, une branche peut être marquée **liste de tâches** par un bloc `metadata` : chaque élément de liste y est alors une tâche, avec ou sans case.

```
## Réunion

::: {.metadata}
todo: true
:::

- Première tâche
- Deuxième tâche
```

Le marqueur a la portée des tags du bloc : la branche où il est écrit, sous-niveaux compris. `todo: false` le retire pour une branche plus profonde. Il pose aussi le tag `TODO` sur les passages de la branche, que la recherche retrouve. Un titre `TODO` n'a plus de sens propre : c'est un niveau du chemin comme un autre.

Le titre de la tâche est le texte de la ligne, sans son marqueur de liste (`-`, `*`, `+`, `1.`, `1)`) ni sa case (`[ ]`). Une ligne vide, réduite à son marqueur, ou qui n'est pas un élément de liste (un paragraphe) est ignorée ; le titre est limité à 500 caractères. Les cases d'un bloc de code ne sont pas des tâches.

Une ligne en sous-liste crée une sous-tâche de la tâche au-dessus d'elle (#238), selon la règle d'imbrication de Pandoc, celle du rendu : son marqueur commence au moins à la colonne du texte de la ligne parente (2 espaces après `- `, 3 après `1. `). Une tâche est reconnue par la date de la note, le chemin de sa ligne (titres de la section, puis éléments parents, tâches ou non) et son texte (#240) : la même ligne sous un autre sujet ou sous un autre parent donne une autre tâche. Indenter une ligne plus tard change donc son chemin : le bilan propose alors de remplacer l'ancienne tâche par la nouvelle.

Chaque tâche est rattachée au projet et à la dernière section du chemin de son passage, n'a pas d'échéance et reçoit comme tags ceux du passage (sans `TODO`). Une tâche déjà générée pour la même ligne n'est pas recréée.

Une case écrite **avant le premier titre `#`** donne une tâche **sans projet ni chemin**, « à rattacher à un projet » (#385) : on lui choisit son projet (et son chemin) dans le bilan de la note. Tant qu'elle n'en a pas, elle reste à revoir : le bilan revient au prochain enregistrement de la note. Sa fiche le signale, et la liste des tâches la range sous « Sans projet ».

Une tâche créée depuis une note est **à revoir** : tant qu'une note en a, son enregistrement ouvre une page bilan (#239, #240). Dans l'éditeur, le bilan ne s'ouvre qu'avec « Terminer l'édition » ; « Enregistrer la note » signale seulement les tâches à revoir (#389). Après un import, le compte rendu indique le nombre de tâches à revoir de chaque note, avec un lien vers son bilan. Le bilan présente :

- les tâches de la note : échéance, priorité, projet et sujet s'y règlent pour chacune ;
- les tâches dont la ligne a disparu, parce qu'elle a été modifiée, déplacée ou retirée : la garder, l'écarter, ou la remplacer par la tâche d'une nouvelle ligne, qui lui garde son avancement, son échéance et ses sous-tâches. Quand la note a une nouvelle tâche de **même texte** (casse et blancs ignorés), le plus souvent parce qu'un titre au-dessus de la ligne a été renommé, « La remplacer par » cette tâche est choisi d'avance ; « La garder » reste possible (#382). Sous chaque tâche, son ancien chemin, et en face celui de la nouvelle ligne de même texte, les niveaux changés en gras. Un titre renommé dans l'éditeur passe donc par le bilan, alors que la page Chemins déplace les tâches sans rien demander : on voit ce qui bouge.

« Enregistrer les tâches » les rend revues et revient à la note ; « Plus tard » y revient sans rien changer, et le bilan reviendra au prochain enregistrement.

Ce qu'on a noté vite revient sur l'**accueil général**, dans le bloc « À traiter » (#384), tant qu'on ne s'en est pas occupé : les tâches à revoir, par note, avec un lien vers son bilan ; les tâches en cours sans échéance (ni déclarée voulue, ni à revoir), les plus anciennes d'abord, avec un lien vers la liste filtrée ; les notes qui ont du texte sans projet, avec un lien vers la recherche « Sans projet » ; les tâches sans projet hors bilan. Dix lignes au plus par rubrique, puis « et N autres » ; sans rien à traiter, le bloc dit « Rien à traiter. ».

Une tâche issue d'une note s'**écarte** au lieu de se supprimer : elle n'est plus affichée, et la note ne la recrée pas. Tout son arbre est écarté avec elle, sous-tâches saisies à la main comprises, et de même pour une tâche saisie à la main qui porte une tâche issue d'une note : le bouton « Écarter la tâche » remplace alors « Supprimer la tâche ». L'état « Écartées » de la liste des tâches (`?state=dismissed`) permet de la **rétablir**, avec ses sous-tâches écartées (#290). Si sa tâche parente est elle-même écartée, elle revient sans parent, et le message le signale.

### Images

Les images sont importées séparément et stockées dans `media/note_images/`. Sur la page des images (`/images/`), le bouton « Importer des images » ou un dépôt de fichiers sur la page les importe sous leur nom d'origine, avec un compte rendu (images importées, déjà présentes sous ce nom et gardées, refusées avec la raison, #321) ; une image collée (Ctrl+V) y est importée sous un nom généré (`capture-…`). L'import unifié de la liste des notes accepte aussi des images. Dans une note, une image est référencée par son nom de fichier :

```
![Légende](chemin/vers/image.png)
```

Au moment de l'analyse, le chemin est remplacé par une référence vers l'image en base (`image:<id>`), à partir du nom de fichier uniquement. L'image doit donc avoir été importée avant la note.

Une image **seule dans son paragraphe**, avec un texte entre crochets, est une figure : ce texte s'affiche dessous, en légende (#422). La légende n'est numérotée (« Figure 1: ») qu'avec un identifiant `{#fig-…}`. `{fig-alt="…"}` donne un texte alternatif différent de la légende. Une image au milieu d'un texte, ou sans texte entre crochets, n'a pas de légende.

**Agrandir et télécharger** (#516) : un clic sur une image d'une note (ou Entrée, au clavier) l'ouvre en grand, avec sa légende. On y zoome à la molette, en pinçant, avec les boutons + et − (de « ajusté » à 800 %), « Ajuster » et « 100 % », ou d'un double-clic ; on s'y déplace en glissant ; ← et → passent à l'image précédente ou suivante de la note ; Échap, × ou un clic sur le fond ferment. Le bouton « Télécharger », dans le coin de l'image au survol et dans la fenêtre, donne le fichier sous le nom de sa légende : « Figure 2 - Légende.png » pour une figure numérotée, « Légende - 1.png » pour une image d'une figure en colonnes, et le nom de l'image en base sans légende.

Une image désignée par une adresse externe (`![Légende](https://…)`) n'est pas une image importée : elle ne bloque pas l'analyse, et elle n'est pas chargée. Elle s'affiche comme un lien vers son adresse, avec sa légende pour texte, pour que le navigateur ne contacte aucun serveur tiers (#220), quelle que soit la façon de l'écrire, HTML compris (#458).

Les images sont gérées par l'app `images` (modèle `Image`) ; leurs pages restent dans la prise de notes. Une image a un nom (son nom de fichier d'origine, unique), un fichier affiché et, pour les images créées dans l'application à terme, un fichier source éditable. Son format (vectoriel ou matriciel) se déduit du fichier, et son origine (importée ou créée dans l'application) de la présence d'une source.

Chaque passage est lié aux images qu'il utilise (liens recalculés à chaque enregistrement de la note). Une image utilisée par une note ne peut pas être supprimée.

**Renommer une image** (#197) : depuis sa page, « Renommer » change son nom (l'extension reste) et réécrit ses références dans toutes les notes, quel que soit le dossier écrit, légende et attributs gardés ; le fichier ne change pas. Un nom déjà pris par une autre image (casse ignorée), vide, ou contenant une espace ou l'un des caractères `\ / : * ? " < > | ( ) [ ] # %` est refusé. Le message dit combien de références ont été réécrites, dans combien de notes.

### Liens entre notes

Une note en cite une autre par un lien Markdown ordinaire vers sa date (#206) :

```
Voir [la réunion de lundi](2026-03-09), et son [ordre du jour](2026-03-09#ordre-du-jour).
```

L'ancre est l'identifiant d'un titre de la note citée, celui de Quarto (minuscules, espaces en tirets : `#ordre-du-jour`) ; c'est aussi celui de son plan dans l'application. Pour Pandoc, c'est un lien relatif valide ; mais Quarto ne reconnaît une autre page du projet qu'à son fichier. **L'export ajoute donc l'extension** : le lien devient `(2026-03-09.qmd#ordre-du-jour)`, les notes sont côte à côte à la racine de l'archive, et Quarto en fait un lien vers la page `.html` de la note. **L'import la retire** : une note exportée puis réimportée revient telle qu'elle était. La forme avec `.qmd` est aussi acceptée dans l'application.

Dans l'application, le lien mène à la page de la note, à la section visée, dans un nouvel onglet, comme tout lien d'une note qui quitte la page (marqué « ↗ », #438). Une note qui n'existe pas encore n'empêche pas l'enregistrement : le lien est signalé (souligné en pointillés, en rouge, avec une explication au survol) et mène à la création de la note à cette date ; l'enregistrement le rappelle. Un lien écrit dans du code n'est pas un lien. Dans l'éditeur, `](` propose les notes existantes, les plus récentes d'abord (`AAAA-MM-JJ`).

La page d'une note liste, sous son texte, les notes qui la **citent** (#207) : pour chaque passage qui contient un lien vers elle, la note, le projet et le chemin du passage, la ligne du lien, et un lien vers ce passage. Ces liens sont recalculés à chaque enregistrement (et par `reprocess_notes`) ; un lien vers une note à venir est gardé, et la note le voit dès sa création.

Un lien vers un **fichier local ou réseau** (`[plan](C:\Docs\plan.pdf)`, `\\serveur\partage\…`, `file:///…`), qu'un navigateur refuse d'ouvrir depuis une page web, s'affiche comme son texte suivi d'un bouton « Copier le chemin » (#496) : le chemin, en forme Windows, se colle ensuite dans l'explorateur.

Un **titre répété** sous le même parent (`# A`, `# B`, `# A`) n'est jamais réorganisé d'office (#315) : la note est enregistrée telle qu'écrite, puis la page de la note propose « Regrouper les titres répétés », avec un aperçu et une case par titre. Le texte du second titre rejoint le premier, avant ses sous-titres. Un regroupement qui changerait les tags ou le chemin d'une ligne, ou le parent d'une tâche, n'est pas proposé.

### Fonctionnalités

- calendrier des notes (`/notes/`, l'accueil des notes) : chaque jour qui a une note porte une étiquette par projet, avec la pastille de sa couleur (#162, #378), ou « Note » si elle n'a que du texte sans projet ;
- liste des notes (`/notes/list/`), avec la pastille de chaque projet (couleur et nom, séparées, #378 ; le texte sans projet n'en donne pas), triable par date et filtrable par date ou par un ou plusieurs projets, cochés dans une liste repliable où l'on peut chercher (#178) : tri et filtres sont dans l'adresse (`?sort=-date&project=ASTERICS&project=PDS1&date_from=2025-11-01`) et s'ouvrent depuis les en-têtes de colonne, sans JavaScript ;
- page d'une note (`/notes/<AAAA-MM-JJ>/`), présentée comme une feuille, titre et actions toujours visibles (#421) : le texte de la note **tel qu'écrit**, dans l'ordre, avec le texte placé avant le premier titre et les tags des blocs `{.metadata}` en pastilles (`todo: true` donne la pastille `TODO`), puis les notes qui la citent (#207) ; le résultat de l'analyse en JSON reste à `/notes/<AAAA-MM-JJ>/json/` (lien dans la section de debug, #235),
- bilan d'une semaine (`/week/`, depuis l'accueil, #208) : notes par projet, tâches terminées, créées et en retard, semaine précédente et suivante,
- recherche des passages (`/notes/search/?q=…`, l'adresse se partage) dans une seule zone de texte : `banc thermique` (tous les mots, casse et accents ignorés, au singulier comme au pluriel pour un mot de 5 lettres ou plus : `thermique` trouve aussi « thermiques », mais `mot` ne trouve pas « mots », #372), `"phrase exacte"` (telle qu'écrite : le singulier ne trouve pas le pluriel), `therm*`, `-brouillon`, `projet:Alpha`, `chemin:Réunion/Préparation` (niveaux dessous compris, au singulier comme au pluriel : `chemin:"calcul thermique"` trouve « Calculs thermiques »), `tag:urgent`, `-tag:fini`, `date:2026-10` ou `date:2026-09..2026-10`, `sans:projet` (le texte sans projet, écrit avant le premier titre `#`, #385 ; `-sans:projet` le retire) ; une aide de syntaxe est sur la page ; elle dit ce qu'est un passage, et que tous les mots sont cherchés dans le même passage. Le décompte dit « 3 passages dans 2 notes » (#362). Les résultats sont groupés par note, avec l'extrait où les mots trouvés sont surlignés et un lien vers la section et le chemin au-dessus de chaque résultat. Une vue « Document » (`?view=document`) assemble les résultats en un texte rendu comme une note, regroupé par date ou par chemin (`?group=date` ou `path`). Elle se lit comme la page d'une note : feuille, plan, sections repliables, bandeau collant avec les options (#431). « Trier par » classe les résultats par pertinence ou par date (`?sort=relevance`, `newest` ou `oldest` ; par date seulement dans la vue « Document », #430). Ses titres sont ceux des niveaux, sous leur nom en base : un niveau écrit de plusieurs façons dans les notes (« Réunion de Chantier », « Réunion  de chantier ») ne fait qu'un groupe, et deux projets qui ne diffèrent que par la casse (« Chantier Nord », « Chantier nord ») restent deux groupes, jamais mêlés (#369). Les cases de projets et l'arbre des chemins (avec le nombre de passages par niveau, « (12) », qu'une ligne sous le titre « Projets et chemins » explique et qui se lit « 12 passages » au survol et avec un lecteur d'écran) s'ajoutent à la zone de texte ; sous un niveau coché, les cases sont cochées et grisées, puisqu'elles sont comprises dans la recherche (#433) ; sous l'arbre, une case « Sans projet » garde le texte sans projet, avec son compteur (#385),
- recherches enregistrées (#203) : une requête gardée sous un nom (nom unique, casse et accents ignorés), relancée d'un clic, renommée ou supprimée depuis la page de recherche ; le texte de la zone est gardé avec les cases cochées de l'arbre (#380), « Sans projet » comprise (#385),
- suppression d'une note.

## Gestion des tâches

Les tâches peuvent être créées manuellement ou générées depuis les notes (lignes d'une section marquée du tag TODO). Une tâche possède :

- un titre et une description,
- un projet (obligatoire), un **chemin** facultatif sous ce projet et des tags ; une tâche issue d'une note reprend le projet, le chemin et les tags de son passage à sa création,
- une priorité (basse, moyenne, haute),
- une date d'échéance facultative ; son absence peut être déclarée voulue (« Pas d'échéance, c'est voulu », #384), ce qui la sort du rappel de l'accueil, et lui donner une date annule ce choix,
- un avancement de 0 à 100 %,
- un état « terminée »,
- une tâche parente éventuelle (sous-tâches).

Une tâche sans sous-tâche est terminée à 100 % d'avancement. Une tâche qui a des sous-tâches a un avancement **calculé** : la moyenne de celui de ses enfants, recalculée à chaque changement d'un enfant, sur tous les niveaux (#164) ; il ne se saisit pas. Elle se **valide à la main** : la cocher la marque terminée, à tout moment (une validation alors que des enfants sont en cours est une incohérence, signalée). Tant qu'elle n'est pas cochée, elle reste en cours, « à valider » quand tous ses enfants sont terminés ; et elle se décoche d'elle-même dès qu'un de ses enfants n'est plus terminé. Le formulaire d'une sous-tâche propose le projet et l'échéance de sa parente, sans les imposer. Seule une boucle parent-enfant est refusée.

Le détail d'une tâche qui a des sous-tâches montre, sous leur tableau, une **frise de type Gantt** (#168, `todolist/gantt.py`, `todolist/gantt.html`) : la tâche observée en première ligne, puis une ligne par sous-tâche, indentée comme dans le tableau ; une barre de sa création à son échéance (sans échéance : jusqu'à sa date de complétion si elle est terminée, sinon jusqu'à aujourd'hui, bord droit en pointillés), remplie selon son avancement, aux couleurs du signal de son échéance ; un trait pour aujourd'hui ; l'échéance de la tâche observée est un repère rouge daté en haut de l'axe, prolongé par un trait discret dans les lignes (#186) ; un repère au début de chaque mois, janvier portant l'année quand l'axe en couvre plusieurs. Quand aujourd'hui est loin après toutes les dates de la frise (plus de deux semaines et d'un quart de sa longueur), l'axe s'arrête à la dernière et « Aujourd'hui → » s'affiche au bord (#186). Sur un écran étroit (#185), la colonne des noms ne prend pas plus de 35 % de la largeur, et les repères de mois s'espacent (un sur trois, six ou douze) selon la largeur de la frise, par des requêtes de conteneur (`@container`). Les positions, en pourcentage de l'axe, passent par des variables CSS lues par des classes Tailwind (`left-(--start)`), sans localisation (`unlocalize`).

L'accueil des tâches est un calendrier du mois (#167), sur le même composant que celui des notes (`core/month_calendar.py`, `core/components/month_calendar.html` ; chaque app fournit le gabarit d'une case) : une tâche en cours s'y place à son échéance, une tâche terminée à sa date de complétion (`completed_at`, remplie quand elle passe à terminée, vidée sinon) ; trois tâches au plus par case (point du projet, titre en lien, terminées atténuées, en retard en rouge), puis « + N autres » ; un « + » au survol crée une tâche avec cette échéance. Le numéro du jour et « + N autres » mènent à la page du jour (`/tasks/day/AAAA-MM-JJ/`, #181) : toutes ses tâches, selon la même règle, dans le tableau de la liste (même tri, parents d'une sous-tâche atténués), avec « Créer une tâche » à cette échéance, le jour précédent et le suivant, et le retour au mois. Les deux calendriers gardent la hauteur de six semaines, même pour un mois plus court, pour ne pas sauter d'un mois à l'autre (#275), et les flèches ← et → changent de mois (#276, raccourci annoncé aux lecteurs d'écran, sans effet pendant la saisie).

Les écarts entre une tâche et ses sous-tâches ne sont pas empêchés mais **signalés** (#165), sur le parent comme sur l'enfant : échéance d'une sous-tâche après celle de son parent, projet différent de celui du parent, parent terminé avec une sous-tâche en cours. Le détail d'une tâche les liste dans un encadré « À corriger », avec un lien vers l'autre tâche ; les listes marquent une tâche incohérente d'une icône d'avertissement.

La liste (`/tasks/list/`) est un tableau arborescent (#166) : chaque tâche racine forme un groupe, ouvert par la pastille de son projet, avec ses sous-tâches indentées sous leur parent direct. Une ligne porte la case à cocher, le nom (lien vers le détail, avec la mention « à valider » d'un parent et l'icône d'incohérence), l'avancement en barre (`<progress>`, bleue en cours, verte à 100 %, #182), le temps restant (« aujourd'hui », « dans 3 j », « 2 j de retard », en semaines puis en mois au-delà de 30 et 90 jours ; rouge en retard, ambre sous 3 jours), l'échéance et la date de complétion. Les frères sont triés par échéance, sans échéance à la fin, et les racines par l'échéance la plus proche des tâches non terminées de leur arbre. Un **filtre d'état** dans l'en-tête de la colonne « Tâche » (#294, #178) choisit les arbres affichés : en cours (par défaut), terminées (racine terminée), toutes, ou écartées, qui ont leur propre tableau avec le bouton « Rétablir » ; le même panneau filtre par titre (sans casse ni accents), projets (un ou plusieurs cochés, avec leur pastille, dans une liste repliable où l'on peut chercher) et chemin (descendants compris), le panneau de la colonne « Échéance » filtre les tâches sans échéance à fixer (`?due=none`, hors tâches à revoir, dont le bilan règle l'échéance), sans échéance voulue (`declared`) ou avec échéance (`set`) (#384), et les colonnes Tâche, Avancement, Échéance et « Terminée le » trient (`?sort=title`, `-due`…), les sous-tâches restant sous leur parent. Par date de complétion (#255, `?sort=-completed` au premier clic), les tâches terminées viennent d'abord, de la plus récente à la plus ancienne, puis les autres, dans l'ordre de l'échéance. Tri et filtres sont dans l'adresse (`?state=done&project=ASTERICS&sort=-due`). Le détail d'un parent reprend le même tableau pour ses sous-tâches (`todolist/task_table.html`, arbre construit par `todolist/tree.py`). La case d'une tâche sans sous-tâche la passe à 100 %, et la décocher lui rend l'avancement qu'elle avait avant d'être terminée, 0 % si elle a été créée terminée (#237) ; celle d'une tâche qui a des sous-tâches la valide ou non. Dans la liste, la ligne cochée et celles de ses ancêtres sont mises à jour sur place, sans recharger la page : la position et l'état affiché restent tels quels, et un arbre dont la racine vient d'être terminée ne change d'état affiché qu'à la visite suivante. Dans le détail, dont l'en-tête et la frise changent aussi, la page est rechargée. Si l'enregistrement échoue, la case revient à son état et un toast le signale (#189). Le signal de l'échéance (terminée, en retard, proche sous 3 jours, normale) est une seule règle du modèle, `Task.due_signal`, commune à la barre, au temps restant, au calendrier et à la frise.

La **tâche parente** se choisit dans une liste qui présente d'abord les tâches les plus proches (#390) : celles du **même chemin**, puis du **même projet**, puis des **autres projets** (avec leur chemin, et leur projet), chaque groupe par échéance puis par titre. Seules les tâches en cours sont proposées, sauf si la case « Proposer aussi les tâches terminées » est cochée ; le parent actuel l'est toujours. La tâche elle-même et ses descendantes, qui feraient une boucle, ne le sont jamais. Un titre long est coupé, le titre complet en infobulle. La liste se recharge quand le projet, le chemin ou la case changent (htmx) ; sans JavaScript, elle suit ce qui est enregistré. Un parent d'un autre projet reste permis, et signalé.

Le **chemin** d'une tâche (#298) se saisit en texte dans les formulaires : « Réunion/Préparation », avec « / » entre les niveaux et « // » pour une barre oblique dans un titre (« Rapport RT17//A »). Les chemins existants sont proposés à la frappe, par une liste native du navigateur, sans JavaScript (avec le projet qui les porte) ; un chemin inconnu est créé sous le projet choisi à l'enregistrement, pas avant. La page d'une tâche l'affiche en « Réunion › Préparation ». Le bilan d'une note le propose aussi.

La liste se **filtre sur un chemin** (`?chemin=<id>`, formulaire au-dessus du tableau) : le niveau choisi et tous ses descendants sont gardés, chaque tâche sous ses parents, qui restent affichés atténués quand ils ne répondent pas au filtre. Le calendrier et la frise n'ont pas encore de filtre (#178).

## Orientations

Le suivi détaillé se fait dans les [issues](https://github.com/tanguycadoux/Application-gestion-generale/issues) et les [milestones](https://github.com/tanguycadoux/Application-gestion-generale/milestones) GitHub. Cette section ne donne que les grandes lignes.

Principes :

- application locale et mono-utilisateur ; aucune donnée des notes ne quitte la machine (l'assistant et l'OCR passent par des services locaux) ;
- la base de données fait foi, le format qmd sert à l'import et à l'export ;
- front sans Node : HTML, CSS et JS natifs (htmx pour les mises à jour partielles), feuille Tailwind compilée par son CLI autonome ; aucune ressource chargée depuis Internet.

La réorganisation du code (milestones M1 à M3 : tests et outillage, nettoyage, restructuration des apps et du modèle de données) est terminée. L'organisation du code, les décisions structurantes et les conventions de travail sont décrites dans [`docs/architecture.md`](docs/architecture.md).

Milestones terminés :

| Milestone | Contenu |
|---|---|
| M4 · Fondations de l'interface | style Tailwind et icônes Material, composants réutilisables, corrections de rendu |
| M5 · Navigation dans les notes | accès direct à la note du jour, vue calendrier |
| M6 · Images | page détail d'une image avec les notes liées, suppression des images inutilisées |
| M7 · Export et import qmd | export des notes et de leurs images en archive zip, import unifié (notes, images, archives) |
| M8 · Cohérence de l'interface | couleurs Tailwind, styles communs des liens, boutons, formulaires et alertes, suppression par popover, formats de date, titres d'onglet et vocabulaire, icônes ; règles décrites dans la section Front |
| M9 · Interface des tâches | page Projets et couleur par projet, modèle des tâches (sujet, avancement, validation d'un parent), incohérences signalées, tableau arborescent avec barre d'avancement, calendrier partagé avec les notes, frise de type Gantt |
| M10 · Qualité du code | dépendances entre apps sans cycle ; front sans ressource externe (Tailwind compilé, htmx et icônes SVG en local, tests sans réseau) ; HTML des notes filtré ; listes en un nombre fixe de requêtes ; case des tâches sans rechargement ; messages et accessibilité cohérents ; validation HTML du W3C en local ; coverage, djlint et Dependabot ; correctifs de la revue (analyse atomique, images invalides ou externes, titres de tâches) ; documentation d'architecture à jour |
| M11 · Rendu fidèle à Quarto | rendu Markdown aligné sur Pandoc, celui de Quarto, et vérifié sur les notes réelles : sous-listes à 2 espaces, cases à cocher, légendes de tableau, exposants, indices et barré, formules LaTeX affichées par KaTeX embarqué |
| M12 · Tâches issues des notes | sous-listes en sous-tâches, pas d'échéance par défaut, page bilan des tâches créées, tâches supprimées qui ne reviennent pas, avancement rendu au décochage |
| M12.5 · Chemins hiérarchiques | un seul titre officiel (`#` = projet), les autres titres forment un chemin sous le projet ; tâches en cases `- [ ]` et clé `todo` du bloc `{.metadata}` ; chemin d'une tâche saisi en texte, avec filtre de la liste ; page Chemins d'un projet : arbre, renommage avec bilan, suppression d'un niveau inutilisé ; avertissement d'un titre qui saute un niveau |
| M13 · Éditeur de notes assisté | éditeur CodeMirror embarqué (coloration du Markdown, recherche, Ctrl+S, avertissement avant de quitter, plan de la note), suggestions de projets, de chemins et d'images pendant la frappe, collage et dépôt de captures d'écran, continuation et indentation des listes (Entrée, Tab, Maj+Tab), listes de Pandoc (lettres, chiffres romains, `#.`, `(@)`) rendues comme Quarto, titres `## TODO` convertis en cases |
| M14 · Navigation et affichage des notes | adresses en anglais, une note par sa date (`/notes/AAAA-MM-JJ/`, l'adresse par id redirige) ; menu commun repliable en icônes, accueil en tableau de bord (note du jour, tâches en retard ou proches) ; page d'une note affichée telle qu'écrite, numéros des tableaux et figures comme Quarto ; confirmations en popover native et toasts rendus par le serveur ; calendrier de hauteur constante, navigable aux flèches du clavier ; tableaux triés et filtrés côté serveur (filtres à choix multiples avec recherche, filtre d'état de la liste des tâches) ; section de debug en `DEBUG` seulement, avec la galerie des alertes |
| M15 · Recherche plein texte | index FTS5 du corps des notes ; une zone de recherche aux opérateurs en français (`projet:`, `chemin:`, `tag:`, `date:`, `"phrase exacte"`, préfixe, exclusion), tolérante aux fautes et au pluriel ; résultats groupés par note, en extraits ou en document ; arbre des projets et chemins ; barre de recherche Ctrl+K ; recherches enregistrées |
| M16 · Projets et liens entre notes | passages à la place des note parts, texte sans projet gardé ; fiche d'un projet ; renommage d'un projet, réunion de deux niveaux, doublons signalés, bilans de renommage (extraits, tâches, homonymes) ; les tâches suivent les titres renommés ou déplacés ; liens entre notes compatibles Quarto et « Citée par » ; bloc « À traiter » et bilan de la semaine ; capture rapide, enregistrement sans quitter l'éditeur et note changée signalée |
| M19 · Éditeur de notes : insertion et tableaux | menu du clic droit de l'éditeur : insérer une image ou un tableau, formater le tableau du curseur ; lignes de tableau sans retour à la ligne ; marqueurs des listes de Pandoc colorés |
| M21 · Qualité du code (suite) | noms internes des tâches en « task », modules à plusieurs rôles découpés |
| M24 · Page d'une note : lecture et rendu | note présentée comme une feuille, à l'échelle quand la place manque ; titre et actions toujours visibles, plan par-dessus la feuille sur une fenêtre étroite ; tableaux larges qui défilent seuls ; légende des images seules, comme Pandoc ; tags sans puces ; liens dans un nouvel onglet |
| M25 · Recherche (suite) | tri des résultats par pertinence ou par date ; vue « Document » lue comme une note, avec son plan et son bandeau ; filtres toujours visibles ; arbre des chemins fidèle à ce qui est cherché |
| M27 · Enregistrement et rendu des notes | fichiers statiques à l'adresse qui change avec leur contenu ; modifications des notes tracées dans un fichier de log, sans leur texte ; conflit d'enregistrement expliqué ; un seul bouton au bilan d'une note ; liens sans texte visibles et document des écarts à Pandoc |
| M23 · Éditeur : listes et blocs | menu du clic droit hiérarchisé (presse-papiers, insertion des callouts, formules, colonnes, figures, renvois) ; formatage groupé des tableaux ; listes de Pandoc lues comme le rendu (coloration, Entrée, Tab) et marqueur du niveau d'arrivée avec Tab ; suite des lignes longues sous leur texte ; plan sans les titres des blocs |
| M20 · Tâches : tri, calendrier et frise | tri par date de complétion, terminées d'abord ; page des tâches d'un jour depuis le calendrier ; frise avec l'échéance datée en haut de l'axe, axe arrêté avant un aujourd'hui lointain, repères de mois espacés et colonne des noms bornée sur petit écran |
| M29 · Édition : conflits et confort | différences de la version enregistrée entre-temps montrées dans l'encadré de conflit, sous leur titre ; fusion automatique quand les modifications ne se recouvrent pas ; paires et `$` autour d'une sélection, formules comprises ; menus, boutons et plan qui ne se copient plus avec le contenu |
| M28 · Rendu des notes (suite) | bloc de code délimité sous un élément de liste, listes et code d'une citation, titre collé à un élément rendu hors de la liste ; « Copier le chemin » d'un lien vers un fichier local ou réseau ; regroupement proposé des titres répétés d'une note |
| M26 · Éditeur : tableaux et mise en forme | paires fermées toutes seules, Ctrl+B / I / U et souligné au rendu ; lignes, colonnes et dimensions d'un tableau au clic droit ; tableau édité dans une fenêtre à part, retour à la ligne rétabli dans l'éditeur ; élément qui suit une sous-liste rendu à son niveau |
| M22 · Import et export (suite) | réimport d'une note déjà en base : les deux versions comparées, avec leurs différences, et la version importée gardée sur demande ; import du fichier d'une note depuis sa page, avec le même compte rendu |
| M30 · Affichage : petits écrans et images | menu ouvert par-dessus le contenu sous 640 px ; semaine du calendrier agrandie avec sa case la plus haute, « + N autres » entier dans Firefox ; image d'une note agrandie au clic, zoomable, parcourue d'image en image et téléchargée sous le nom de sa légende |
| M31 · Éditeur : formules et tableaux | grandeurs et unités de siunitx (`\qty`, `\unit`, `\num`) dans les formules, nombres à la française ; modèles LaTeX à champs (clic droit et suggestions après `\`, avec leur rendu) ; pastille d'une formule en bloc qui montre son rendu, rouge si elle est invalide, et rendu au survol d'une formule dans la ligne ; pastille d'un tableau qui ouvre sa fenêtre d'édition |
| M32 · Gestion des images | import d'images depuis leur page, par un bouton ou un dépôt, sous leur nom d'origine ; renommage d'une image, qui réécrit ses références dans les notes ; suppression d'un coup des images inutilisées, les récentes gardées ; liste des images avec légendes (date d'import, notes qui l'utilisent), tri et recherche par nom, mise à jour pendant la saisie |
| M33 · En-tête unique | une seule barre horizontale : le nom de l'application, la recherche et la saisie rapide en tête du menu, sur toute la hauteur ; une barre collante par page, titre et contexte à gauche, actions à droite ; menu replié en loupe et éclair, loupe dans la barre sur petit écran, Ctrl K qui déplie ou ouvre le menu |

Évolutions planifiées, dans l'ordre :

| Milestone | Contenu |
|---|---|
| M17 · Éditeur d'images | éditeur à la manière de PowerPoint : flèches et formes, couleur et contour, rognage d'une image (reporté) |
| M18 · Assistant local | IA optionnelle et 100 % locale : résumé d'un projet et de la semaine, questions sur les notes, correction orthographique, tâches suggérées |
