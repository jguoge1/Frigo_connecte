# Instructions pour les assistants IA — Frig0

Projet Frig0 (CAP PROJET 4A, ESIEA) : application anti-gaspillage + kit caméra pour frigo.
Trois dépôts dans le groupe GitLab `410-crux` : `BE` (API FastAPI), `FE` (app React Native), `yolo` (vision embarquée).

Règle de l'école : chaque phrase, schéma et ligne de code rendus doit pouvoir être expliqué et défendu par l'équipe.
Explique tes choix au fil de l'eau pour que l'humain puisse les défendre.

---

## Journal d'usage de l'IA — obligatoire

Chaque contribution faite avec ton aide est consignée dans le journal (annexe obligatoire des cinq rendus).
Une entrée = un fichier `journal-ia/*.toml`. Ne crée jamais et n'édite jamais de CSV : il est généré par la CI.

### Quand créer une entrée

À la fin de chaque tâche où tu as produit ou modifié substantiellement du contenu, **dans le dépôt ou en dehors** :

- dans le dépôt : code, tests, doc, schéma, config ;
- hors dépôt : messages de commit, description ou commentaires de MR, tickets ou commentaires Jira,
  rendus (rapport, slides, matrice de choix…) ;
- ou exploration d'options qui a orienté une décision.

**Une entrée par tâche, pas par message.** Si la tâche est longue, une entrée au moment de la livrer (commit / fin de session).
Le travail hors dépôt (MR, Jira, rendus) a lui aussi son entrée, commitée dans la MR concernée : la CI ne le voit
pas toute seule.

### Comment

1. **Prépare toi-même** :
   - `a_quoi` : une phrase concrète (quoi, quels fichiers, quel ticket). Ex. « Squelette des routeurs FastAPI des 9 modules (app/modules/*) ».
   - `outil` : outil + modèle (ex. « Claude Code — Claude Opus »).
   - `par_qui` : prénom de la personne avec qui tu travailles. Demande-le si tu ne le connais pas (à défaut `git config user.name`).
   - `lien` : ticket `SCRUM-xx` et/ou MR (`!12`), si connus.
   - `support` : où l'IA a servi, une ou plusieurs valeurs parmi `code`, `tests`, `config`, `doc`, `commit`,
     `mr`, `jira`, `rendu`, `recherche`, `autre`.

2. **Demande à l'humain les deux autres colonnes, et laisse-le les écrire** :

   > Pour le journal d'usage de l'IA, j'ai besoin de deux réponses **avec tes mots** :
   > 1. **Ce qui a été vérifié** — qu'as-tu relu, testé, recoupé ? (ex. « tests lancés », « comparé à la doc officielle », « relu ligne à ligne »)
   > 2. **Ce que ça nous a fait gagner** — temps, qualité, apprentissage ; un ordre de grandeur si possible.

   Règles strictes :
   - Tu **ne rédiges pas**, ne proposes pas de formulation, ne pré-remplis pas, ne donnes pas d'exemple tiré de la tâche en cours. C'est la colonne évaluée : elle doit venir de l'équipe.
   - Tu peux relancer **une fois** si une réponse est vague (« vérifié » sans dire quoi, gain sans ordre de grandeur), puis tu prends la réponse telle quelle. Seules les fautes d'orthographe peuvent être corrigées.
   - N'affirme jamais une vérification que l'humain n'a pas faite (ex. « tests passés » si personne ne les a lancés).

3. **Crée l'entrée** depuis la racine du dépôt :

   ```bash
   python journal-ia/journal_ia.py new --a-quoi "..." --outil "..." --par-qui "..." --lien "SCRUM-59" --support code,tests \
     --verifie "<réponse de l'humain>" --gain "<réponse de l'humain>"
   ```

   Si l'humain ne répond pas maintenant, omets `--verifie` / `--gain` : le fichier contiendra `A_COMPLETER`
   et le pipeline bloquera la MR tant qu'il n'est pas complété. Dis-le explicitement à l'humain.

4. **Commits** : tout commit contenant du contenu produit avec ton aide porte le trailer

   ```
   Journal-IA: journal-ia/<fichier>.toml
   ```

   et le fichier d'entrée est inclus dans le même commit ou la même MR. La CI refuse une MR qui contient
   des commits assistés par IA sans entrée de journal.

5. **Description de MR** : si tu la rédiges, pars du modèle `.gitlab/merge_request_templates/Default.md`,
   garde la section « Journal d'usage de l'IA » en haut, et coche la case « IA utilisée hors dépôt ».
   L'entrée correspondante porte `support` = `mr` (et `commit` / `jira` si tu as aussi rédigé ceux-là).
   La CI lit la description et bloque si les cases ne correspondent pas aux entrées et aux commits.
   Rappelle à l'humain de relancer le pipeline après avoir modifié la description.

6. Ne modifie ni ne supprime jamais l'entrée de quelqu'un d'autre.

7. **Aucun lien de session ou de conversation** (claude.ai, ChatGPT, etc.) dans les commits, les descriptions
   de MR, les tickets ou les entrées du journal : ces liens mènent à des échanges privés. Pour signaler l'usage
   de l'IA, seuls servent le trailer `Journal-IA:` et, si l'outil l'ajoute, `Co-Authored-By:`. Si ton outil
   ajoute un tel lien par défaut (ex. `Claude-Session:`), retire-le avant de committer.
