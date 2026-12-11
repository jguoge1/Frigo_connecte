# Journal d'usage de l'IA

Annexe obligatoire des cinq rendus (règlement CAP PROJET, §2.3).

## Principe

- **Une entrée = un fichier** `journal-ia/AAAA-MM-JJ-<prenom>-<sujet>.toml`. Deux branches n'éditent jamais le même fichier : aucun conflit Git.
- L'IA prépare *À quoi*, *Outil*, *Par qui*. **Vous écrivez** *Ce qui a été vérifié* et *Ce que ça nous a fait gagner* (règles pour l'IA : `AGENTS.md`).
- Chaque entrée indique son **support** : `code`, `tests`, `config`, `doc`, `commit`, `mr`, `jira`, `rendu`, `recherche`, `autre` (obligatoire à partir du 15/10/2026).
- La CI bloque si une entrée est incomplète, si une MR contient des commits assistés par IA sans entrée, ou si les cases de la description de MR ne correspondent pas (voir plus bas).
- Le CSV n'est jamais édité à la main : la CI le génère sur `main` (artefact `journal-ia.csv` + `journal-ia.md`).

## Ajouter une entrée

Avec l'IA : elle le fait et vous demande les deux colonnes.
À la main (usage hors code aussi : slides, recherche, rédaction) :

```bash
python journal-ia/journal_ia.py new --a-quoi "Plan de la présentation mentors" --outil "Claude" --par-qui "Romane" --support rendu
```

puis complétez `verifie` et `gain` dans le fichier créé (ou passez `--verifie` / `--gain`). Format : voir `_modele.toml`.
Depuis l'interface GitLab : *+ → New file* dans `journal-ia/`, en copiant `_modele.toml`.

## Vérifier / générer

```bash
python journal-ia/journal_ia.py check
python journal-ia/journal_ia.py build ../BE ../FE ../yolo --depuis 2026-10-01 -o journal-ia.csv --md journal-ia.md
```

`build` sur les trois dossiers produit le journal complet de l'équipe pour un rendu (filtrer par dates avec `--depuis` / `--jusqu-a`).
Le `.md` est un tableau prêt à coller dans l'annexe ; le `.csv` (séparateur `;`) s'ouvre dans Excel.

## Commits

Tout commit fait avec une IA porte le trailer `Journal-IA: journal-ia/<fichier>.toml`.
Les commits avec `Co-Authored-By: Claude` (ajouté par Claude Code), Copilot, ChatGPT, etc. sont aussi détectés.

## Description de MR

Le modèle `Default.md` commence par la section « Journal d'usage de l'IA » (trois cases). Sur une MR, la CI lit la description et bloque si :

- aucune case n'est cochée, ou « Pas d'IA » est coché avec une autre case ;
- « Pas d'IA » est coché alors que des commits sont assistés par IA ;
- une case IA est cochée sans entrée `journal-ia/*.toml` ajoutée dans la MR ;
- « hors dépôt » est coché sans entrée de `support` `mr`, `commit`, `jira`, `rendu`, `recherche` ou `autre` ;
- la description porte une mention d'outil IA (ex. « Generated with Claude Code ») sans que « hors dépôt » soit coché.

GitLab ne relance pas le pipeline quand seule la description change : après l'avoir modifiée, **Pipelines → Exécuter le pipeline** sur la MR.

Jira et les rendus hors dépôt restent invisibles pour la CI : leur entrée repose sur nous.
