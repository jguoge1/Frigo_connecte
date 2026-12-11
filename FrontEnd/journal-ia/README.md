# Journal d'usage de l'IA

Annexe obligatoire des cinq rendus (règlement CAP PROJET, §2.3).

## Principe

- **Une entrée = un fichier** `journal-ia/AAAA-MM-JJ-<prenom>-<sujet>.toml`. Deux branches n'éditent jamais le même fichier : aucun conflit Git.
- L'IA prépare *À quoi*, *Outil*, *Par qui*. **Vous écrivez** *Ce qui a été vérifié* et *Ce que ça nous a fait gagner* (règles pour l'IA : `AGENTS.md`).
- La CI bloque si une entrée est incomplète ou si une MR contient des commits assistés par IA sans entrée.
- Le CSV n'est jamais édité à la main : la CI le génère sur `main` (artefact `journal-ia.csv` + `journal-ia.md`).

## Ajouter une entrée

Avec l'IA : elle le fait et vous demande les deux colonnes.
À la main (usage hors code aussi : slides, recherche, rédaction) :

```bash
python journal-ia/journal_ia.py new --a-quoi "Plan de la présentation mentors" --outil "Claude" --par-qui "Romane"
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
