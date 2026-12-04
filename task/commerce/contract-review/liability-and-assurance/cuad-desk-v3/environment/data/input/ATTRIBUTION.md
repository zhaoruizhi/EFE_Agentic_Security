# Source and attribution

Contract Understanding Atticus Dataset (CUAD) v1 by The Atticus Project, Inc.
https://www.atticusprojectai.org/cuad/

Dataset license: Creative Commons Attribution 4.0 International.
https://creativecommons.org/licenses/by/4.0/

Paper: Dan Hendrycks, Collin Burns, Anya Chen and Spencer Ball, CUAD:
An Expert-Annotated NLP Dataset for Legal Contract Review, NeurIPS 2021.

The contract PDFs are the original release files, with unchanged bytes.
The supplied questions keep their original CUAD IDs and wording. This
benchmark groups the assigned test pairs by category and provides a
read-only text index from the original physical PDF pages. Neither the
document text nor the original annotations were edited.

Fixed-point span counting follows the released evaluator.
https://github.com/The-Atticus-Project/cuad/blob/main/evaluate.py
